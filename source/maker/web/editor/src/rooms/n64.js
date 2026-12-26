// How the N64 draws a triangle, for the editor's 3D views and pictures: one material of three.js's for the rooms' faces
// (room3d.js) and the models (models/mesh.js), so that both look as they do in the game.
//   its light     a vertex's colour under the scene's ambient light and its two far lights, where the light falls on it
//                 (its "facing": x, y, z, then 1), worked out at the vertex as the RSP does
//   its colour    the RDP's combiner, a material's own (`material`: gfxread.Group's), of its one or two textures, its
//                 colours and its light; a room's face just its texture times its light
//   its texture   sampled from three texels, not four, a texel's middle at its whole number, as the RDP does
//   its gleam     a metal's texture laid by the way it faces the eye (`shine`: gfxread.Group's)
//   its limbs     each vertex moved with its limb, a frame of its animation at a time (`bones`: limbs() below)
//   its fog       the scene's, from where it begins to the far plane
// What a scene is lit by and the time its animations are at are the scene's own: scene.userData.light (lightOf(LIGHT), a
// preview's; none: STUDIO) and scene.userData.time (seconds; none: every model as it was read). A mesh's play is its
// userData.play: {speed, start, hold, once}.
import * as THREE from "../lib/three.js";

export const TICK = 1 / 20;  // s: the game draws 20 frames a second
const STEP = 1.5;  // frames of an animation each of them (SkelAnime's update rate at 20 a second)
const NEAR = 10;  // the game's near and far planes, for its fog
const FAR = 12800;

const unit = (v) => {
  const n = Math.hypot(...v) || 1;
  return v.map((x) => x / n);
};
// A preview's LIGHT as the material takes it; `fog` false where the eye's out of the scene (an overview)
export function lightOf(l, fog = false) {
  const c = (rgb) => new THREE.Vector3(...rgb.map((v) => v / 255));
  const d = (v) => new THREE.Vector3(...unit(v));
  return { ambient: c(l.ambient), dir1: d(l.dirs[0]), colour1: c(l.colours[0]), dir2: d(l.dirs[1]),
           colour2: c(l.colours[1]), fog: c(l.fog), near: l.near, foggy: fog };
}
// A picture's own light: from the front and above
export const STUDIO = lightOf({ ambient: [128, 128, 128], dirs: [[0.35, 0.72, 0.6], [0, 1, 0]],
                                colours: [[158, 158, 158], [0, 0, 0]], fog: [0, 0, 0], near: 1000 });

const VERTEX = `
attribute vec4 color;
#ifdef FACING
attribute vec4 facing;
#endif
#ifdef BONES
attribute float bone;
uniform highp sampler2D bones;
uniform int pose;
#endif
uniform vec4 base;
uniform vec3 ambient, dir1, colour1, dir2, colour2;
#ifdef MAP
varying vec2 vUv;
uniform mat3 uvTransform;
#endif
#ifdef SHINE
uniform vec4 shine;
#endif
varying vec4 vColor;
varying float vDepth;
void main() {
  vec4 p = vec4(position, 1.0);
  #ifdef FACING
  vec3 n = facing.xyz;
  #endif
  #ifdef BONES
  if (pose >= 0 && bone < 254.5) {
    int b = 3 * int(bone + 0.5);
    mat4 m = transpose(mat4(texelFetch(bones, ivec2(b, pose), 0), texelFetch(bones, ivec2(b + 1, pose), 0),
                            texelFetch(bones, ivec2(b + 2, pose), 0), vec4(0.0, 0.0, 0.0, 1.0)));
    p = m * p;
    #ifdef FACING
    n = mat3(m) * n;
    #endif
  }
  #endif
  vColor = color * base;
  #ifdef FACING
  if (facing.w > 0.25) {
    vec3 w = normalize(mat3(modelMatrix) * n + vec3(0.0, 1e-6, 0.0));
    vColor.rgb *= min(vec3(1.0), ambient + colour1 * max(0.0, dot(w, dir1)) + colour2 * max(0.0, dot(w, dir2)));
  }
  #endif
  #ifdef MAP
  vUv = (uvTransform * vec3(uv, 1.0)).xy;
  #ifdef SHINE
  vec3 e = normalize(mat3(modelViewMatrix) * n + vec3(0.0, 1e-6, 0.0));
  vUv = vec2(shine.x * e.x + shine.y, shine.z * e.y + shine.w);
  #endif
  #endif
  gl_Position = projectionMatrix * modelViewMatrix * p;
  vDepth = gl_Position.w;
}`;
const FRAGMENT = `
uniform vec4 tint;
uniform vec4 fog;
uniform float fogNear;
varying vec4 vColor;
varying float vDepth;
#ifdef MAP
varying vec2 vUv;
#ifdef COMBINE
uniform sampler2D map0, map1;
uniform vec4 prim, env;
uniform float lod;
uniform vec4 laid0, laid1, from0, from1;  // (each tile's scale and size; where it's from, and how far it's flowed)
uniform ivec4 kept0, kept1;  // (each tile's masks, and its modes)
int along(int s, int size, int mask, int mode, int most) {
  if ((mode & 2) != 0 || mask == 0) s = clamp(s, 0, size - 1);
  if (mask != 0) {
    if ((mode & 1) != 0 && (s & (1 << mask)) != 0) s = ~s;
    s &= (1 << mask) - 1;
  }
  return clamp(s, 0, most - 1);
}
vec4 texel(sampler2D map, ivec2 at, vec4 laid, ivec4 kept) {
  ivec2 size = textureSize(map, 0);
  return texelFetch(map, ivec2(along(at.x, int(laid.z), kept.x, kept.z, size.x),
                               along(at.y, int(laid.w), kept.y, kept.w, size.y)), 0);
}
// (what's cut out keeps its own colour to its edge: the console thins a clear texel's there, which a cut would show)
vec4 between(vec4 o, vec4 x, vec4 y, vec2 f) {
  vec4 c = o + f.x * (x - o) + f.y * (y - o);
  #ifdef CUT
  vec3 w = vec3(1.0 - f.x - f.y, f.x, f.y) * vec3(o.a, x.a, y.a);
  float all = w.x + w.y + w.z;
  if (all > 0.0) c.rgb = (w.x * o.rgb + w.y * x.rgb + w.z * y.rgb) / all;
  #endif
  return c;
}
// (the RDP's: the texel a half of the square is nearest, and the two beside it)
vec4 sampled(sampler2D map, vec4 laid, vec4 from, ivec4 kept) {
  vec2 at = vUv * laid.xy - from.xy + from.zw, f = fract(at);
  ivec2 i = ivec2(floor(at));
  if (f.x + f.y < 1.0) {
    return between(texel(map, i, laid, kept), texel(map, i + ivec2(1, 0), laid, kept),
                   texel(map, i + ivec2(0, 1), laid, kept), f);
  }
  return between(texel(map, i + 1, laid, kept), texel(map, i + ivec2(0, 1), laid, kept),
                 texel(map, i + ivec2(1, 0), laid, kept), 1.0 - f);
}
#else
uniform sampler2D map;
vec4 texel(vec2 at, vec2 size) { return texture2D(map, (at + 0.5) / size); }
// (the RDP's: the texel a half of the square is nearest, and the two beside it)
vec4 sampled() {
  vec2 size = vec2(textureSize(map, 0));
  vec2 at = vUv * size, i = floor(at), f = at - i;
  if (f.x + f.y < 1.0) {
    vec4 o = texel(i, size);
    return o + f.x * (texel(i + vec2(1.0, 0.0), size) - o) + f.y * (texel(i + vec2(0.0, 1.0), size) - o);
  }
  vec4 o = texel(i + 1.0, size);
  return o + (1.0 - f.x) * (texel(i + vec2(0.0, 1.0), size) - o) + (1.0 - f.y) * (texel(i + vec2(1.0, 0.0), size) - o);
}
#endif
#elif defined(COMBINE)
uniform vec4 prim, env;
uniform float lod;
#endif
void main() {
  #ifdef COMBINE
  vec4 shade = vColor, t0 = vec4(1.0), t1 = vec4(1.0), c = vec4(0.0);
  #ifdef MAP
  t0 = sampled(map0, laid0, from0, kept0);
  t1 = TWO ? sampled(map1, laid1, from1, kept1) : t0;
  #endif
  COMBINE
  c = clamp(c, 0.0, 1.0);
  #ifdef SOLID
  c.a = 1.0;
  #endif
  #else
  vec4 c = vColor;
  #ifdef MAP
  c *= sampled();
  #endif
  #endif
  #ifdef CUT
  if (c.a < 0.5) discard;
  #endif
  c.rgb = mix(c.rgb, tint.rgb, tint.a);
  if (fog.a > 0.0) {
    // (the depth the game's own near and far planes would give it, 0 to 1000 of it)
    float z = (${FAR + NEAR}.0 - ${2 * FAR * NEAR}.0 / max(vDepth, ${NEAR}.0)) / ${FAR - NEAR}.0;
    c.rgb = mix(c.rgb, fog.rgb, clamp((128000.0 * z + (500.0 - fogNear) * 256.0) / (1000.0 - fogNear) / 256.0, 0.0, 1.0));
  }
  gl_FragColor = c;
}`;

// The combiner's two words (gDPSetCombineLERP) as a line of the shader's for each of its cycles: (a - b) * c + d, the
// colour's and the alpha's. In the second the two textures' names change places
function combined([w0, w1], two) {
  const colour = (first, second) => ["c.rgb", first + ".rgb", second + ".rgb", "prim.rgb", "shade.rgb", "env.rgb"];
  const alpha = (first, second) => ["c.a", first + ".a", second + ".a", "prim.a", "shade.a", "env.a", "1.0", "0.0"];
  const line = (k) => {
    const [t, u] = k ? ["t1", "t0"] : ["t0", "t1"], c = colour(t, u), a = alpha(t, u);
    const [ca, cb, cc, cd, aa, ab, ac, ad] = k ?
      [(w0 >>> 5) & 15, (w1 >>> 24) & 15, w0 & 31, (w1 >>> 6) & 7, (w1 >>> 21) & 7, (w1 >>> 3) & 7, (w1 >>> 18) & 7, w1 & 7] :
      [(w0 >>> 20) & 15, (w1 >>> 28) & 15, (w0 >>> 15) & 31, (w1 >>> 15) & 7, (w0 >>> 12) & 7, (w1 >>> 12) & 7,
       (w0 >>> 9) & 7, (w1 >>> 9) & 7];
    const by = { 7: "vec3(c.a)", 8: `vec3(${t}.a)`, 9: `vec3(${u}.a)`, 10: "vec3(prim.a)", 11: "vec3(shade.a)",
                 12: "vec3(env.a)", 14: "vec3(lod)" };
    const none = "vec3(0.0)", one = "vec3(1.0)";
    return `c = vec4((${c[ca] || (ca === 6 ? one : ca === 7 ? "vec3(0.5)" : none)} - ${c[cb] || none}) * ` +
      `${c[cc] || by[cc] || none} + ${c[cd] || (cd === 6 ? one : none)}, ` +
      `(${a[aa]} - ${a[ab]}) * ${["0.0", t + ".a", u + ".a", "prim.a", "shade.a", "env.a", "lod", "0.0"][ac]} + ${a[ad]});`;
  };
  return two ? line(0) + " " + line(1) : line(0);
}

const GIVEN = ["ambient", "dir1", "colour1", "dir2", "colour2"];

// The frame of `moves` (limbs()) a mesh is at, `time` seconds into the view
export function poseAt(moves, play, time) {
  const p = play || {};
  if (p.hold || !(moves.frames > 1)) return moves.frame;
  const n = (Math.floor(time / TICK) + (p.start || 0)) * STEP * (p.speed ?? 1);
  if (p.once) return Math.max(0, Math.min(moves.frames - 1, Math.floor(moves.frame + n)));
  return ((Math.floor(moves.frame + n) % moves.frames) + moves.frames) % moves.frames;
}

function before(renderer, scene, camera, geometry, object) {
  const light = scene.userData.light || STUDIO, time = scene.userData.time, u = this.uniforms;
  for (const k of GIVEN) u[k].value.copy(light[k]);
  u.fog.value.set(light.fog.x, light.fog.y, light.fog.z, light.foggy ? 1 : 0);
  u.fogNear.value = light.near;
  if (this.moves) u.pose.value = time === undefined ? -1 : poseAt(this.moves, object.userData.play, time);
  if (this.flow && time !== undefined) {
    const n = Math.floor(time / TICK);
    this.flow.forEach((f, k) => {
      const from = u["from" + k].value, size = u["laid" + k].value;
      from.z = (f[0] * n / 4) % (4 * size.z);
      from.w = (f[1] * n / 4) % (4 * size.w);
    });
  }
  this.uniformsNeedUpdate = true;
}

// {material: a GROUP's of a model, `textures` what its tiles name, `flow` how far each of its tiles moves a frame, in quarter
// texels ([s, t] each)} or {map: a texture (its filter "nearest": the shader's own), facing: its geometry has it, shine: [a, b, c, d], moves:
// limbs()'s, sides, blend: "solid" | "cut" | "clear", decal, base: [r, g, b, a] of 0 to 1 all of it's times, tint: [r, g,
// b, how much] washed over it}
export function n64Material({ map = null, material: how = null, textures = [], flow = null, facing = false, shine = null, moves = null, sides = 1, blend = "solid",
                              decal = false, base = [1, 1, 1, 1], tint = [0, 0, 0, 0] } = {}) {
  const defines = {}, tiles = how ? how.tiles : [];
  if (how) {
    defines.COMBINE = combined(how.combine, how.two);
    defines.TWO = tiles.length > 1 ? "true" : "false";
    if (blend === "solid") defines.SOLID = 1;
    map = tiles.length ? textures[tiles[0].texture] : null;
  }
  if (facing) defines.FACING = 1;
  if (map) defines.MAP = 1;
  if (map && shine && facing) defines.SHINE = 1;
  if (moves) defines.BONES = 1;
  if (blend === "cut") defines.CUT = 1;
  const v3 = () => ({ value: new THREE.Vector3() }), clear = blend === "clear";
  const material = new THREE.ShaderMaterial({
    vertexShader: VERTEX, fragmentShader: FRAGMENT, defines,
    uniforms: { map: { value: map }, uvTransform: { value: map ? map.matrix : new THREE.Matrix3() },
                ambient: v3(), dir1: v3(), colour1: v3(), dir2: v3(), colour2: v3(),
                fog: { value: new THREE.Vector4() }, fogNear: { value: 1000 }, base: { value: new THREE.Vector4(...base) },
                tint: { value: new THREE.Vector4(...tint) }, shine: { value: new THREE.Vector4(...(shine || [])) },
                bones: { value: moves ? moves.texture : null }, pose: { value: -1 } },
    side: sides === 2 ? THREE.DoubleSide : THREE.FrontSide, transparent: clear, depthWrite: !clear,
    polygonOffset: decal, polygonOffsetFactor: -1, polygonOffsetUnits: -2,
  });
  if (how) {
    const u = material.uniforms, v4 = (l) => ({ value: new THREE.Vector4(...l) });
    Object.assign(u, { prim: v4(how.prim.map((v) => v / 255)), env: v4(how.env.map((v) => v / 255)), lod: { value: how.lod } });
    [0, 1].forEach((k) => {
      const t = tiles[k] || tiles[0];
      u["map" + k] = { value: t ? textures[t.texture] : null };
      u["laid" + k] = v4(t ? [...t.scale, ...t.size] : [1, 1, 1, 1]);
      u["from" + k] = v4(t ? [...t.from, 0, 0] : [0, 0, 0, 0]);
      u["kept" + k] = v4(t ? [...t.mask, ...t.mode] : [0, 0, 0, 0]);
    });
    material.flow = flow && tiles.length ? flow.slice(0, tiles.length) : null;
  }
  material.moves = moves;
  material.onBeforeRender = before;
  return material;
}

// A texture's texels as the material samples them
export function n64Texture(t, wraps) {
  const tex = new THREE.DataTexture(t.rgba, t.width, t.height, THREE.RGBAFormat, THREE.UnsignedByteType);
  tex.wrapS = (t.wrap && wraps[t.wrap[0]]) ?? THREE.RepeatWrapping;
  tex.wrapT = (t.wrap && wraps[t.wrap[1]]) ?? THREE.RepeatWrapping;
  tex.magFilter = tex.minFilter = THREE.NearestFilter;  // (the shader's own three)
  tex.generateMipmaps = false;  // (the game's have no levels)
  tex.needsUpdate = true;
  return tex;
}
export const WRAPS = { wrap: THREE.RepeatWrapping, mirror: THREE.MirroredRepeatWrapping,
                       clamp: THREE.ClampToEdgeWrapping };

// ---------------------------------------------------------------------------------------------------------------------
// Limbs: a model's animation (makerkit/models.py's "moves") as each limb's move from where it was read, every frame

const HALF = Math.PI / 32768;
// Matrix_TranslateRotateZYX, three rows of four
function placed(out, x, y, z, rx, ry, rz) {
  const sx = Math.sin(rx * HALF), cx = Math.cos(rx * HALF), sy = Math.sin(ry * HALF), cy = Math.cos(ry * HALF);
  const sz = Math.sin(rz * HALF), cz = Math.cos(rz * HALF);
  out[0] = cz * cy; out[1] = cz * sy * sx - sz * cx; out[2] = cz * sy * cx + sz * sx; out[3] = x;
  out[4] = sz * cy; out[5] = sz * sy * sx + cz * cx; out[6] = sz * sy * cx - cz * sx; out[7] = y;
  out[8] = -sy; out[9] = cy * sx; out[10] = cy * cx; out[11] = z;
  return out;
}
function times(m, n, out = new Float64Array(12)) {
  for (let r = 0; r < 12; r += 4) {
    for (let c = 0; c < 4; c++) {
      out[r + c] = m[r] * n[c] + m[r + 1] * n[4 + c] + m[r + 2] * n[8 + c] + (c === 3 ? m[r + 3] : 0);
    }
  }
  return out;
}
// (a limb's own matrix turns and moves: its way back is its turn the other way)
function back(m) {
  const out = new Float64Array(12);
  for (let r = 0; r < 3; r++) {
    for (let c = 0; c < 3; c++) out[4 * r + c] = m[4 * c + r];
    out[4 * r + 3] = -(m[r] * m[3] + m[4 + r] * m[7] + m[8 + r] * m[11]);
  }
  return out;
}

const shorts = (bytes) => new Int16Array(bytes.slice().buffer);

// {frames, frame, limbs, joints} -> {frames, frame, texture: each frame a row, each limb three texels of it}
export function limbs(moves) {
  const list = shorts(moves.limbs), joints = shorts(moves.joints), n = list.length / 5, wide = 3 * (n + 1);
  const all = new Float32Array(12 * n * moves.frames);
  const at = Array.from({ length: n }, () => new Float64Array(12)), own = new Float64Array(12);
  const pose = (f) => {
    const seen = new Uint8Array(n);
    const go = (i, parent) => {
      while (i < n && !seen[i]) {
        seen[i] = 1;
        const o = 5 * i, j = f * wide + 3 * (i + 1), root = i === 0 ? f * wide : -1;
        placed(own, root < 0 ? list[o] : joints[root], root < 0 ? list[o + 1] : joints[root + 1],
               root < 0 ? list[o + 2] : joints[root + 2], joints[j], joints[j + 1], joints[j + 2]);
        if (parent) times(parent, own, at[i]);
        else at[i].set(own);
        if (list[o + 3] !== 255) go(list[o + 3], at[i]);
        i = list[o + 4];
      }
    };
    go(0, null);
  };
  pose(moves.frame);
  const home = at.map(back), out = new Float64Array(12);
  for (let f = 0; f < moves.frames; f++) {
    pose(f);
    for (let i = 0; i < n; i++) all.set(times(at[i], home[i], out), 12 * (f * n + i));
  }
  const texture = new THREE.DataTexture(all, 3 * n, moves.frames, THREE.RGBAFormat, THREE.FloatType);
  texture.magFilter = texture.minFilter = THREE.NearestFilter;
  texture.needsUpdate = true;
  return { frames: moves.frames, frame: moves.frame, texture };
}
