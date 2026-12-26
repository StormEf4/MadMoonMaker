"""
The binary backend of the kit's scenes: the C that tools/scenekit.py writes (on tools/modelkit.py's models and collision
and tools/texkit.py's textures) assembled into the game's own bytes, without a compiler. The decomp's build compiles a
scene's C with IDO 7.1 into its scene and room files; this does the same in Python, the standard library only and no
file read, so a program that can't run a compiler (the Zelda maker's makerkit, in a browser under Pyodide) makes the
files the build would, byte for byte (tools/check_scene_binary.py holds it to IDO's on every check).

It's an assembler for exactly the C the kit's generators write, never a guess at more:

- the preprocessor's part: #include lines skipped (the names are the caller's), #define and #undef, and macros expanded
  as C expands them (function-like ones, ##, an argument expanded before it's put in and the result scanned again).
  The macros come from three places: GBI below (the display list macros: the microcode's, fixed, as the decomp's
  include/PR/gbi.h writes them for F3DEX2), the caller's `names` (every other name and macro: the game's headers and the
  kit's, tools/scenekit.py's scene_names), and the file's own;
- declarations of the game's data types (TYPES below, each as its header has it): `[static] TYPE name[N] = { ... };`
  (an array, its size given or counted from its initializer), `TYPE name = { ... };` and `extern TYPE name[];`;
  initializers as C reads them (nested braces, brace elision, a union's first member, zeros after the last given);
- values that are C's integer constant expressions (the usual conversions of a 32-bit int, casts, wrapping, signed and
  unsigned shifts) or addresses: a symbol, `&symbol`, `&array[n]` or `array + n`, kept as a relocation;
- IDO 7.1's layout of a file's .data (measured, not assumed): every object in the order it's defined, each at its type's
  alignment but never less than 4, the whole padded to 16 bytes. Linked at a segment (2 for a scene's file, 3 for a
  room's), a symbol's address is the segment's plus its offset; an extern's comes from the symbols the caller gives
  (another file's, or a room's place in the ROM).

Anything else (a type, a name or a macro it doesn't know, a float, a const object, a conditional in the file, a
function) is an error that names it: a new construct in the generators' C fails here loudly, and comes into this module
(or into the names) before it's used.
"""

import re
import struct


class BinError(ValueError):
    """What the assembler won't take: C outside its subset, or a type, name or macro it doesn't know"""


# ---------------------------------------------------------------------------------------------------------------------
# Tokens, comments and lines

_TOKEN = re.compile(r'''\s+|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*'|0[xX][0-9a-fA-F]+[uUlL]*|[0-9]*\.[0-9]+(?:[eE][-+]?'''
                    r'''[0-9]+)?[fFlL]?|[0-9]+\.(?:[eE][-+]?[0-9]+)?[fFlL]?|[0-9]+[uUlL]*|[A-Za-z_]\w*|\#\#|<<|>>|<=|>=|'''
                    r'''==|!=|&&|\|\||->|\.\.\.|[-+*/%&|^~!<>=?:;,.()\[\]{}\#])|(.)''', re.S)
_COMMENT = re.compile(r'''//[^\n]*|/\*.*?\*/|("(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')''', re.S)
_DIRECTIVE = re.compile(r"^[ \t]*#[ \t]*(\w*)(.*)$")
_DEFINE = re.compile(r"(\w+)(\([^)]*\))?(.*)$", re.S)


def tokenize(text):
    """C's tokens of `text` (no comments in it)"""
    out = []
    for tok, bad in _TOKEN.findall(text):
        if tok:
            out.append(tok)
        elif bad:
            raise BinError(f"a character outside C: {bad!r}")
    return out


def _lines(text):
    """The text's lines, each continued line joined and every comment gone (a block comment's lines kept as blank)"""
    text = text.replace("\\\r\n", " ").replace("\\\n", " ")
    return _COMMENT.sub(lambda m: m.group(1) or ("\n" * m.group(0).count("\n") or " "), text).split("\n")


def _ident(tok):
    return tok[0].isalpha() or tok[0] == "_"


def _parse_define(rest):
    """(name, params or None, body tokens) of a #define's text"""
    m = _DEFINE.match(rest.strip())
    if not m:
        raise BinError(f"#define {rest.strip()}: no name")
    params = None
    if m.group(2) is not None:
        params = tuple(p.strip() for p in m.group(2)[1:-1].split(",")) if m.group(2)[1:-1].strip() else ()
    return m.group(1), params, tuple(tokenize(m.group(3)))


# ---------------------------------------------------------------------------------------------------------------------
# C's integer constant expressions: a value is (v, unsigned, width), v in its type's range, or an Addr

_WORDS = {"unsigned", "signed", "int", "short", "long", "char"}
_SCALARS = {"u8": (8, False), "s8": (8, True), "u16": (16, False), "s16": (16, True), "u32": (32, False),
            "s32": (32, True), "u64": (64, False), "s64": (64, True), "uintptr_t": (32, False),
            "intptr_t": (32, True), "size_t": (32, False), "ptrdiff_t": (32, True)}
_POINTEES = {"void", "Gfx", "Vtx", "TexturePtr"}
_BINARY = {"*": 10, "/": 10, "%": 10, "+": 9, "-": 9, "<<": 8, ">>": 8, "<": 7, ">": 7, "<=": 7, ">=": 7, "==": 6,
           "!=": 6, "&": 5, "^": 4, "|": 3, "&&": 2, "||": 1}
_ZERO = (0, False, 32)
_ONE = (1, False, 32)


def _norm(v, u, w):
    v &= (1 << w) - 1
    if not u and v >> (w - 1):
        v -= 1 << w
    return (v, u, w)


def literal(tok):
    """An integer literal as C 89 types it (int, then unsigned past it; IDO's long long past 32 bits); a float is
    refused"""
    low = tok.lower()
    hexa = low.startswith("0x")
    if not hexa and ("." in low or "e" in low or low.endswith("f")):
        raise BinError(f"{tok}: a float (the backend takes integers only)")
    t = low.rstrip("ul")
    suffix = low[len(t):]
    try:
        v = int(t, 16) if hexa else (int(t, 8) if len(t) > 1 and t[0] == "0" else int(t))
    except ValueError:
        raise BinError(f"{tok}: not a number") from None
    w = 64 if "ll" in suffix or v > 0xFFFFFFFF else 32
    return _norm(v, "u" in suffix or v > (1 << (w - 1)) - 1, w)


def _number(v):
    """A name's integer value as C would type it: an int, or unsigned past int's range, or a long long past 32 bits"""
    if -0x80000000 <= v <= 0x7FFFFFFF:
        return (v, False, 32)
    if 0 <= v <= 0xFFFFFFFF:
        return (v, True, 32)
    return _norm(v, v >= 0, 64)


class Addr:
    """An address: a symbol and a byte offset from it, `elem` the size of what it points to (for `+ n`)"""
    __slots__ = ("sym", "off", "elem")

    def __init__(self, sym, off, elem):
        self.sym, self.off, self.elem = sym, off, elem

    def __repr__(self):
        return f"&{self.sym}+{self.off}"


def _common(a, b):
    """The type both of two values take (C's usual arithmetic conversions, for int, unsigned and long long)"""
    if a[2] != b[2]:
        return (a[1], a[2]) if a[2] > b[2] else (b[1], b[2])
    return (a[1] or b[1], a[2])


def _arith(op, a, b, dead=False):
    if isinstance(a, Addr) or isinstance(b, Addr):
        if op == "+" and isinstance(a, Addr) and not isinstance(b, Addr):
            return Addr(a.sym, a.off + b[0] * a.elem, a.elem)
        if op == "+" and isinstance(b, Addr) and not isinstance(a, Addr):
            return Addr(b.sym, b.off + a[0] * b.elem, b.elem)
        if op == "-" and isinstance(a, Addr) and not isinstance(b, Addr):
            return Addr(a.sym, a.off - b[0] * a.elem, a.elem)
        raise BinError(f"an address in `{op}`: only an address plus or minus a number is taken")
    if op in ("<<", ">>"):
        u, w = (a[1], a[2])
        n = b[0]
        if n < 0 or n >= w:
            if dead:
                return _ZERO
            raise BinError(f"a shift by {n}")
        return _norm(a[0] << n if op == "<<" else a[0] >> n, u, w)
    if op in ("&&", "||"):
        return _ONE if (bool(a[0]) and bool(b[0]) if op == "&&" else bool(a[0]) or bool(b[0])) else _ZERO
    u, w = _common(a, b)
    x, y = _norm(a[0], u, w)[0], _norm(b[0], u, w)[0]
    if op == "+":
        return _norm(x + y, u, w)
    if op == "-":
        return _norm(x - y, u, w)
    if op == "*":
        return _norm(x * y, u, w)
    if op in ("/", "%"):
        if y == 0:
            if dead:
                return _ZERO
            raise BinError("a division by zero")
        q = abs(x) // abs(y) * (1 if (x < 0) == (y < 0) else -1)
        return _norm(q if op == "/" else x - q * y, u, w)
    if op == "&":
        return _norm(x & y, u, w)
    if op == "|":
        return _norm(x | y, u, w)
    if op == "^":
        return _norm(x ^ y, u, w)
    result = {"<": x < y, ">": x > y, "<=": x <= y, ">=": x >= y, "==": x == y, "!=": x != y}[op]
    return _ONE if result else _ZERO


def _cast(bits, signed, v):
    if isinstance(v, Addr):
        if bits != 32:
            raise BinError(f"an address cast to a {bits}-bit integer")
        return v
    if bits < 32:
        return (_norm(v[0], not signed, bits)[0], False, 32)  # (then promoted to int)
    return _norm(v[0], not signed, bits)


# ---------------------------------------------------------------------------------------------------------------------
# The game's data types, as their headers have them (include/z64scene.h, z64bgcheck.h, z64cutscene.h, z64environment.h,
# z64path.h, z64animation.h's materials, z64actor.h, romfile.h, include/PR/gbi.h's Gfx and Vtx)

TYPES_C = """
struct Vec3s { s16 x; s16 y; s16 z; };
struct SCmdBase { u8 code; u8 data1; u32 data2; };
union SceneCmd { SCmdBase base; };
struct ActorEntry { s16 id; Vec3s pos; Vec3s rot; s16 params; };
struct EntranceEntry { u8 spawn; u8 room; };
struct RomFile { uintptr_t vromStart; uintptr_t vromEnd; };
struct EnvLightSettings { u8 ambientColor[3]; s8 light1Dir[3]; u8 light1Color[3]; s8 light2Dir[3]; u8 light2Color[3];
    u8 fogColor[3]; s16 blendRateAndFogNear; s16 zFar; };
struct CutsceneEntry { s16 priority; s16 length; s16 csCamId; s16 scriptIndex; s16 additionalCsId; u8 endSfx;
    u8 customValue; s16 hudVisibility; u8 endCam; u8 letterboxSize; };
struct TransitionActorSide { s8 room; s8 bgCamIndex; };
struct TransitionActorEntry { TransitionActorSide sides[2]; s16 id; Vec3s pos; s16 rotY; u16 params; };
struct BgCamInfo { u16 setting; s16 count; void* bgCamFuncData; };
union CollisionPolyVertices { u16 vtxData[3]; };
struct CollisionPoly { u16 type; CollisionPolyVertices vertices; Vec3s normal; s16 dist; };
struct SurfaceType { u32 data[2]; };
struct WaterBox { Vec3s minPos; s16 xLength; s16 zLength; u32 properties; };
struct CollisionHeader { Vec3s minBounds; Vec3s maxBounds; u16 numVertices; void* vtxList; u16 numPolygons;
    void* polyList; void* surfaceTypeList; void* bgCamList; u16 numWaterBoxes; void* waterBoxes; };
struct Path { u8 count; u8 additionalPathIndex; s16 customValue; void* points; };
struct AnimatedMaterial { s8 segment; s16 type; void* params; };
struct AnimatedMatTexScrollParams { s8 xStep; s8 yStep; u8 width; u8 height; };
struct AnimatedMatColorParams { u16 keyFrameLength; u16 keyFrameCount; void* primColors; void* envColors;
    void* keyFrames; };
struct AnimatedMatTexCycleParams { u16 keyFrameLength; void* textureList; void* textureIndexList; };
struct F3DPrimColor { u8 r; u8 g; u8 b; u8 a; u8 lodFrac; };
struct F3DEnvColor { u8 r; u8 g; u8 b; u8 a; };
struct RoomShapeBase { u8 type; };
struct RoomShapeNormal { RoomShapeBase base; u8 numEntries; void* entries; void* entriesEnd; };
struct RoomShapeDListsEntry { void* opa; void* xlu; };
struct Gwords { u32 w0; u32 w1; };
union Gfx { Gwords words; s64 force_structure_alignment; };
struct Vtx_t { s16 ob[3]; u16 flag; s16 tc[2]; u8 cn[4]; };
union Vtx { Vtx_t v; s64 force_structure_alignment; };
"""


class _Type:
    __slots__ = ("name", "kind", "size", "align", "signed", "fields", "elem", "count")

    def __init__(self, name, kind, size, align, signed=False, fields=(), elem=None, count=None):
        self.name, self.kind, self.size, self.align, self.signed = name, kind, size, align, signed
        self.fields, self.elem, self.count = fields, elem, count


def _array(elem, count):
    return _Type(f"{elem.name}[{count}]", "array", elem.size * count, elem.align, elem=elem, count=count)


def _types():
    types = {name: _Type(name, "int", bits // 8, bits // 8, signed) for name, (bits, signed) in _SCALARS.items()}
    types["void*"] = _Type("void*", "int", 4, 4)
    toks = tokenize(TYPES_C)
    i = 0
    while i < len(toks):
        kind, name = toks[i], toks[i + 1]
        i += 3  # (past `{`)
        members = []
        while toks[i] != "}":
            if toks[i + 1] == "*":
                t, i = types["void*"], i + 2
            else:
                t, i = types[toks[i]], i + 1
            field = toks[i]
            i += 1
            if toks[i] == "[":
                t, i = _array(t, int(toks[i + 1])), i + 3
            members.append((field, t))
            i += 1  # (`;`)
        i += 2  # (`};`)
        align = max(t.align for _, t in members)
        fields, off = [], 0
        for field, t in members:
            off = (off + t.align - 1) & -t.align if kind == "struct" else 0
            fields.append((field, t, off))
            off += t.size
        size = (max(t.size for _, t in members) if kind == "union" else off)
        types[name] = _Type(name, kind, (size + align - 1) & -align, align, fields=tuple(fields))
    return types


TYPES = _types()


# ---------------------------------------------------------------------------------------------------------------------
# The display list macros: include/PR/gbi.h's (and mbi.h's _SHIFTL) as the decomp builds them (F3DEX_GBI_2,
# F3DEX_GBI_PL, GBI_DOWHILE), the ones the kit's generators write and what they use. They're the microcode's own and
# fixed; tools/check_scene_binary.py holds each to the decomp's text

GBI = r"""
#define _SHIFTL(v, s, w) ( ( unsigned int ) ( ( ( unsigned int ) ( v ) & ( ( 0x01 << ( w ) ) - 1 ) ) << ( s ) ) )
#define G_ON ( 1 )
#define G_OFF ( 0 )
#define G_SETOTHERMODE_H 0xE3
#define G_SETOTHERMODE_L 0xE2
#define G_ENDDL 0xDF
#define G_DL 0xDE
#define G_GEOMETRYMODE 0xD9
#define G_TEXTURE 0xD7
#define G_VTX 0x01
#define G_TRI1 0x05
#define G_TRI2 0x06
#define G_SETTIMG 0xFD
#define G_SETCOMBINE 0xFC
#define G_SETENVCOLOR 0xFB
#define G_SETPRIMCOLOR 0xFA
#define G_SETTILE 0xF5
#define G_LOADBLOCK 0xF3
#define G_SETTILESIZE 0xF2
#define G_LOADTLUT 0xF0
#define G_RDPTILESYNC 0xE8
#define G_RDPPIPESYNC 0xE7
#define G_RDPLOADSYNC 0xE6
#define BOWTIE_VAL 0
#define G_TEXTURE_IMAGE_FRAC 2
#define G_ZBUFFER 0x00000001
#define G_SHADE 0x00000004
#define G_SHADING_SMOOTH 0x00200000
#define G_CULL_FRONT 0x00000200
#define G_CULL_BACK 0x00000400
#define G_CULL_BOTH 0x00000600
#define G_FOG 0x00010000
#define G_LIGHTING 0x00020000
#define G_TEXTURE_GEN 0x00040000
#define G_TEXTURE_GEN_LINEAR 0x00080000
#define G_LOD 0x00100000
#define G_LIGHTING_POSITIONAL 0x00400000
#define G_CLIPPING 0x00800000
#define G_IM_FMT_RGBA 0
#define G_IM_FMT_YUV 1
#define G_IM_FMT_CI 2
#define G_IM_FMT_IA 3
#define G_IM_FMT_I 4
#define G_IM_SIZ_4b 0
#define G_IM_SIZ_8b 1
#define G_IM_SIZ_16b 2
#define G_IM_SIZ_32b 3
#define G_IM_SIZ_DD 5
#define G_IM_SIZ_4b_BYTES 0
#define G_IM_SIZ_4b_TILE_BYTES G_IM_SIZ_4b_BYTES
#define G_IM_SIZ_4b_LINE_BYTES G_IM_SIZ_4b_BYTES
#define G_IM_SIZ_8b_BYTES 1
#define G_IM_SIZ_8b_TILE_BYTES G_IM_SIZ_8b_BYTES
#define G_IM_SIZ_8b_LINE_BYTES G_IM_SIZ_8b_BYTES
#define G_IM_SIZ_16b_BYTES 2
#define G_IM_SIZ_16b_TILE_BYTES G_IM_SIZ_16b_BYTES
#define G_IM_SIZ_16b_LINE_BYTES G_IM_SIZ_16b_BYTES
#define G_IM_SIZ_32b_BYTES 4
#define G_IM_SIZ_32b_TILE_BYTES 2
#define G_IM_SIZ_32b_LINE_BYTES 2
#define G_IM_SIZ_4b_LOAD_BLOCK G_IM_SIZ_16b
#define G_IM_SIZ_8b_LOAD_BLOCK G_IM_SIZ_16b
#define G_IM_SIZ_16b_LOAD_BLOCK G_IM_SIZ_16b
#define G_IM_SIZ_32b_LOAD_BLOCK G_IM_SIZ_32b
#define G_IM_SIZ_4b_SHIFT 2
#define G_IM_SIZ_8b_SHIFT 1
#define G_IM_SIZ_16b_SHIFT 0
#define G_IM_SIZ_32b_SHIFT 0
#define G_IM_SIZ_4b_INCR 3
#define G_IM_SIZ_8b_INCR 1
#define G_IM_SIZ_16b_INCR 0
#define G_IM_SIZ_32b_INCR 0
#define G_CCMUX_COMBINED 0
#define G_CCMUX_TEXEL0 1
#define G_CCMUX_TEXEL1 2
#define G_CCMUX_PRIMITIVE 3
#define G_CCMUX_SHADE 4
#define G_CCMUX_ENVIRONMENT 5
#define G_CCMUX_CENTER 6
#define G_CCMUX_SCALE 6
#define G_CCMUX_COMBINED_ALPHA 7
#define G_CCMUX_TEXEL0_ALPHA 8
#define G_CCMUX_TEXEL1_ALPHA 9
#define G_CCMUX_PRIMITIVE_ALPHA 10
#define G_CCMUX_SHADE_ALPHA 11
#define G_CCMUX_ENV_ALPHA 12
#define G_CCMUX_LOD_FRACTION 13
#define G_CCMUX_PRIM_LOD_FRAC 14
#define G_CCMUX_NOISE 7
#define G_CCMUX_K4 7
#define G_CCMUX_K5 15
#define G_CCMUX_1 6
#define G_CCMUX_0 31
#define G_ACMUX_COMBINED 0
#define G_ACMUX_TEXEL0 1
#define G_ACMUX_TEXEL1 2
#define G_ACMUX_PRIMITIVE 3
#define G_ACMUX_SHADE 4
#define G_ACMUX_ENVIRONMENT 5
#define G_ACMUX_LOD_FRACTION 0
#define G_ACMUX_PRIM_LOD_FRAC 6
#define G_ACMUX_1 6
#define G_ACMUX_0 7
#define G_MDSFT_ALPHACOMPARE 0
#define G_MDSFT_RENDERMODE 3
#define G_MDSFT_TEXTFILT 12
#define G_MDSFT_TEXTLUT 14
#define G_MDSFT_CYCLETYPE 20
#define G_CYC_1CYCLE ( 0 << G_MDSFT_CYCLETYPE )
#define G_CYC_2CYCLE ( 1 << G_MDSFT_CYCLETYPE )
#define G_CYC_COPY ( 2 << G_MDSFT_CYCLETYPE )
#define G_CYC_FILL ( 3 << G_MDSFT_CYCLETYPE )
#define G_TT_NONE ( 0 << G_MDSFT_TEXTLUT )
#define G_TT_RGBA16 ( 2 << G_MDSFT_TEXTLUT )
#define G_TT_IA16 ( 3 << G_MDSFT_TEXTLUT )
#define G_TF_POINT ( 0 << G_MDSFT_TEXTFILT )
#define G_TF_AVERAGE ( 3 << G_MDSFT_TEXTFILT )
#define G_TF_BILERP ( 2 << G_MDSFT_TEXTFILT )
#define G_AC_NONE ( 0 << G_MDSFT_ALPHACOMPARE )
#define G_AC_THRESHOLD ( 1 << G_MDSFT_ALPHACOMPARE )
#define G_AC_DITHER ( 3 << G_MDSFT_ALPHACOMPARE )
#define AA_EN 0x0008
#define Z_CMP 0x0010
#define Z_UPD 0x0020
#define IM_RD 0x0040
#define CLR_ON_CVG 0x0080
#define CVG_DST_CLAMP 0x0000
#define CVG_DST_WRAP 0x0100
#define CVG_DST_FULL 0x0200
#define CVG_DST_SAVE 0x0300
#define ZMODE_OPA 0x0000
#define ZMODE_INTER 0x0400
#define ZMODE_XLU 0x0800
#define ZMODE_DEC 0x0C00
#define CVG_X_ALPHA 0x1000
#define ALPHA_CVG_SEL 0x2000
#define FORCE_BL 0x4000
#define TEX_EDGE 0x0000
#define G_BL_CLR_IN 0
#define G_BL_CLR_MEM 1
#define G_BL_CLR_BL 2
#define G_BL_CLR_FOG 3
#define G_BL_1MA 0
#define G_BL_A_MEM 1
#define G_BL_A_IN 0
#define G_BL_A_FOG 1
#define G_BL_A_SHADE 2
#define G_BL_1 2
#define G_BL_0 3
#define GBL_c1(m1a, m1b, m2a, m2b) ( m1a ) << 30 | ( m1b ) << 26 | ( m2a ) << 22 | ( m2b ) << 18
#define GBL_c2(m1a, m1b, m2a, m2b) ( m1a ) << 28 | ( m1b ) << 24 | ( m2a ) << 20 | ( m2b ) << 16
#define RM_AA_ZB_OPA_SURF(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_RA_ZB_OPA_SURF(clk) AA_EN | Z_CMP | Z_UPD | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( \
    G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_XLU_SURF(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_WRAP | CLR_ON_CVG | FORCE_BL | ZMODE_XLU | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_OPA_DECAL(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_WRAP | ALPHA_CVG_SEL | ZMODE_DEC | GBL_c ## clk ( \
    G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_RA_ZB_OPA_DECAL(clk) AA_EN | Z_CMP | CVG_DST_WRAP | ALPHA_CVG_SEL | ZMODE_DEC | GBL_c ## clk ( \
    G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_XLU_DECAL(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_WRAP | CLR_ON_CVG | FORCE_BL | ZMODE_DEC | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_OPA_INTER(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | ALPHA_CVG_SEL | ZMODE_INTER | GBL_c \
    ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_RA_ZB_OPA_INTER(clk) AA_EN | Z_CMP | Z_UPD | CVG_DST_CLAMP | ALPHA_CVG_SEL | ZMODE_INTER | GBL_c ## clk ( \
    G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_XLU_INTER(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_WRAP | CLR_ON_CVG | FORCE_BL | ZMODE_INTER | GBL_c \
    ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_XLU_LINE(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | FORCE_BL | \
    ZMODE_XLU | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_DEC_LINE(clk) AA_EN | Z_CMP | IM_RD | CVG_DST_SAVE | CVG_X_ALPHA | ALPHA_CVG_SEL | FORCE_BL | \
    ZMODE_DEC | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_TEX_EDGE(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | \
    ZMODE_OPA | TEX_EDGE | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_TEX_INTER(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | \
    ZMODE_INTER | TEX_EDGE | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_SUB_SURF(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_FULL | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_ZB_PCL_SURF(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | G_AC_DITHER | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_OPA_TERR(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_TEX_TERR(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | \
    ZMODE_OPA | TEX_EDGE | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_ZB_SUB_TERR(clk) AA_EN | Z_CMP | Z_UPD | IM_RD | CVG_DST_FULL | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## \
    clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_OPA_SURF(clk) AA_EN | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_RA_OPA_SURF(clk) AA_EN | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_XLU_SURF(clk) AA_EN | IM_RD | CVG_DST_WRAP | CLR_ON_CVG | FORCE_BL | ZMODE_OPA | GBL_c ## clk ( \
    G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_XLU_LINE(clk) AA_EN | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | FORCE_BL | ZMODE_OPA | \
    GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_DEC_LINE(clk) AA_EN | IM_RD | CVG_DST_FULL | CVG_X_ALPHA | ALPHA_CVG_SEL | FORCE_BL | ZMODE_OPA | \
    GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_TEX_EDGE(clk) AA_EN | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | ZMODE_OPA | TEX_EDGE | \
    GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_SUB_SURF(clk) AA_EN | IM_RD | CVG_DST_FULL | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_AA_PCL_SURF(clk) AA_EN | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | G_AC_DITHER | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_OPA_TERR(clk) AA_EN | IM_RD | CVG_DST_CLAMP | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_TEX_TERR(clk) AA_EN | IM_RD | CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | ZMODE_OPA | TEX_EDGE | \
    GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_AA_SUB_TERR(clk) AA_EN | IM_RD | CVG_DST_FULL | ZMODE_OPA | ALPHA_CVG_SEL | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_ZB_OPA_SURF(clk) Z_CMP | Z_UPD | CVG_DST_FULL | ALPHA_CVG_SEL | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_ZB_XLU_SURF(clk) Z_CMP | IM_RD | CVG_DST_FULL | FORCE_BL | ZMODE_XLU | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_ZB_OPA_DECAL(clk) Z_CMP | CVG_DST_FULL | ALPHA_CVG_SEL | ZMODE_DEC | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_A_MEM )
#define RM_ZB_XLU_DECAL(clk) Z_CMP | IM_RD | CVG_DST_FULL | FORCE_BL | ZMODE_DEC | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_ZB_CLD_SURF(clk) Z_CMP | IM_RD | CVG_DST_SAVE | FORCE_BL | ZMODE_XLU | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_ZB_OVL_SURF(clk) Z_CMP | IM_RD | CVG_DST_SAVE | FORCE_BL | ZMODE_DEC | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_A_IN , G_BL_CLR_MEM , G_BL_1MA )
#define RM_ZB_PCL_SURF(clk) Z_CMP | Z_UPD | CVG_DST_FULL | ZMODE_OPA | G_AC_DITHER | GBL_c ## clk ( G_BL_CLR_IN , \
    G_BL_0 , G_BL_CLR_IN , G_BL_1 )
#define RM_OPA_SURF(clk) CVG_DST_CLAMP | FORCE_BL | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , G_BL_0 , G_BL_CLR_IN , \
    G_BL_1 )
#define RM_XLU_SURF(clk) IM_RD | CVG_DST_FULL | FORCE_BL | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , \
    G_BL_CLR_MEM , G_BL_1MA )
#define RM_TEX_EDGE(clk) CVG_DST_CLAMP | CVG_X_ALPHA | ALPHA_CVG_SEL | FORCE_BL | ZMODE_OPA | TEX_EDGE | AA_EN | \
    GBL_c ## clk ( G_BL_CLR_IN , G_BL_0 , G_BL_CLR_IN , G_BL_1 )
#define RM_CLD_SURF(clk) IM_RD | CVG_DST_SAVE | FORCE_BL | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_IN , \
    G_BL_CLR_MEM , G_BL_1MA )
#define RM_PCL_SURF(clk) CVG_DST_FULL | FORCE_BL | ZMODE_OPA | G_AC_DITHER | GBL_c ## clk ( G_BL_CLR_IN , G_BL_0 , \
    G_BL_CLR_IN , G_BL_1 )
#define RM_ADD(clk) IM_RD | CVG_DST_SAVE | FORCE_BL | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , G_BL_A_FOG , \
    G_BL_CLR_MEM , G_BL_1 )
#define RM_NOOP(clk) GBL_c ## clk ( 0 , 0 , 0 , 0 )
#define RM_VISCVG(clk) IM_RD | FORCE_BL | GBL_c ## clk ( G_BL_CLR_IN , G_BL_0 , G_BL_CLR_BL , G_BL_A_MEM )
#define RM_OPA_CI(clk) CVG_DST_CLAMP | ZMODE_OPA | GBL_c ## clk ( G_BL_CLR_IN , G_BL_0 , G_BL_CLR_IN , G_BL_1 )
#define G_RM_AA_ZB_OPA_SURF RM_AA_ZB_OPA_SURF ( 1 )
#define G_RM_AA_ZB_OPA_SURF2 RM_AA_ZB_OPA_SURF ( 2 )
#define G_RM_AA_ZB_XLU_SURF RM_AA_ZB_XLU_SURF ( 1 )
#define G_RM_AA_ZB_XLU_SURF2 RM_AA_ZB_XLU_SURF ( 2 )
#define G_RM_AA_ZB_OPA_DECAL RM_AA_ZB_OPA_DECAL ( 1 )
#define G_RM_AA_ZB_OPA_DECAL2 RM_AA_ZB_OPA_DECAL ( 2 )
#define G_RM_AA_ZB_XLU_DECAL RM_AA_ZB_XLU_DECAL ( 1 )
#define G_RM_AA_ZB_XLU_DECAL2 RM_AA_ZB_XLU_DECAL ( 2 )
#define G_RM_AA_ZB_OPA_INTER RM_AA_ZB_OPA_INTER ( 1 )
#define G_RM_AA_ZB_OPA_INTER2 RM_AA_ZB_OPA_INTER ( 2 )
#define G_RM_AA_ZB_XLU_INTER RM_AA_ZB_XLU_INTER ( 1 )
#define G_RM_AA_ZB_XLU_INTER2 RM_AA_ZB_XLU_INTER ( 2 )
#define G_RM_AA_ZB_XLU_LINE RM_AA_ZB_XLU_LINE ( 1 )
#define G_RM_AA_ZB_XLU_LINE2 RM_AA_ZB_XLU_LINE ( 2 )
#define G_RM_AA_ZB_DEC_LINE RM_AA_ZB_DEC_LINE ( 1 )
#define G_RM_AA_ZB_DEC_LINE2 RM_AA_ZB_DEC_LINE ( 2 )
#define G_RM_AA_ZB_TEX_EDGE RM_AA_ZB_TEX_EDGE ( 1 )
#define G_RM_AA_ZB_TEX_EDGE2 RM_AA_ZB_TEX_EDGE ( 2 )
#define G_RM_AA_ZB_TEX_INTER RM_AA_ZB_TEX_INTER ( 1 )
#define G_RM_AA_ZB_TEX_INTER2 RM_AA_ZB_TEX_INTER ( 2 )
#define G_RM_AA_ZB_SUB_SURF RM_AA_ZB_SUB_SURF ( 1 )
#define G_RM_AA_ZB_SUB_SURF2 RM_AA_ZB_SUB_SURF ( 2 )
#define G_RM_AA_ZB_PCL_SURF RM_AA_ZB_PCL_SURF ( 1 )
#define G_RM_AA_ZB_PCL_SURF2 RM_AA_ZB_PCL_SURF ( 2 )
#define G_RM_AA_ZB_OPA_TERR RM_AA_ZB_OPA_TERR ( 1 )
#define G_RM_AA_ZB_OPA_TERR2 RM_AA_ZB_OPA_TERR ( 2 )
#define G_RM_AA_ZB_TEX_TERR RM_AA_ZB_TEX_TERR ( 1 )
#define G_RM_AA_ZB_TEX_TERR2 RM_AA_ZB_TEX_TERR ( 2 )
#define G_RM_AA_ZB_SUB_TERR RM_AA_ZB_SUB_TERR ( 1 )
#define G_RM_AA_ZB_SUB_TERR2 RM_AA_ZB_SUB_TERR ( 2 )
#define G_RM_RA_ZB_OPA_SURF RM_RA_ZB_OPA_SURF ( 1 )
#define G_RM_RA_ZB_OPA_SURF2 RM_RA_ZB_OPA_SURF ( 2 )
#define G_RM_RA_ZB_OPA_DECAL RM_RA_ZB_OPA_DECAL ( 1 )
#define G_RM_RA_ZB_OPA_DECAL2 RM_RA_ZB_OPA_DECAL ( 2 )
#define G_RM_RA_ZB_OPA_INTER RM_RA_ZB_OPA_INTER ( 1 )
#define G_RM_RA_ZB_OPA_INTER2 RM_RA_ZB_OPA_INTER ( 2 )
#define G_RM_AA_OPA_SURF RM_AA_OPA_SURF ( 1 )
#define G_RM_AA_OPA_SURF2 RM_AA_OPA_SURF ( 2 )
#define G_RM_AA_XLU_SURF RM_AA_XLU_SURF ( 1 )
#define G_RM_AA_XLU_SURF2 RM_AA_XLU_SURF ( 2 )
#define G_RM_AA_XLU_LINE RM_AA_XLU_LINE ( 1 )
#define G_RM_AA_XLU_LINE2 RM_AA_XLU_LINE ( 2 )
#define G_RM_AA_DEC_LINE RM_AA_DEC_LINE ( 1 )
#define G_RM_AA_DEC_LINE2 RM_AA_DEC_LINE ( 2 )
#define G_RM_AA_TEX_EDGE RM_AA_TEX_EDGE ( 1 )
#define G_RM_AA_TEX_EDGE2 RM_AA_TEX_EDGE ( 2 )
#define G_RM_AA_SUB_SURF RM_AA_SUB_SURF ( 1 )
#define G_RM_AA_SUB_SURF2 RM_AA_SUB_SURF ( 2 )
#define G_RM_AA_PCL_SURF RM_AA_PCL_SURF ( 1 )
#define G_RM_AA_PCL_SURF2 RM_AA_PCL_SURF ( 2 )
#define G_RM_AA_OPA_TERR RM_AA_OPA_TERR ( 1 )
#define G_RM_AA_OPA_TERR2 RM_AA_OPA_TERR ( 2 )
#define G_RM_AA_TEX_TERR RM_AA_TEX_TERR ( 1 )
#define G_RM_AA_TEX_TERR2 RM_AA_TEX_TERR ( 2 )
#define G_RM_AA_SUB_TERR RM_AA_SUB_TERR ( 1 )
#define G_RM_AA_SUB_TERR2 RM_AA_SUB_TERR ( 2 )
#define G_RM_RA_OPA_SURF RM_RA_OPA_SURF ( 1 )
#define G_RM_RA_OPA_SURF2 RM_RA_OPA_SURF ( 2 )
#define G_RM_ZB_OPA_SURF RM_ZB_OPA_SURF ( 1 )
#define G_RM_ZB_OPA_SURF2 RM_ZB_OPA_SURF ( 2 )
#define G_RM_ZB_XLU_SURF RM_ZB_XLU_SURF ( 1 )
#define G_RM_ZB_XLU_SURF2 RM_ZB_XLU_SURF ( 2 )
#define G_RM_ZB_OPA_DECAL RM_ZB_OPA_DECAL ( 1 )
#define G_RM_ZB_OPA_DECAL2 RM_ZB_OPA_DECAL ( 2 )
#define G_RM_ZB_XLU_DECAL RM_ZB_XLU_DECAL ( 1 )
#define G_RM_ZB_XLU_DECAL2 RM_ZB_XLU_DECAL ( 2 )
#define G_RM_ZB_CLD_SURF RM_ZB_CLD_SURF ( 1 )
#define G_RM_ZB_CLD_SURF2 RM_ZB_CLD_SURF ( 2 )
#define G_RM_ZB_OVL_SURF RM_ZB_OVL_SURF ( 1 )
#define G_RM_ZB_OVL_SURF2 RM_ZB_OVL_SURF ( 2 )
#define G_RM_ZB_PCL_SURF RM_ZB_PCL_SURF ( 1 )
#define G_RM_ZB_PCL_SURF2 RM_ZB_PCL_SURF ( 2 )
#define G_RM_OPA_SURF RM_OPA_SURF ( 1 )
#define G_RM_OPA_SURF2 RM_OPA_SURF ( 2 )
#define G_RM_XLU_SURF RM_XLU_SURF ( 1 )
#define G_RM_XLU_SURF2 RM_XLU_SURF ( 2 )
#define G_RM_CLD_SURF RM_CLD_SURF ( 1 )
#define G_RM_CLD_SURF2 RM_CLD_SURF ( 2 )
#define G_RM_TEX_EDGE RM_TEX_EDGE ( 1 )
#define G_RM_TEX_EDGE2 RM_TEX_EDGE ( 2 )
#define G_RM_PCL_SURF RM_PCL_SURF ( 1 )
#define G_RM_PCL_SURF2 RM_PCL_SURF ( 2 )
#define G_RM_ADD RM_ADD ( 1 )
#define G_RM_ADD2 RM_ADD ( 2 )
#define G_RM_NOOP RM_NOOP ( 1 )
#define G_RM_NOOP2 RM_NOOP ( 2 )
#define G_RM_VISCVG RM_VISCVG ( 1 )
#define G_RM_VISCVG2 RM_VISCVG ( 2 )
#define G_RM_OPA_CI RM_OPA_CI ( 1 )
#define G_RM_OPA_CI2 RM_OPA_CI ( 2 )
#define G_RM_FOG_SHADE_A GBL_c1 ( G_BL_CLR_FOG , G_BL_A_SHADE , G_BL_CLR_IN , G_BL_1MA )
#define G_RM_FOG_PRIM_A GBL_c1 ( G_BL_CLR_FOG , G_BL_A_FOG , G_BL_CLR_IN , G_BL_1MA )
#define G_RM_PASS GBL_c1 ( G_BL_CLR_IN , G_BL_0 , G_BL_CLR_IN , G_BL_1 )
#define G_DL_PUSH 0
#define G_DL_NOPUSH 1
#define gsDma1p(c, s, l, p) { ( _SHIFTL ( ( c ) , 24 , 8 ) | _SHIFTL ( ( p ) , 16 , 8 ) | _SHIFTL ( ( l ) , 0 , 16 ) \
    ) , ( unsigned int ) ( s ) }
#define gsSPVertex(v, n, v0) { ( _SHIFTL ( G_VTX , 24 , 8 ) | _SHIFTL ( ( n ) , 12 , 8 ) | _SHIFTL ( ( v0 ) + ( n ) \
    , 1 , 7 ) ) , ( unsigned int ) ( v ) }
#define gsSPDisplayList(dl) gsDma1p ( G_DL , dl , 0 , G_DL_PUSH )
#define gsSPBranchList(dl) gsDma1p ( G_DL , dl , 0 , G_DL_NOPUSH )
#define __gsSP1Triangle_w1(v0, v1, v2) ( _SHIFTL ( ( v0 ) * 2 , 16 , 8 ) | _SHIFTL ( ( v1 ) * 2 , 8 , 8 ) | _SHIFTL \
    ( ( v2 ) * 2 , 0 , 8 ) )
#define __gsSP1Triangle_w1f(v0, v1, v2, flag) ( ( ( flag ) == 0 ) ? __gsSP1Triangle_w1 ( v0 , v1 , v2 ) : ( ( flag ) \
    == 1 ) ? __gsSP1Triangle_w1 ( v1 , v2 , v0 ) : __gsSP1Triangle_w1 ( v2 , v0 , v1 ) )
#define gsSP1Triangle(v0, v1, v2, flag) { ( _SHIFTL ( G_TRI1 , 24 , 8 ) | __gsSP1Triangle_w1f ( v0 , v1 , v2 , flag \
    ) ) , 0 }
#define gsSP2Triangles(v00, v01, v02, flag0, v10, v11, v12, flag1) { ( _SHIFTL ( G_TRI2 , 24 , 8 ) | \
    __gsSP1Triangle_w1f ( v00 , v01 , v02 , flag0 ) ) , __gsSP1Triangle_w1f ( v10 , v11 , v12 , flag1 ) }
#define gsSPTexture(s, t, level, tile, on) { ( _SHIFTL ( G_TEXTURE , 24 , 8 ) | _SHIFTL ( BOWTIE_VAL , 16 , 8 ) | \
    _SHIFTL ( ( level ) , 11 , 3 ) | _SHIFTL ( ( tile ) , 8 , 3 ) | _SHIFTL ( ( on ) , 1 , 7 ) ) , ( _SHIFTL ( ( s ) \
    , 16 , 16 ) | _SHIFTL ( ( t ) , 0 , 16 ) ) }
#define gsSPEndDisplayList() { _SHIFTL ( G_ENDDL , 24 , 8 ) , 0 }
#define gsSPGeometryMode(c, s) { ( _SHIFTL ( G_GEOMETRYMODE , 24 , 8 ) | _SHIFTL ( ~ ( u32 ) ( c ) , 0 , 24 ) ) , ( \
    u32 ) ( s ) }
#define gsSPSetGeometryMode(word) gsSPGeometryMode ( 0 , ( word ) )
#define gsSPClearGeometryMode(word) gsSPGeometryMode ( ( word ) , 0 )
#define gsSPLoadGeometryMode(word) gsSPGeometryMode ( - 1 , ( word ) )
#define gsSPSetOtherMode(cmd, sft, len, data) { ( _SHIFTL ( cmd , 24 , 8 ) | _SHIFTL ( 32 - ( sft ) - ( len ) , 8 , \
    8 ) | _SHIFTL ( ( len ) - 1 , 0 , 8 ) ) , ( unsigned int ) ( data ) }
#define gsDPSetCycleType(type) gsSPSetOtherMode ( G_SETOTHERMODE_H , G_MDSFT_CYCLETYPE , 2 , type )
#define gsDPSetTextureLUT(type) gsSPSetOtherMode ( G_SETOTHERMODE_H , G_MDSFT_TEXTLUT , 2 , type )
#define gsDPSetTextureFilter(type) gsSPSetOtherMode ( G_SETOTHERMODE_H , G_MDSFT_TEXTFILT , 2 , type )
#define gsDPSetAlphaCompare(type) gsSPSetOtherMode ( G_SETOTHERMODE_L , G_MDSFT_ALPHACOMPARE , 2 , type )
#define gsDPSetRenderMode(c0, c1) gsSPSetOtherMode ( G_SETOTHERMODE_L , G_MDSFT_RENDERMODE , 29 , ( c0 ) | ( c1 ) )
#define gsSetImage(cmd, fmt, siz, width, i) { ( _SHIFTL ( cmd , 24 , 8 ) | _SHIFTL ( fmt , 21 , 3 ) | _SHIFTL ( siz \
    , 19 , 2 ) | _SHIFTL ( ( width ) - 1 , 0 , 12 ) ) , ( unsigned int ) ( i ) }
#define gsDPSetTextureImage(f, s, w, i) gsSetImage ( G_SETTIMG , f , s , w , i )
#define GCCc0w0(saRGB0, mRGB0, saA0, mA0) ( _SHIFTL ( ( saRGB0 ) , 20 , 4 ) | _SHIFTL ( ( mRGB0 ) , 15 , 5 ) | \
    _SHIFTL ( ( saA0 ) , 12 , 3 ) | _SHIFTL ( ( mA0 ) , 9 , 3 ) )
#define GCCc1w0(saRGB1, mRGB1) ( _SHIFTL ( ( saRGB1 ) , 5 , 4 ) | _SHIFTL ( ( mRGB1 ) , 0 , 5 ) )
#define GCCc0w1(sbRGB0, aRGB0, sbA0, aA0) ( _SHIFTL ( ( sbRGB0 ) , 28 , 4 ) | _SHIFTL ( ( aRGB0 ) , 15 , 3 ) | \
    _SHIFTL ( ( sbA0 ) , 12 , 3 ) | _SHIFTL ( ( aA0 ) , 9 , 3 ) )
#define GCCc1w1(sbRGB1, saA1, mA1, aRGB1, sbA1, aA1) ( _SHIFTL ( ( sbRGB1 ) , 24 , 4 ) | _SHIFTL ( ( saA1 ) , 21 , 3 \
    ) | _SHIFTL ( ( mA1 ) , 18 , 3 ) | _SHIFTL ( ( aRGB1 ) , 6 , 3 ) | _SHIFTL ( ( sbA1 ) , 3 , 3 ) | _SHIFTL ( ( \
    aA1 ) , 0 , 3 ) )
#define gsDPSetCombineLERP(a0, b0, c0, d0, Aa0, Ab0, Ac0, Ad0, a1, b1, c1, d1, Aa1, Ab1, Ac1, Ad1) { ( _SHIFTL ( \
    G_SETCOMBINE , 24 , 8 ) | _SHIFTL ( GCCc0w0 ( G_CCMUX_ ## a0 , G_CCMUX_ ## c0 , G_ACMUX_ ## Aa0 , G_ACMUX_ ## \
    Ac0 ) | GCCc1w0 ( G_CCMUX_ ## a1 , G_CCMUX_ ## c1 ) , 0 , 24 ) ) , ( unsigned int ) ( GCCc0w1 ( G_CCMUX_ ## b0 , \
    G_CCMUX_ ## d0 , G_ACMUX_ ## Ab0 , G_ACMUX_ ## Ad0 ) | GCCc1w1 ( G_CCMUX_ ## b1 , G_ACMUX_ ## Aa1 , G_ACMUX_ ## \
    Ac1 , G_CCMUX_ ## d1 , G_ACMUX_ ## Ab1 , G_ACMUX_ ## Ad1 ) ) }
#define gsDPSetColor(c, d) { _SHIFTL ( c , 24 , 8 ) , ( unsigned int ) ( d ) }
#define sDPRGBColor(cmd, r, g, b, a) gsDPSetColor ( cmd , ( _SHIFTL ( r , 24 , 8 ) | _SHIFTL ( g , 16 , 8 ) | \
    _SHIFTL ( b , 8 , 8 ) | _SHIFTL ( a , 0 , 8 ) ) )
#define gsDPSetEnvColor(r, g, b, a) sDPRGBColor ( G_SETENVCOLOR , r , g , b , a )
#define gsDPSetPrimColor(m, l, r, g, b, a) { ( _SHIFTL ( G_SETPRIMCOLOR , 24 , 8 ) | _SHIFTL ( m , 8 , 8 ) | _SHIFTL \
    ( l , 0 , 8 ) ) , ( _SHIFTL ( r , 24 , 8 ) | _SHIFTL ( g , 16 , 8 ) | _SHIFTL ( b , 8 , 8 ) | _SHIFTL ( a , 0 , \
    8 ) ) }
#define G_TX_LOADTILE 7
#define G_TX_RENDERTILE 0
#define G_TX_NOMIRROR ( 0 << 0 )
#define G_TX_WRAP ( 0 << 1 )
#define G_TX_MIRROR ( 1 << 0 )
#define G_TX_CLAMP ( 1 << 1 )
#define G_TX_NOMASK 0
#define G_TX_NOLOD 0
#define MAX(a, b) ( ( a ) > ( b ) ? ( a ) : ( b ) )
#define MIN(a, b) ( ( a ) < ( b ) ? ( a ) : ( b ) )
#define G_TX_DXT_FRAC 11
#define G_TX_LDBLK_MAX_TXL 2047
#define TXL2WORDS(txls, b_txl) MAX ( 1 , ( ( txls ) * ( b_txl ) / 8 ) )
#define CALC_DXT(width, b_txl) ( ( ( 1 << G_TX_DXT_FRAC ) + TXL2WORDS ( width , b_txl ) - 1 ) / TXL2WORDS ( width , \
    b_txl ) )
#define TXL2WORDS_4b(txls) MAX ( 1 , ( ( txls ) / 16 ) )
#define CALC_DXT_4b(width) ( ( ( 1 << G_TX_DXT_FRAC ) + TXL2WORDS_4b ( width ) - 1 ) / TXL2WORDS_4b ( width ) )
#define gsDPLoadTileGeneric(c, tile, uls, ult, lrs, lrt) { ( _SHIFTL ( c , 24 , 8 ) | _SHIFTL ( uls , 12 , 12 ) | \
    _SHIFTL ( ult , 0 , 12 ) ) , ( _SHIFTL ( tile , 24 , 3 ) | _SHIFTL ( lrs , 12 , 12 ) | _SHIFTL ( lrt , 0 , 12 ) \
    ) }
#define gsDPSetTileSize(t, uls, ult, lrs, lrt) gsDPLoadTileGeneric ( G_SETTILESIZE , t , uls , ult , lrs , lrt )
#define gsDPSetTile(fmt, siz, line, tmem, tile, palette, cmt, maskt, shiftt, cms, masks, shifts) { ( _SHIFTL ( \
    G_SETTILE , 24 , 8 ) | _SHIFTL ( fmt , 21 , 3 ) | _SHIFTL ( siz , 19 , 2 ) | _SHIFTL ( line , 9 , 9 ) | _SHIFTL \
    ( tmem , 0 , 9 ) ) , ( _SHIFTL ( tile , 24 , 3 ) | _SHIFTL ( palette , 20 , 4 ) | _SHIFTL ( cmt , 18 , 2 ) | \
    _SHIFTL ( maskt , 14 , 4 ) | _SHIFTL ( shiftt , 10 , 4 ) | _SHIFTL ( cms , 8 , 2 ) | _SHIFTL ( masks , 4 , 4 ) | \
    _SHIFTL ( shifts , 0 , 4 ) ) }
#define gsDPLoadBlock(tile, uls, ult, lrs, dxt) { ( _SHIFTL ( G_LOADBLOCK , 24 , 8 ) | _SHIFTL ( uls , 12 , 12 ) | \
    _SHIFTL ( ult , 0 , 12 ) ) , ( _SHIFTL ( tile , 24 , 3 ) | _SHIFTL ( ( MIN ( lrs , G_TX_LDBLK_MAX_TXL ) ) , 12 , \
    12 ) | _SHIFTL ( dxt , 0 , 12 ) ) }
#define gsDPLoadTLUTCmd(tile, count) { _SHIFTL ( G_LOADTLUT , 24 , 8 ) , ( _SHIFTL ( ( tile ) , 24 , 3 ) | _SHIFTL ( \
    ( count ) , 14 , 10 ) ) }
#define gsDPLoadTextureBlock(timg, fmt, siz, width, height, pal, cms, cmt, masks, maskt, shifts, shiftt) \
    gsDPSetTextureImage ( fmt , siz ## _LOAD_BLOCK , 1 , timg ) , gsDPSetTile ( fmt , siz ## _LOAD_BLOCK , 0 , 0 , \
    G_TX_LOADTILE , 0 , cmt , maskt , shiftt , cms , masks , shifts ) , gsDPLoadSync ( ) , gsDPLoadBlock ( \
    G_TX_LOADTILE , 0 , 0 , ( ( ( width ) * ( height ) + siz ## _INCR ) >> siz ## _SHIFT ) - 1 , CALC_DXT ( width , \
    siz ## _BYTES ) ) , gsDPPipeSync ( ) , gsDPSetTile ( fmt , siz , ( ( ( ( width ) * siz ## _LINE_BYTES ) + 7 ) >> \
    3 ) , 0 , G_TX_RENDERTILE , pal , cmt , maskt , shiftt , cms , masks , shifts ) , gsDPSetTileSize ( \
    G_TX_RENDERTILE , 0 , 0 , ( ( width ) - 1 ) << G_TEXTURE_IMAGE_FRAC , ( ( height ) - 1 ) << G_TEXTURE_IMAGE_FRAC \
    )
#define gsDPLoadTextureBlock_4b(timg, fmt, width, height, pal, cms, cmt, masks, maskt, shifts, shiftt) \
    gsDPSetTextureImage ( fmt , G_IM_SIZ_16b , 1 , timg ) , gsDPSetTile ( fmt , G_IM_SIZ_16b , 0 , 0 , G_TX_LOADTILE \
    , 0 , cmt , maskt , shiftt , cms , masks , shifts ) , gsDPLoadSync ( ) , gsDPLoadBlock ( G_TX_LOADTILE , 0 , 0 , \
    ( ( ( width ) * ( height ) + 3 ) >> 2 ) - 1 , CALC_DXT_4b ( width ) ) , gsDPPipeSync ( ) , gsDPSetTile ( fmt , \
    G_IM_SIZ_4b , ( ( ( ( width ) >> 1 ) + 7 ) >> 3 ) , 0 , G_TX_RENDERTILE , pal , cmt , maskt , shiftt , cms , \
    masks , shifts ) , gsDPSetTileSize ( G_TX_RENDERTILE , 0 , 0 , ( ( width ) - 1 ) << G_TEXTURE_IMAGE_FRAC , ( ( \
    height ) - 1 ) << G_TEXTURE_IMAGE_FRAC )
#define gsDPLoadTLUT_pal16(pal, dram) gsDPSetTextureImage ( G_IM_FMT_RGBA , G_IM_SIZ_16b , 1 , dram ) , gsDPTileSync \
    ( ) , gsDPSetTile ( 0 , 0 , 0 , ( 256 + ( ( ( pal ) & 0xF ) * 16 ) ) , G_TX_LOADTILE , 0 , 0 , 0 , 0 , 0 , 0 , 0 \
    ) , gsDPLoadSync ( ) , gsDPLoadTLUTCmd ( G_TX_LOADTILE , 15 ) , gsDPPipeSync ( )
#define gsDPLoadTLUT_pal256(dram) gsDPSetTextureImage ( G_IM_FMT_RGBA , G_IM_SIZ_16b , 1 , dram ) , gsDPTileSync ( ) \
    , gsDPSetTile ( 0 , 0 , 0 , 256 , G_TX_LOADTILE , 0 , 0 , 0 , 0 , 0 , 0 , 0 ) , gsDPLoadSync ( ) , \
    gsDPLoadTLUTCmd ( G_TX_LOADTILE , 255 ) , gsDPPipeSync ( )
#define gsDPNoParam(cmd) { _SHIFTL ( cmd , 24 , 8 ) , 0 }
#define gsDPTileSync() gsDPNoParam ( G_RDPTILESYNC )
#define gsDPPipeSync() gsDPNoParam ( G_RDPPIPESYNC )
#define gsDPLoadSync() gsDPNoParam ( G_RDPLOADSYNC )
"""


# ---------------------------------------------------------------------------------------------------------------------
# Headers: their #defines and enum constants, for a caller's names (tools/scenekit.py's scene_names)


def read_header(text, defined=(), macros=None):
    """(the #defines a header's text leaves active, {enum constant: value}): `defined` the names taken as defined by
    the build (-D), `macros` the ones known before it (each read here is added to it). Conditionals are taken as C
    takes them; an enum whose body has a directive in it (an X macro's list) is left out whole, and so is every
    constant after one whose value can't be worked out"""
    macros = {} if macros is None else macros
    for name in defined:
        macros.setdefault(name, (None, ("1",)))
    pp = _Preprocessor(macros)
    out, body, stack, active = {}, [], [], True
    for line in _lines(text):
        m = _DIRECTIVE.match(line)
        if not m:
            if active:
                body.append(line)
            continue
        d, rest = m.group(1), m.group(2)
        if d in ("if", "ifdef", "ifndef"):
            if not active:
                cond = False
            elif d == "ifdef":
                cond = rest.split()[0] in macros
            elif d == "ifndef":
                cond = rest.split()[0] not in macros
            else:
                cond = pp.condition(rest)
            stack.append((active, cond))
            active = active and cond
        elif d == "elif":
            parent, taken = stack.pop()
            cond = parent and not taken and pp.condition(rest)
            stack.append((parent, taken or cond))
            active = cond
        elif d == "else":
            parent, taken = stack.pop()
            stack.append((parent, True))
            active = parent and not taken
        elif d == "endif":
            active = stack.pop()[0]
        elif not active:
            continue
        elif d == "define":
            name, params, tokens = _parse_define(rest)
            macros[name] = out[name] = (params, tokens)
            pp.forget()
        elif d == "undef":
            macros.pop(rest.strip(), None)
            out.pop(rest.strip(), None)
            pp.forget()
        else:
            body.append(" @DIRECTIVE@ ")
    return out, _enums("\n".join(body), pp)


def _enums(text, pp):
    values = {}
    for m in re.finditer(r"\benum\b\s*\w*\s*\{([^{}]*)\}", text):
        if "@DIRECTIVE@" in m.group(1):
            continue
        last = None
        for piece in _split(tuple(tokenize(m.group(1)))):
            if not piece:
                continue
            try:
                if len(piece) > 1:
                    if piece[1] != "=":
                        raise BinError("not an enum constant")
                    last = pp.value(piece[2:], extra=values)
                else:
                    last = _arith("+", last, _ONE) if last is not None else _ZERO
            except BinError:
                break
            values[piece[0]] = last[0]
    return values


def _split(toks):
    """A token list's pieces between its commas outside brackets"""
    out, depth, start = [], 0, 0
    for i, t in enumerate(toks):
        if t in "([{":
            depth += 1
        elif t in ")]}":
            depth -= 1
        elif t == "," and depth == 0:
            out.append(toks[start:i])
            start = i + 1
    out.append(toks[start:])
    return out


# ---------------------------------------------------------------------------------------------------------------------
# The preprocessor's expansion, and the expressions' values


class _Preprocessor:
    """Expands macros and works out expressions' values; `values` the names that are numbers, `symbols` the file's
    objects ({name: (type, is an array)}), for addresses"""

    def __init__(self, macros, values=None):
        self.macros = macros
        self.values = values if values is not None else {}
        self.symbols = {}
        self._expanded = {}
        self._valued = {}
        self._extra = None

    def forget(self):
        self._expanded.clear()
        self._valued.clear()

    # Expansion

    def expand(self, toks, hide=frozenset()):
        out = []
        i, n = 0, len(toks)
        macros = self.macros
        while i < n:
            t = toks[i]
            m = macros.get(t)
            if m is None or t in hide:
                out.append(t)
                i += 1
                continue
            params, body = m
            if params is None:
                key = (t, None, hide)
                got = self._expanded.get(key)
                if got is None:
                    got = self._expanded[key] = tuple(self.expand(body, hide | {t}))
                i += 1
            elif i + 1 < n and toks[i + 1] == "(":
                args, i = _args(toks, i + 2, t)
                key = (t, args, hide)
                got = self._expanded.get(key)
                if got is None:
                    got = self._expanded[key] = tuple(self._invoke(t, params, body, args, hide))
            else:
                out.append(t)
                i += 1
                continue
            if got and got[-1] in macros and macros[got[-1]][0] is not None and got[-1] not in hide and i < n and \
                    toks[i] == "(":
                raise BinError(f"{t}: its expansion ends in the macro {got[-1]}, whose arguments come after it (not "
                               "taken by the backend)")
            out.extend(got)
        return out

    def _invoke(self, name, params, body, args, hide):
        if params and params[-1] == "...":
            raise BinError(f"{name}: a variadic macro (not taken by the backend)")
        if len(params) != len(args) and not (not params and args == ((),)):
            raise BinError(f"{name}: {len(args)} arguments, for {len(params)} parameters")
        where = {p: k for k, p in enumerate(params)}
        out, pasted = [], False
        for k, t in enumerate(body):
            if t == "##":
                pasted = True
                continue
            if t == "#" and k + 1 < len(body) and body[k + 1] in where:
                raise BinError(f"{name}: a # (a string, not taken by the backend)")
            raw = k + 1 < len(body) and body[k + 1] == "##" or pasted
            if t in where:
                got = list(args[where[t]]) if raw else self.expand(args[where[t]], hide)
            else:
                got = [t]
            if pasted and out and got:
                joined = out[-1] + got[0]
                if len(tokenize(joined)) != 1:
                    raise BinError(f"{name}: ## makes {joined!r}, not one token")
                out[-1:] = [joined] + got[1:]
            else:
                out.extend(got)
            pasted = False
        return self.expand(out, hide | {name})

    # Values

    def condition(self, rest):
        """A #if's or #elif's condition: `defined` asked, then names left over 0, as C takes them"""
        toks, out, i = tokenize(rest), [], 0
        while i < len(toks):
            if toks[i] == "defined":
                name = toks[i + 2] if toks[i + 1] == "(" else toks[i + 1]
                out.append("1" if name in self.macros else "0")
                i += 4 if toks[i + 1] == "(" else 2
            else:
                out.append(toks[i])
                i += 1
        out = ["0" if _ident(t) and t not in _WORDS and t not in _SCALARS else t for t in self.expand(out)]
        return bool(self.value(out)[0])

    def value(self, toks, extra=None):
        """An expression's value: a number (v, unsigned, width) or an Addr"""
        if len(toks) == 1 and toks[0][0].isdigit():
            return literal(toks[0])
        if len(toks) == 2 and toks[0] == "-" and toks[1][0].isdigit():
            v = literal(toks[1])
            return _norm(-v[0], v[1], v[2])
        key = tuple(toks)
        got = self._valued.get(key) if extra is None else None
        if got is not None:
            return got
        toks = self.expand(toks)
        self._extra = extra
        v, i = self._ternary(toks, 0, False)
        if i != len(toks):
            raise BinError(f"`{' '.join(toks[i:i + 8])}` after an expression")
        v = self._rvalue(v)
        if extra is None:
            self._valued[key] = v
        return v

    def _rvalue(self, v):
        if isinstance(v, tuple) and v and isinstance(v[0], str):
            kind, name = v[0], v[1]
            t, is_array = self.symbols[name]
            if kind == "sym" and is_array:
                return Addr(name, 0, t.size)
            raise BinError(f"{name}: an object's contents read in an expression (only its address is taken)")
        return v

    def _ternary(self, toks, i, dead):
        cond, i = self._binary(toks, i, 0, dead)
        if i < len(toks) and toks[i] == "?":
            cond = self._rvalue(cond)
            if isinstance(cond, Addr):
                raise BinError("an address as a condition")
            yes = bool(cond[0])
            a, i = self._ternary(toks, i + 1, dead or not yes)
            if i >= len(toks) or toks[i] != ":":
                raise BinError("a ? without its :")
            b, i = self._ternary(toks, i + 1, dead or yes)
            a, b = self._rvalue(a), self._rvalue(b)
            if isinstance(a, Addr) or isinstance(b, Addr):
                return (a if yes else b), i
            u, w = _common(a, b)
            return _norm((a if yes else b)[0], u, w), i
        return cond, i

    def _binary(self, toks, i, level, dead):
        left, i = self._unary(toks, i, dead)
        while i < len(toks):
            op = toks[i]
            prec = _BINARY.get(op)
            if prec is None or prec <= level:
                break
            if op in ("&&", "||"):
                lv = self._rvalue(left)
                short = (not lv[0]) if op == "&&" else bool(lv[0])
                right, i = self._binary(toks, i + 1, prec, dead or short)
                left = _arith(op, lv, self._rvalue(right), dead)
            else:
                right, i = self._binary(toks, i + 1, prec, dead)
                left = _arith(op, self._rvalue(left), self._rvalue(right), dead)
        return left, i

    def _cast_type(self, toks, i):
        """(bits, signed) or "pointer" of a cast's type at toks[i] (after its `(`), and the index after its `)`; None
        when it isn't one"""
        j = i
        words = []
        while j < len(toks) and (toks[j] in _WORDS or toks[j] in _SCALARS or toks[j] in _POINTEES or toks[j] in TYPES):
            words.append(toks[j])
            j += 1
        if not words:
            return None, i
        stars = 0
        while j < len(toks) and toks[j] == "*":
            stars, j = stars + 1, j + 1
        if j >= len(toks) or toks[j] != ")":
            raise BinError(f"a cast to {' '.join(words)} not closed")
        if stars:
            return "pointer", j + 1
        if len(words) == 1 and words[0] in _SCALARS:
            return _SCALARS[words[0]], j + 1
        if any(w not in _WORDS for w in words):
            raise BinError(f"a cast to {' '.join(words)}")
        signed = "unsigned" not in words
        bits = 64 if words.count("long") == 2 else 8 if "char" in words else 16 if "short" in words else 32
        if words == ["char"]:
            signed = False  # (IDO's char is unsigned)
        return (bits, signed), j + 1

    def _unary(self, toks, i, dead):
        if i >= len(toks):
            raise BinError("an expression cut short")
        t = toks[i]
        if t == "(":
            cast, j = self._cast_type(toks, i + 1)
            if cast is not None:
                v, j = self._unary(toks, j, dead)
                v = self._rvalue(v)
                return (v if cast == "pointer" else _cast(cast[0], cast[1], v)), j
            v, j = self._ternary(toks, i + 1, dead)
            if j >= len(toks) or toks[j] != ")":
                raise BinError("a ( not closed")
            return self._postfix(toks, j + 1, v, dead)
        if t in ("-", "+", "~", "!"):
            v, j = self._unary(toks, i + 1, dead)
            v = self._rvalue(v)
            if isinstance(v, Addr):
                raise BinError(f"an address in `{t}`")
            if t == "-":
                return _norm(-v[0], v[1], v[2]), j
            if t == "~":
                return _norm(~v[0], v[1], v[2]), j
            if t == "!":
                return (_ZERO if v[0] else _ONE), j
            return v, j
        if t == "&":
            v, j = self._unary(toks, i + 1, dead)
            if not (isinstance(v, tuple) and v and isinstance(v[0], str)):
                raise BinError("& of something that isn't an object")
            sym_t, is_array = self.symbols[v[1]]
            if v[0] == "elem":
                return Addr(v[1], v[2] * sym_t.size, sym_t.size), j
            return Addr(v[1], 0, sym_t.size), j
        if t == "sizeof":
            raise BinError("sizeof (not taken by the backend)")
        if t[0].isdigit():
            return self._postfix(toks, i + 1, literal(t), dead)
        if _ident(t):
            if self._extra is not None and t in self._extra:
                return _number(self._extra[t]), i + 1
            if t in self.values:
                return _number(self.values[t]), i + 1
            if t in self.symbols:
                return self._postfix(toks, i + 1, ("sym", t), dead)
            if t in self.macros:
                raise BinError(f"{t}: a macro taking arguments, without them")
            raise BinError(f"{t}: a name the backend doesn't know (not in its names, nor declared in the file)")
        raise BinError(f"`{t}` where a value goes")

    def _postfix(self, toks, i, v, dead):
        while i < len(toks) and toks[i] == "[":
            if not (isinstance(v, tuple) and v and v[0] == "sym"):
                raise BinError("[] on something that isn't an array")
            index, i = self._ternary(toks, i + 1, dead)
            if i >= len(toks) or toks[i] != "]":
                raise BinError("a [ not closed")
            v = ("elem", v[1], self._rvalue(index)[0])
            i += 1
        if i < len(toks) and toks[i] in (".", "->", "("):
            raise BinError(f"`{toks[i]}` (a member, or a call: not taken by the backend)")
        return v, i


def _args(toks, i, name):
    """A macro's arguments (tuples of tokens) from toks[i] (after its `(`), and the index after its `)`"""
    args, depth, start = [], 0, i
    while i < len(toks):
        t = toks[i]
        if t == "(":
            depth += 1
        elif t == ")":
            if depth == 0:
                args.append(tuple(toks[start:i]))
                return tuple(args), i + 1
            depth -= 1
        elif t == "," and depth == 0:
            args.append(tuple(toks[start:i]))
            start = i + 1
        i += 1
    raise BinError(f"{name}: its arguments not closed")


# ---------------------------------------------------------------------------------------------------------------------
# A file: its objects laid out as IDO lays out .data, and its relocations


class Unit:
    """An assembled file: its bytes (.data, padded to 16), {symbol: offset} of what it defines, and its relocations
    [(offset, symbol, addend)] (each a word that's the symbol's address plus the addend, once linked)"""

    def __init__(self, data, symbols, relocs):
        self.data, self.symbols, self.relocs = data, symbols, relocs

    def addresses(self, segment):
        """{symbol: its address} with the file linked at `segment`"""
        return {name: (segment << 24) + off for name, off in self.symbols.items()}

    def externs(self):
        """The symbols its relocations name that it doesn't define"""
        return sorted({sym for _, sym, _ in self.relocs if sym not in self.symbols})

    def link(self, segment, externs=None):
        """Its bytes linked at `segment`: each relocation the symbol's address (its own, or from `externs`) plus its
        addend"""
        out = bytearray(self.data)
        base = segment << 24
        for off, sym, addend in self.relocs:
            if sym in self.symbols:
                addr = base + self.symbols[sym]
            elif externs is not None and sym in externs:
                addr = externs[sym]
            else:
                raise BinError(f"{sym}: not defined in the file, and no address given for it")
            struct.pack_into(">I", out, off, (addr + addend) & 0xFFFFFFFF)
        return bytes(out)


class Assembler:
    """Assembles the kit's C into Units, with `names` ({name: an integer, or a macro {"params": [...] or None, "body":
    "C tokens"}}: tools/scenekit.py's scene_names) and the GBI above. One assembler for several files keeps what it
    has worked out (its macros' expansions, its values)"""

    def __init__(self, names):
        macros = dict(_gbi_macros())
        values = {"false": 0, "true": 1}
        macros["NULL"] = (None, ("0",))
        for name, v in names.items():
            if isinstance(v, bool) or not isinstance(v, (int, dict)):
                raise BinError(f"names: {name}: {v!r} is neither a number nor a macro")
            if isinstance(v, int):
                values[name] = v
            else:
                params = v.get("params")
                macros[name] = (tuple(params) if params is not None else None, tuple(tokenize(v["body"])))
        self._pp = _Preprocessor(macros, values)
        self._items = {}

    def assemble(self, text):
        """The Unit of a C file's text"""
        pp = self._pp
        own = []
        lines = []
        for line in _lines(text):
            m = _DIRECTIVE.match(line)
            if not m:
                lines.append(line)
                continue
            d, rest = m.group(1), m.group(2)
            if d == "include":
                continue
            if d == "define":
                name, params, tokens = _parse_define(rest)
                own.append((name, pp.macros.get(name)))
                pp.macros[name] = (params, tokens)
            elif d == "undef":
                own.append((rest.strip(), pp.macros.pop(rest.strip(), None)))
            else:
                raise BinError(f"#{d} (only #include, #define and #undef are taken by the backend)")
        if own:
            pp.forget()
            self._items.clear()
        pp.symbols = {}
        data, symbols, relocs = bytearray(), {}, []
        try:
            self._decls(tokenize("\n".join(lines)), data, symbols, relocs)
        finally:
            for name, old in reversed(own):
                if old is None:
                    pp.macros.pop(name, None)
                else:
                    pp.macros[name] = old
            if own:
                pp.forget()
                self._items.clear()
            # (values that name the file's symbols are its own)
            pp._valued = {k: v for k, v in pp._valued.items() if not isinstance(v, Addr)}
        data.extend(bytes(-len(data) % 16))
        return Unit(data, symbols, relocs)

    def _decls(self, toks, data, symbols, relocs):
        pp = self._pp
        i, n = 0, len(toks)
        while i < n:
            t = toks[i]
            if t == ";":
                i += 1
                continue
            m = pp.macros.get(t)
            if m is not None and m[0] is not None and i + 1 < n and toks[i + 1] == "(":
                start = i
                _, i = _args(toks, i + 2, t)
                self._decls(pp.expand(toks[start:i]), data, symbols, relocs)
                continue
            storage = None
            if t in ("static", "extern"):
                storage, i = t, i + 1
            if toks[i] in ("const", "volatile", "struct", "union", "enum", "typedef"):
                raise BinError(f"`{toks[i]}` in a declaration (the backend takes `[static|extern] TYPE name[...] = "
                               "{...};`: nothing const, which IDO would put in .rodata)")
            t = TYPES.get(toks[i])
            if t is None:
                raise BinError(f"{toks[i]}: a type the backend doesn't know (binkit.TYPES)")
            i += 1
            if toks[i] == "*":
                raise BinError(f"a pointer object ({toks[i + 1]}): not taken by the backend")
            name = toks[i]
            if not _ident(name):
                raise BinError(f"`{name}` where a name goes")
            i += 1
            count, is_array = None, False
            if toks[i] == "[":
                is_array = True
                j = toks.index("]", i)
                if j > i + 1:
                    count = pp.value(toks[i + 1:j])
                    if isinstance(count, Addr) or count[0] < 0:
                        raise BinError(f"{name}: its size isn't a number")
                    count = count[0]
                i = j + 1
            if storage == "extern":
                if toks[i] != ";":
                    raise BinError(f"{name}: an extern with an initializer")
                pp.symbols[name] = (t, is_array)
                i += 1
                continue
            if toks[i] != "=":
                raise BinError(f"{name}: defined without an initializer (IDO would put it in .bss)")
            if name in symbols:
                raise BinError(f"{name}: defined twice")
            i += 1
            if toks[i] == "{":
                pieces, i = _braced(toks, i)
                items = self._list(pieces)
            else:
                j = toks.index(";", i)
                items, i = [tuple(toks[i:j])], j
            if toks[i] != ";":
                raise BinError(f"{name}: no ; after its initializer")
            i += 1
            pp.symbols[name] = (t, is_array)
            align = max(4, t.align)
            data.extend(bytes(-len(data) % align))
            symbols[name] = start = len(data)
            if not is_array:
                data.extend(bytes(t.size))
                if t.kind == "int":
                    if len(items) != 1:
                        raise BinError(f"{name}: {len(items)} items for a {t.name}")
                    self._store(t, items[0][0] if isinstance(items[0], list) and len(items[0]) == 1 else items[0],
                                data, start, relocs, name)
                else:
                    self._brace(t, items, data, start, relocs, name)
            elif count is not None:
                data.extend(bytes(t.size * count))
                self._brace(_array(t, count), items, data, start, relocs, name)
            else:
                k = 0
                while k < len(items):
                    at = len(data)
                    data.extend(bytes(t.size))
                    if t.kind in ("struct", "union", "array"):
                        item = items[k]
                        if isinstance(item, list):
                            self._brace(t, item, data, at, relocs, name)
                            k += 1
                        else:
                            k = self._init(t, items, k, data, at, relocs, name)
                    else:
                        self._store(t, items[k], data, at, relocs, name)
                        k += 1
                if not items:
                    raise BinError(f"{name}: an array of unknown size with nothing in it")
            if is_array:
                pp.symbols[name] = (t, True)

    # Initializers: an item is a list (a brace's items) or a tuple of tokens (an expression)

    def _list(self, pieces):
        out = []
        for k, piece in enumerate(pieces):
            if not piece:
                if k != len(pieces) - 1:
                    raise BinError("an empty item between two commas")
                continue
            got = self._items.get(piece)
            if got is None:
                got = self._items[piece] = self._item(piece)
            out.extend(got)
        return out

    def _item(self, piece):
        pp = self._pp
        if piece[0] == "{":
            pieces, j = _braced(piece, 0)
            if j != len(piece):
                raise BinError(f"`{' '.join(piece[j:j + 8])}` after a brace's items")
            return [self._list(pieces)]
        m = pp.macros.get(piece[0])
        if m is not None and len(piece) > 1:
            expanded = tuple(pp.expand(piece))
            parts = _split(expanded)
            if expanded and (expanded[0] == "{" or len(parts) > 1):
                return self._list(parts)
            return [expanded]
        return [piece]

    def _brace(self, t, items, data, off, relocs, name):
        k = self._init(t, items, 0, data, off, relocs, name)
        if k < len(items):
            raise BinError(f"{name}: more items than its {t.name} holds")

    def _subobjects(self, t):
        if t.kind == "struct":
            return [(ft, o) for _, ft, o in t.fields]
        if t.kind == "union":
            return [(t.fields[0][1], 0)]
        return [(t.elem, k * t.elem.size) for k in range(t.count)]

    def _init(self, t, items, k, data, off, relocs, name):
        """The aggregate t at data[off] from items[k:] (C's brace elision): the index after what it took"""
        for sub, o in self._subobjects(t):
            if k >= len(items):
                break
            item = items[k]
            if sub.kind in ("struct", "union", "array"):
                if isinstance(item, list):
                    self._brace(sub, item, data, off + o, relocs, name)
                    k += 1
                else:
                    k = self._init(sub, items, k, data, off + o, relocs, name)
            else:
                if isinstance(item, list):
                    if len(item) != 1 or isinstance(item[0], list):
                        raise BinError(f"{name}: a brace of {len(item)} items for a {sub.name}")
                    item = item[0]
                self._store(sub, item, data, off + o, relocs, name)
                k += 1
        return k

    def _store(self, t, item, data, off, relocs, name):
        if isinstance(item, list):
            raise BinError(f"{name}: a brace for a {t.name}")
        v = self._pp.value(item)
        if isinstance(v, Addr):
            if t.size != 4:
                raise BinError(f"{name}: the address {v} in a {t.size}-byte {t.name}")
            relocs.append((off, v.sym, v.off))
            return
        n = t.size
        data[off:off + n] = (v[0] & ((1 << (8 * n)) - 1)).to_bytes(n, "big")


def _braced(toks, i):
    """The pieces (tuples, split at its commas) of the brace that opens at toks[i], and the index after it"""
    pieces, depth, start = [], 0, i + 1
    n = len(toks)
    j = i + 1
    while j < n:
        t = toks[j]
        if t == "{" or t == "(" or t == "[":
            depth += 1
        elif t == "}" or t == ")" or t == "]":
            if depth == 0:
                if t != "}":
                    raise BinError(f"a {t} closing a brace")
                pieces.append(tuple(toks[start:j]))
                return pieces, j + 1
            depth -= 1
        elif t == "," and depth == 0:
            pieces.append(tuple(toks[start:j]))
            start = j + 1
        j += 1
    raise BinError("a brace not closed")


_GBI_MACROS = None


def _gbi_macros():
    global _GBI_MACROS
    if _GBI_MACROS is None:
        _GBI_MACROS, _ = read_header(GBI)
    return _GBI_MACROS
