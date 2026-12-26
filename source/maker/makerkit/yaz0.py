"""
Yaz0, the game's file compression (the decomp's src/boot/yaz0.c reads it): a project's scene and room files are
compressed with it when that makes them smaller, as the game's own are, so DmaMgr decompresses them as it reads them.

A Yaz0 stream is a 16-byte header ("Yaz0", the decompressed size, eight zeros), then groups of eight tokens, each
group led by a byte whose bits (from the top) say which tokens are literal bytes (1) and which are copies of what's
already written (0): two bytes NB BB (a copy of N + 2 bytes from B + 1 back, N 1 to 15) or three, 0B BB NN (NN + 0x12
bytes, 18 to 273). The window is 4096 bytes.

The search for repeats is zlib's (the standard library's, in Pyodide too): raw deflate with a 4096-byte window and
fixed Huffman codes, whose matches (3 to 258 bytes, at most 3834 back) are all ones Yaz0 can say. compress() reads
deflate's tokens back out of its fixed codes and writes them as Yaz0's: the search runs at C's speed, and only the
tokens pass through Python. zlib's level is the search's depth (9, its deepest, by default).
"""

import struct
import zlib

from .base import MakerError

MAGIC = b"Yaz0"
HEADER = 16
WINDOW_BITS = 12  # 4096 bytes: zlib keeps its matches within 4096 - 262 of where they're used

# Deflate's length and distance codes (RFC 1951, 3.2.5)
_LEN_BASE = [3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 17, 19, 23, 27, 31, 35, 43, 51, 59, 67, 83, 99, 115, 131, 163, 195,
             227, 258]
_LEN_EXTRA = [0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 1, 1, 2, 2, 2, 2, 3, 3, 3, 3, 4, 4, 4, 4, 5, 5, 5, 5, 0]
_DIST_BASE = [1, 2, 3, 4, 5, 7, 9, 13, 17, 25, 33, 49, 65, 97, 129, 193, 257, 385, 513, 769, 1025, 1537, 2049, 3073,
              4097, 6145, 8193, 12289, 16385, 24577]
_DIST_EXTRA = [0, 0, 0, 0, 1, 1, 2, 2, 3, 3, 4, 4, 5, 5, 6, 6, 7, 7, 8, 8, 9, 9, 10, 10, 11, 11, 12, 12, 13, 13]


def _reverse(code, bits):
    out = 0
    for _ in range(bits):
        out = (out << 1) | (code & 1)
        code >>= 1
    return out


def _fixed_tables():
    """The fixed literal/length code as two 512-entry tables, indexed by the next nine bits of the stream (deflate
    sends a code's top bit first): each entry's symbol (a length's as -(its index + 1)) and its code's length"""
    sym = [0] * 512
    size = [0] * 512
    codes = []
    for s in range(288):
        if s < 144:
            codes.append((s, 0x30 + s, 8))
        elif s < 256:
            codes.append((s, 0x190 + s - 144, 9))
        elif s < 280:
            codes.append((s, s - 256, 7))
        else:
            codes.append((s, 0xC0 + s - 280, 8))
    for s, code, bits in codes:
        r = _reverse(code, bits)
        for fill in range(1 << (9 - bits)):
            i = r | (fill << bits)
            sym[i] = s if s < 256 else (-1 if s == 256 else -(s - 257) - 2)
            size[i] = bits
    dist = [_reverse(c, 5) for c in range(32)]
    return sym, size, dist


_SYM, _SIZE, _DIST = _fixed_tables()


def _tokens_to_yaz0(stream, size):
    """Deflate's raw stream (fixed codes and stored blocks only) written again as Yaz0's tokens"""
    out = bytearray(MAGIC + struct.pack(">I", size) + bytes(8))
    sym_of, size_of, dist_of = _SYM, _SIZE, _DIST
    len_base, len_extra, dist_base, dist_extra = _LEN_BASE, _LEN_EXTRA, _DIST_BASE, _DIST_EXTRA
    append = out.append
    code_at = len(out)
    append(0)
    code = 0
    count = 0
    written = 0
    win = nb = k = 0
    last = False
    while not last:
        if nb < 32:
            win |= int.from_bytes(stream[k:k + 4], "little") << nb
            nb += 32
            k += 4
        last = win & 1
        kind = (win >> 1) & 3
        win >>= 3
        nb -= 3
        if kind == 0:
            # A stored block: its bytes, as literals (from the next whole byte)
            drop = nb & 7
            win >>= drop
            nb -= drop
            k -= nb >> 3
            win = nb = 0
            n = stream[k] | (stream[k + 1] << 8)
            k += 4
            for b in stream[k:k + n]:
                code |= 0x80 >> count
                append(b)
                count += 1
                if count == 8:
                    out[code_at] = code
                    code_at = len(out)
                    append(0)
                    code = count = 0
            k += n
            written += n
            continue
        if kind != 1:
            raise MakerError("internal: zlib wrote a block of dynamic codes (Yaz0 needs its fixed ones)")
        while True:
            if nb < 32:
                win |= int.from_bytes(stream[k:k + 4], "little") << nb
                nb += 32
                k += 4
            c = win & 511
            s = sym_of[c]
            b = size_of[c]
            win >>= b
            nb -= b
            if s >= 0:
                code |= 0x80 >> count
                append(s)
                written += 1
            elif s == -1:
                break
            else:
                s = -s - 2
                e = len_extra[s]
                n = len_base[s] + (win & ((1 << e) - 1))
                win >>= e
                d = dist_of[(win & 31)]
                win >>= 5
                e = dist_extra[d]
                dist = dist_base[d] + (win & ((1 << e) - 1)) - 1
                win >>= e
                nb -= 5 + len_extra[s] + e
                if n < 18:
                    append(((n - 2) << 4) | (dist >> 8))
                    append(dist & 0xFF)
                else:
                    append(dist >> 8)
                    append(dist & 0xFF)
                    append(n - 0x12)
                written += n
            count += 1
            if count == 8:
                out[code_at] = code
                code_at = len(out)
                append(0)
                code = count = 0
    if count:
        out[code_at] = code
    else:
        del out[code_at]
    if written != size:
        raise MakerError(f"internal: Yaz0 wrote {written} bytes of {size}")
    return bytes(out)


def compress(data, level=9):
    """`data` as a Yaz0 stream (its header and tokens, unpadded)"""
    data = bytes(data)
    z = zlib.compressobj(level, zlib.DEFLATED, -WINDOW_BITS, 9, getattr(zlib, "Z_FIXED", 4))
    stream = z.compress(data) + z.flush()
    return _tokens_to_yaz0(stream + bytes(8), len(data))


def decompress(data, upto=None):
    """A Yaz0 stream decoded (makerkit's own check of what it wrote, and the game's files it reads: gameroom.py; the
    game's reader is src/boot/yaz0.c). `upto`: stop once that many bytes are out (the start of a file only). A group
    of eight literal bytes is copied at once, and a copy is a slice (one that overlaps what it writes, a repeat)"""
    src = bytes(data)
    if src[:4] != MAGIC:
        raise MakerError("not Yaz0 data")
    size = struct.unpack_from(">I", src, 4)[0]
    end = size if upto is None else max(0, min(size, upto))
    out = bytearray(end + 0x120)  # (room for the last token's overrun: a copy is at most 0x111 bytes)
    s, o, last = HEADER, 0, len(src)
    try:
        while o < end:
            code = src[s]
            s += 1
            if code == 0xFF and s + 8 <= last:
                out[o:o + 8] = src[s:s + 8]
                s += 8
                o += 8
                continue
            for _ in range(8):
                if code & 0x80:
                    out[o] = src[s]
                    s += 1
                    o += 1
                else:
                    b1 = src[s]
                    back = (((b1 & 0x0F) << 8) | src[s + 1]) + 1
                    n = b1 >> 4
                    if n:
                        n += 2
                        s += 2
                    else:
                        n = src[s + 2] + 0x12
                        s += 3
                    p = o - back
                    if p < 0:
                        raise MakerError("damaged Yaz0 data (a copy from before its start)")
                    if back >= n:
                        out[o:o + n] = out[p:p + n]
                    else:
                        out[o:o + n] = (out[p:o] * (n // back + 1))[:n]
                    o += n
                if o >= end:
                    break
                code <<= 1
    except IndexError:
        raise MakerError("damaged Yaz0 data (it ends before its size)") from None
    return bytes(out[:end])
