// The menus' sounds of a game, out of the maker's own ROM: the sound program's own lines for each (which instrument, its
// notes, how loud, how it dies away) read as the console reads them, and the few samples they play unpacked. ui/sfx.js
// plays them. Numbers.js has only where the program and its tables are.
//
//   soundsOf(bytes, game)  ->  {sounds: {name: [note]}, samples: {key: {loop: [from, to]|null, pcm: Int16Array}}}
//   a note: {at, len, wave | sample, hz | rate, from (what it slides from), slide (s), vol, pan (-1..1), env: [[s, level]], fade}
import { fileOf, stretch } from "./rom.js";

const TICK = 60 / (120 * 48);  // s: the sounds' tempo, 120, at 48 ticks a beat
const STEP = 1 / 240;  // s: a step of an envelope
const WAVES = ["sawtooth", "triangle", "sine", "square"];
const C4 = 39, WAVE_C4 = 523.25, RATE = 32000;

const u8 = (b, at) => b[at], s8 = (b, at) => (b[at] << 24) >> 24;
const u16 = (b, at) => (b[at] << 8) | b[at + 1], s16 = (b, at) => (u16(b, at) << 16) >> 16;
const u32 = (b, at) => ((u16(b, at) << 16) | u16(b, at + 2)) >>> 0;
const f32 = (b, at) => new DataView(b.buffer, b.byteOffset + at, 4).getFloat32(0);

// How fast a note dies away once it's let go: levels a second
const fading = (n) => (n >= 251 ? 48 : n >= 128 ? 36 / (251 - n) : n >= 16 ? 9 / (143 - n) : n ? 0.6 / (23 - n) : 0);

export function soundsOf(bytes, game) {
  const S = game.sounds;
  const code = fileOf(bytes, game.table, S.code);
  const row = (n) => stretch(bytes, game.table + n * 16, game.table + n * 16 + 16);
  const part = (table, n, file) => {  // (entry n of one of the program's tables, in its file)
    const at = table + 16 + 16 * n, from = u32(row(file), 8) + u32(code, at);
    return { at, from, bytes: () => stretch(bytes, from, from + u32(code, at + 4)) };
  };
  const seq = part(S.sequences, 0, S.rows[1]).bytes();
  const fontAt = part(S.fonts, 0, S.rows[0]), font = fontAt.bytes();
  const bank = part(S.banks, u8(code, fontAt.at + 10), S.rows[2]).from;
  const samples = {};

  const envelope = (b, at) => {
    const out = [];
    let t = 0;
    for (let i = at, n = 0; n < 32; i += 4, n++) {
      const steps = s16(b, i);
      if (steps <= 0) break;
      t += steps * STEP;
      out.push([t, (s16(b, i + 2) / 32767) ** 2]);
    }
    return out;
  };

  function instrument(n) {
    const at = u32(font, 8 + 4 * n);
    if (!at) return null;
    const tuned = (k) => ({ sample: u32(font, at + 8 + 8 * k), tuning: f32(font, at + 12 + 8 * k) });
    return { env: envelope(font, u32(font, at + 4)), fade: fading(u8(font, at + 3)),
             of: (note) => tuned(note < u8(font, at + 1) ? 0 : note <= u8(font, at + 2) ? 1 : 2) };
  }

  function sample(at) {
    if (samples[at]) return true;
    const small = (u8(font, at) >> 4 & 7) === 3, size = u32(font, at) & 0xFFFFFF;
    if (!small && (u8(font, at) >> 4 & 7) !== 0) return false;
    const from = bank + u32(font, at + 4), loop = u32(font, at + 8), book = u32(font, at + 12);
    samples[at] = { pcm: unpacked(stretch(bytes, from, from + size), font, book, small),
                    loop: u32(font, loop + 8) ? [u32(font, loop), u32(font, loop + 4)] : null };
    return true;
  }

  // One voice of a sound: its line of the program, followed to its end
  function follow(start, voice, notes) {
    const v = { ...voice }, back = [];
    let at = start, t = 0, slide = null, last = 0;
    const long = () => {
      let n = u8(seq, at++);
      if (n & 0x80) n = ((n & 0x7F) << 8) | u8(seq, at++);
      return n;
    };
    for (let guard = 0; guard < 500; guard++) {
      const op = u8(seq, at++);
      if (op < 0xC0) {
        const kind = op >> 6;
        const len = kind === 2 ? last : (last = long());
        const loud = u8(seq, at++), gate = kind === 1 ? 0 : u8(seq, at++);
        const pitch = (op & 63) + v.up;
        const note = { at: t * TICK, len: len * TICK * (1 - gate / 256), vol: (loud / 127) ** 2, pan: (v.pan - 64) / 64,
                       env: v.env, fade: v.fade };
        const scale = (n) => 2 ** ((n - C4) / 12);
        if (v.wave) Object.assign(note, { wave: v.wave, hz: WAVE_C4 * scale(pitch) });
        else if (v.inst) {
          const { sample: key, tuning } = v.inst.of(Math.max(pitch, slide ? slide.from + v.up : 0));
          if (key && sample(key)) Object.assign(note, { sample: key, rate: tuning * scale(pitch) });
        }
        if (slide) Object.assign(note, { from: scale(slide.from - (op & 63) + C4), slide: note.len * slide.part });
        if (note.wave || note.sample) notes.push(note);
        t += len;
      } else if (op === 0xC0) t += long();
      else if (op === 0xC2) v.up = s8(seq, at++);
      else if (op === 0xC6) Object.assign(v, playing(u8(seq, at++), v));
      else if (op === 0xC7) {
        const mode = u8(seq, at++), from = u8(seq, at++), time = mode & 0x80 ? u8(seq, at++) : long();
        slide = { from, part: Math.min(1, mode & 0x80 ? time / 256 : 1) };
      } else if (op === 0xC8) slide = null;
      else if (op === 0xCA) v.pan = u8(seq, at++);
      else if (op === 0xCB) {
        v.env = envelope(seq, u16(seq, at));
        v.fade = fading(u8(seq, at + 2));
        at += 3;
      } else if (op === 0xCF) v.fade = fading(u8(seq, at++));
      else if (op === 0xC1 || op === 0xC9 || op === 0xCD || op === 0xCE) at++;
      else if (op === 0xC3) long();
      else if (op === 0xFC) {
        back.push(at + 2);
        at = u16(seq, at);
      } else if (op === 0xFB) at = u16(seq, at);
      else if (op === 0xF4) at += 1 + s8(seq, at);
      else if (op === 0xFF && back.length) at = back.pop();
      else if (op === 0xFF || (op !== 0xC4 && op !== 0xC5 && op !== 0xCC)) return;
    }
  }

  const playing = (n, v) => {
    if (n >= 0x80) return { wave: WAVES[n - 0x80] || null, inst: null, env: v.env, fade: v.fade };
    const inst = instrument(n);
    return { wave: null, inst, env: inst ? inst.env : v.env, fade: inst ? inst.fade : v.fade };
  };

  const sounds = {};
  for (const [name, start] of Object.entries(S.at)) {
    const notes = [];
    let v = { wave: null, inst: null, env: [[STEP, 1]], fade: fading(240), up: 0, pan: 64 };
    for (let at = start, guard = 0; guard < 40; guard++) {
      const op = u8(seq, at++);
      if (op === 0xC1) v = { ...v, ...playing(u8(seq, at++), v) };
      else if (op === 0xD9) v = { ...v, fade: fading(u8(seq, at++)) };
      else if (op === 0xDA) {
        v = { ...v, env: envelope(seq, u16(seq, at)) };
        at += 2;
      } else if (op >= 0x88 && op < 0x90) {
        follow(u16(seq, at), v, notes);
        at += 2;
      } else break;
    }
    if (notes.length) sounds[name] = notes;
  }
  return { sounds, samples };
}

// A sample as the console's sound chip unpacks it: sixteen at a time, each guessed from the two before it
function unpacked(b, font, book, small) {
  const order = u32(font, book), group = small ? 5 : 9, groups = Math.floor(b.length / group);
  const c = (set, k, i) => s16(font, book + 8 + 2 * (set * order * 8 + k * 8 + i));
  const out = new Int16Array(groups * 16);
  let a = 0, z = 0;  // (the one before the last, the last)
  for (let g = 0; g < groups; g++) {
    const head = b[g * group], shift = head >> 4, set = head & 15;
    for (let half = 0; half < 2; half++) {
      const e = [];
      for (let i = 0; i < 8; i++) {
        const n = half * 8 + i;
        const bits = small ? (b[g * group + 1 + (n >> 2)] >> (6 - 2 * (n & 3))) & 3 : (b[g * group + 1 + (n >> 1)] >> (n & 1 ? 0 : 4)) & 15;
        e.push((small ? (bits << 30) >> 30 : (bits << 28) >> 28) << shift);
      }
      const [p, q] = [a, z];
      for (let i = 0; i < 8; i++) {
        let sum = c(set, 0, i) * p + c(set, 1, i) * q + e[i] * 2048;
        for (let k = 0; k < i; k++) sum += c(set, 1, i - 1 - k) * e[k];
        const s = Math.max(-32768, Math.min(32767, Math.floor(sum / 2048)));
        out[g * 16 + half * 8 + i] = s;
      }
      a = out[g * 16 + half * 8 + 6];
      z = out[g * 16 + half * 8 + 7];
    }
  }
  return out;
}
