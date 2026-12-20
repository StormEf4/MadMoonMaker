// The player's own copy of the game, checked as the editor checks it (makerkit/rom.py's plain_rom, in JavaScript, so
// the page needs no Python): an N64 ROM in any byte order (.z64, .v64, .n64) put in .z64 order, then Majora's Mask US
// 1.0 as dumped, by its SHA-1; else what it is instead, in words. And the BPS patch a maker shares, applied to it
// (makerkit/rom.py's bps_apply), its three checksums checked: the source's, the target's and the patch's own.
export const PLAIN_SHA1 = "d6133ace5afaa0882cf214cf88daba39e266c078";  // Majora's Mask, US 1.0, as dumped (.z64 order)
export const PLAIN_DECOMPRESSED_MD5 = "f46493eaa0628827dbd6ad3ecd8d65d6";  // the same with its files decompressed
const TABLE_MAGIC = [0x4D, 0x4B, 0x52, 0x55, 0x4E, 0x54, 0x49, 0x4D];  // "MKRUNTIM": a maker runtime's table

export class RomError extends Error {}

// A ROM in .z64 (big-endian) order, from .z64, .v64 (byte-swapped) or .n64 (word-swapped); null if it isn't an N64 ROM
export function toZ64(data) {
  const b = data instanceof Uint8Array ? data : new Uint8Array(data);
  if (b.length < 4 || b.length % 4) return null;
  const head = (b[0] << 24 | b[1] << 16 | b[2] << 8 | b[3]) >>> 0;
  if (head === 0x80371240) return b;
  const out = new Uint8Array(b.length);
  if (head === 0x37804012) {
    for (let i = 0; i < b.length; i += 2) {
      out[i] = b[i + 1];
      out[i + 1] = b[i];
    }
  } else if (head === 0x40123780) {
    for (let i = 0; i < b.length; i += 4) {
      out[i] = b[i + 3];
      out[i + 1] = b[i + 2];
      out[i + 2] = b[i + 1];
      out[i + 3] = b[i];
    }
  } else {
    return null;
  }
  return out;
}

const hex = (buf) => Array.from(new Uint8Array(buf), (x) => x.toString(16).padStart(2, "0")).join("");

export async function sha1(bytes) {
  if (!globalThis.crypto || !crypto.subtle) {
    throw new RomError("this page needs a secure address to check the game (https://, or localhost)");
  }
  return hex(await crypto.subtle.digest("SHA-1", bytes));
}

// MD5 (RFC 1321), only for the one check the browser's crypto can't make: the game with its files decompressed
export function md5(bytes) {
  const K = new Uint32Array(64);
  for (let i = 0; i < 64; i++) K[i] = Math.floor(Math.abs(Math.sin(i + 1)) * 2 ** 32) >>> 0;
  const S = [7, 12, 17, 22, 5, 9, 14, 20, 4, 11, 16, 23, 6, 10, 15, 21];
  const n = bytes.length;
  const total = ((n + 8) >>> 6) + 1 << 6;
  const tail = new Uint8Array(total - (n & ~63));
  tail.set(bytes.subarray(n & ~63));
  tail[n & 63] = 0x80;
  const bits = n * 8;
  const dv = new DataView(tail.buffer);
  dv.setUint32(tail.length - 8, bits >>> 0, true);
  dv.setUint32(tail.length - 4, Math.floor(bits / 2 ** 32), true);
  let a0 = 0x67452301, b0 = 0xefcdab89, c0 = 0x98badcfe, d0 = 0x10325476;
  const M = new Uint32Array(16);
  const block = (src, at) => {
    for (let j = 0; j < 16; j++) {
      const o = at + 4 * j;
      M[j] = (src[o] | src[o + 1] << 8 | src[o + 2] << 16 | src[o + 3] << 24) >>> 0;
    }
    let A = a0, B = b0, C = c0, D = d0;
    for (let i = 0; i < 64; i++) {
      let F, g;
      if (i < 16) {
        F = (B & C) | (~B & D);
        g = i;
      } else if (i < 32) {
        F = (D & B) | (~D & C);
        g = (5 * i + 1) & 15;
      } else if (i < 48) {
        F = B ^ C ^ D;
        g = (3 * i + 5) & 15;
      } else {
        F = C ^ (B | ~D);
        g = (7 * i) & 15;
      }
      F = (F + A + K[i] + M[g]) >>> 0;
      A = D;
      D = C;
      C = B;
      const s = S[(i >>> 4) * 4 + (i & 3)];
      B = (B + ((F << s) | (F >>> (32 - s)))) >>> 0;
    }
    a0 = (a0 + A) >>> 0;
    b0 = (b0 + B) >>> 0;
    c0 = (c0 + C) >>> 0;
    d0 = (d0 + D) >>> 0;
  };
  for (let at = 0; at + 64 <= (n & ~63); at += 64) block(bytes, at);
  for (let at = 0; at < tail.length; at += 64) block(tail, at);
  const out = new Uint8Array(16);
  const ov = new DataView(out.buffer);
  [a0, b0, c0, d0].forEach((v, i) => ov.setUint32(4 * i, v, true));
  return hex(out);
}

function hasTable(rom) {
  let count = 0;
  for (let i = rom.indexOf(TABLE_MAGIC[0]); i >= 0 && count < 2; i = rom.indexOf(TABLE_MAGIC[0], i + 1)) {
    let k = 1;
    while (k < 8 && rom[i + k] === TABLE_MAGIC[k]) k++;
    if (k === 8) count++;
  }
  return count === 1;
}

// The player's copy of the game: its bytes in .z64 order, or a RomError saying what it is instead
export async function plainRom(data) {
  const rom = toZ64(data);
  if (!rom || rom.length < 0x1000) throw new RomError("this isn't an N64 game (a .z64, .v64 or .n64 file)");
  if (await sha1(rom) === PLAIN_SHA1) return rom;
  if (md5(rom) === PLAIN_DECOMPRESSED_MD5) {
    throw new RomError("this is Majora's Mask US 1.0 with its files decompressed: the dungeon needs the original " +
                       "(compressed) dump");
  }
  if (hasTable(rom)) {
    throw new RomError("this game already has a dungeon in it: choose your plain copy of Majora's Mask (US 1.0)");
  }
  const title = String.fromCharCode(...rom.subarray(0x20, 0x34)).replace(/[^\x20-\x7e]/g, "?").trim();
  if (rom[0x3C] === 0x5A && rom[0x3D] === 0x53) {  // ("ZS": the game's code)
    throw new RomError(`this is Majora's Mask (${title}), but not the US 1.0 dump the dungeon needs (another ` +
                       "version, a hack or a bad dump?)");
  }
  throw new RomError(`this isn't Majora's Mask US 1.0 (its header says "${title}")`);
}

let TABLE = null;
export function crc32(bytes) {
  if (!TABLE) {
    TABLE = new Uint32Array(256);
    for (let i = 0; i < 256; i++) {
      let c = i;
      for (let k = 0; k < 8; k++) c = c & 1 ? 0xEDB88320 ^ (c >>> 1) : c >>> 1;
      TABLE[i] = c >>> 0;
    }
  }
  let c = 0xFFFFFFFF;
  for (let i = 0; i < bytes.length; i++) c = TABLE[(c ^ bytes[i]) & 0xFF] ^ (c >>> 8);
  return (c ^ 0xFFFFFFFF) >>> 0;
}

const u32 = (b, at) => (b[at] | b[at + 1] << 8 | b[at + 2] << 16 | b[at + 3] << 24) >>> 0;

function number(p, at, end) {
  let data = 0;
  let shift = 1;
  for (;;) {
    if (at >= end) throw new RomError("the dungeon's file is damaged (it ends early)");
    const x = p[at++];
    data += (x & 0x7F) * shift;
    if (x & 0x80) return [data, at];
    shift *= 128;
    data += shift;
  }
}

// A BPS patch's header: {source, target} sizes and its three CRCs; it must be one
export function bpsHead(patch) {
  const p = patch instanceof Uint8Array ? patch : new Uint8Array(patch);
  if (p.length < 19 || p[0] !== 0x42 || p[1] !== 0x50 || p[2] !== 0x53 || p[3] !== 0x31) {
    throw new RomError("this isn't a dungeon's file (a .bps patch)");
  }
  const end = p.length - 12;
  let at = 4;
  let source;
  let target;
  let meta;
  [source, at] = number(p, at, end);
  [target, at] = number(p, at, end);
  [meta, at] = number(p, at, end);
  return { source, target, actions: at + meta, end, sourceCrc: u32(p, end), targetCrc: u32(p, end + 4),
           patchCrc: u32(p, end + 8) };
}

// The patch applied to the plain game: the dungeon's game, every checksum checked
export function applyBps(source, patch) {
  const p = patch instanceof Uint8Array ? patch : new Uint8Array(patch);
  const h = bpsHead(p);
  if (crc32(p.subarray(0, p.length - 4)) !== h.patchCrc) {
    throw new RomError("the dungeon's file is damaged (its own checksum doesn't match): get it again");
  }
  if (h.source !== source.length || crc32(source) !== h.sourceCrc) {
    throw new RomError("this dungeon's file isn't for Majora's Mask US 1.0 (it was made for another game)");
  }
  const out = new Uint8Array(h.target);
  let at = h.actions;
  let o = 0;
  let srcRel = 0;
  let dstRel = 0;
  const room = (n) => {
    if (o + n > out.length) throw new RomError("the dungeon's file is damaged (it writes past its game's end)");
  };
  while (at < h.end) {
    let data;
    [data, at] = number(p, at, h.end);
    const kind = data % 4;
    const len = Math.floor(data / 4) + 1;
    room(len);
    if (kind === 0) {
      out.set(source.subarray(o, o + len), o);
      o += len;
    } else if (kind === 1) {
      if (at + len > h.end) throw new RomError("the dungeon's file is damaged (it ends early)");
      out.set(p.subarray(at, at + len), o);
      at += len;
      o += len;
    } else {
      let d;
      [d, at] = number(p, at, h.end);
      const rel = (d % 2 ? -1 : 1) * Math.floor(d / 2);
      if (kind === 2) {
        srcRel += rel;
        if (srcRel < 0 || srcRel + len > source.length) throw new RomError("the dungeon's file is damaged");
        out.set(source.subarray(srcRel, srcRel + len), o);
        srcRel += len;
        o += len;
      } else {
        dstRel += rel;
        if (dstRel < 0 || dstRel >= o) throw new RomError("the dungeon's file is damaged");
        for (let i = 0; i < len; i++) out[o++] = out[dstRel++];  // (a copy of what it's writing: byte by byte)
      }
    }
  }
  if (o !== out.length || crc32(out) !== h.targetCrc) {
    throw new RomError("the dungeon's file doesn't make the game it was made for (its checksum doesn't match)");
  }
  return out;
}
