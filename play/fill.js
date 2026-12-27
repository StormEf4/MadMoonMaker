// What's the games' own in a dungeon, put in from the player's own copies (maker/README.md, "Ocarina of Time's models";
// "The games' floors and walls"): Majora's Mask's floors and walls from the copy they give anyway, and Ocarina of Time's
// models, floors and walls from theirs of it. The dungeon's game has a hole of zeros for each
// and the kit's fill table, which says which bytes of which game go where and what must come out: this reads the table
// (tools/fillkit.py's, format 2, whose notes describe it) and does what it says, in JavaScript, so the page needs no
// Python. One that doesn't come out as the table says is never put in. Without any of it the game plays all the same, a
// crystal in each model's place and the maker's own stone on the walls.
import { RomError, crc32, sha1, toZ64 } from "./rom.js";

export const OOT_SHA1 = "ad69c91157f6705e8ab06c79fe08aad47bb57ba7";  // Ocarina of Time, US 1.0, as dumped (.z64 order)
const FILES = { mm: [0x1A500, 1552], oot: [0x7430, 1510] };  // Each game's file table (US 1.0's), and its rows
const MAGIC = [0x57, 0x54, 0x46, 0x2D, 0x46, 0x49, 0x4C, 0x4C];  // "WTF-FILL"
const FORMAT = 2;
const HEADER = 0x40, SOURCE = 0x30, PIECE = 0x30;
const GAMES = { 1: "mm", 2: "oot" }, FILE_TABLE = 1;  // (tools/fillkit.py's GAMES, LOCATORS)
const MARK = 0x57544600;           // A filled piece's mark: this and its id, which the game reads as it starts
const OP = { copy: 1, reloc: 2, put32: 3, zero: 4, xform: 5 };
const EDIT = { low: 0, jump: 1, high: 2, skip: 3 };  // (the kit's edit_words: what an edit's top two bits say)
const DAMAGED = "the dungeon's file is damaged (what it says of the games' own things doesn't add up)";

const view = (b) => new DataView(b.buffer, b.byteOffset, b.byteLength);
const hexOf = (b) => Array.from(b, (x) => x.toString(16).padStart(2, "0")).join("");
const check = (ok, why = DAMAGED) => {
  if (!ok) throw new RomError(why);
};

// Whether a file is a copy of Ocarina of Time, some version of it, by its header
export function looksOot(data) {
  const rom = toZ64(data);
  return !!rom && rom.length >= 0x1000 && String.fromCharCode(...rom.subarray(0x20, 0x33)) === "THE LEGEND OF ZELDA";
}

// The player's Ocarina of Time: its bytes in .z64 order, or a RomError saying what it is instead
export async function plainOot(data) {
  const rom = toZ64(data);
  check(rom && rom.length >= 0x1000, "this isn't an N64 game (a .z64, .v64 or .n64 file)");
  if (await sha1(rom) === OOT_SHA1) return rom;
  const title = String.fromCharCode(...rom.subarray(0x20, 0x34)).replace(/[^\x20-\x7e]/g, "?");
  check(!title.startsWith("THE LEGEND OF ZELDA"), "this is Ocarina of Time, but not the US 1.0 dump the dungeon needs " +
                                                  "(another version, a hack or a bad dump?)");
  check(!title.startsWith("ZELDA MAJORA'S MASK"), "this is Majora's Mask: it goes in the first step, and Ocarina of " +
                                                  "Time goes here");
  throw new RomError(`this isn't Ocarina of Time US 1.0 (its header says "${title.trim()}")`);
}

// Nintendo's Yaz0, decompressed
export function yaz0(b) {
  check(b[0] === 0x59 && b[1] === 0x61 && b[2] === 0x7A && b[3] === 0x30);
  const out = new Uint8Array(view(b).getUint32(4));
  let at = 16, o = 0, bits = 0, left = 0;
  while (o < out.length) {
    if (!left) {
      bits = b[at++];
      left = 8;
    }
    if (bits & 0x80) {
      out[o++] = b[at++];
    } else {
      const from = o - (((b[at] & 0xF) << 8 | b[at + 1]) + 1);
      let n = b[at] >> 4;
      at += 2;
      n = n ? n + 2 : b[at++] + 0x12;
      check(from >= 0 && o + n <= out.length);
      for (let i = 0; i < n; i++, o++) out[o] = out[from + i];
    }
    bits <<= 1;
    left--;
  }
  return out;
}

// {a file's VROM start: [its VROM end, its ROM start, its ROM end (0: it's as it is, not compressed)]}
function fileTable(rom, at, rows) {
  const v = view(rom);
  const out = new Map();
  for (let i = 0; i < rows; i++) {
    const [vs, ve, rs, re] = [0, 4, 8, 12].map((k) => v.getUint32(at + 16 * i + k));
    if (ve > vs && rs !== 0xFFFFFFFF) out.set(vs, [ve, rs, re]);
  }
  return out;
}

// A dungeon's game's own file table: its first row is the ROM's own start, its third the table itself
function gameFiles(rom) {
  const v = view(rom);
  for (let at = 0x1060; at < 0x100000; at += 16) {
    if (v.getUint32(at) === 0 && v.getUint32(at + 4) === 0x1060 && v.getUint32(at + 32) === at) {
      return fileTable(rom, at, (v.getUint32(at + 36) - at) >>> 4);
    }
  }
  throw new RomError(DAMAGED);
}

// The dungeon's fill table: {pieces: [{id, size, sha1, ops, hole (its place in the ROM), mark (its mark's), games: the
// ones it's from}], sources: [{game, vrom, codec, size, sha1}], name (the text at an offset, a transform's name)}, or
// null where the dungeon has nothing of the games'
export function fillTable(rom) {
  let at = -1;
  for (let i = rom.indexOf(MAGIC[0]); i >= 0; i = rom.indexOf(MAGIC[0], i + 1)) {
    if (i % 4 === 0 && MAGIC.every((c, k) => rom[i + k] === c)) {
      check(at < 0);
      at = i;
    }
  }
  if (at < 0) return null;
  const v = view(rom);
  const word = (o) => v.getUint32(at + o);
  check(at + HEADER <= rom.length);
  check(v.getUint16(at + 8) === FORMAT, "this dungeon was made with another version of the maker: play it on that one's " +
                                        "page, or ask for its file again");
  const total = word(0x0C);
  const [sourceCount, pieceCount] = [v.getUint16(at + 0x14), v.getUint16(at + 0x16)];
  if (!pieceCount) return null;  // (the kit's own, empty)
  const [oSources, , , oPieces, oOps, opsSize] = [0x18, 0x1C, 0x20, 0x24, 0x28, 0x2C].map(word);
  const [oStrings, stringsSize, oMarks] = [0x30, 0x34, 0x38].map(word);
  check(at + total <= rom.length && oMarks + 4 * pieceCount === total && oSources + SOURCE * sourceCount <= oMarks &&
        oPieces + PIECE * pieceCount <= oMarks && oOps + opsSize <= oMarks &&
        oStrings + stringsSize <= oMarks);
  const body = rom.slice(at, at + oMarks);
  body.fill(0, 0x10, 0x14);
  check(crc32(body) === word(0x10));
  const sources = [];
  for (let i = 0; i < sourceCount; i++) {
    const r = at + oSources + SOURCE * i;
    check(GAMES[rom[r]] && rom[r + 2] === FILE_TABLE);
    sources.push({ game: GAMES[rom[r]], vrom: v.getUint32(r + 8), codec: rom[r + 1], size: v.getUint32(r + 0x10),
                   sha1: hexOf(rom.subarray(r + 0x14, r + 0x28)) });
  }
  const strings = rom.subarray(at + oStrings, at + oStrings + stringsSize);
  const name = (o) => {
    const end = strings.indexOf(0, o);
    check(end >= o);
    return String.fromCharCode(...strings.subarray(o, end));
  };
  const files = gameFiles(rom);
  const pieces = [];
  for (let i = 0; i < pieceCount; i++) {
    const r = at + oPieces + PIECE * i;
    const [size, holeVrom, holeAt, opsAt, opsLength] = [8, 12, 16, 20, 24].map((k) => v.getUint32(r + k));
    const file = files.get(holeVrom);
    check(file && file[2] === 0 && holeVrom + holeAt + size <= file[0] && file[1] + holeAt + size <= rom.length &&
          opsAt + opsLength <= opsSize);
    const ops = [];
    for (let o = at + oOps + opsAt; o < at + oOps + opsAt + opsLength;) {
      const n = rom[o + 1];
      check(o + 4 + 4 * n <= at + oOps + opsSize);
      ops.push([rom[o], ...Array.from({ length: n }, (_, k) => v.getUint32(o + 4 + 4 * k))]);
      o += 4 + 4 * n;
    }
    const from = read(ops).map((n) => sources[n]);
    check(from.every(Boolean));
    pieces.push({ games: [...new Set(from.map((s) => s.game))], id: v.getUint16(r), size,
                  sha1: hexOf(rom.subarray(r + 0x1C, r + 0x30)), ops, hole: file[1] + holeAt,
                  mark: at + oMarks + 4 * i });
  }
  return { sources, pieces, name };
}

// The sources a program reads, by number
const read = (ops) => ops.filter((op) => op[0] === OP.copy || op[0] === OP.xform)
  .map((op) => op[op[0] === OP.copy ? 1 : 2]);

// A run of a game's own code with some of the numbers in it made others, as the kit's edit_words says (each edit is of
// the word so many on from the last one's)
function editWords(data, edits) {
  check(data.length % 4 === 0);
  const out = data.slice();
  const v = view(out);
  let at = 0;
  for (const edit of edits) {
    const kind = edit >>> 30;
    at += kind === EDIT.skip ? edit & 0x3FFFFFFF : kind === EDIT.jump ? edit >>> 26 & 0xF : edit >>> 16 & 0x3FFF;
    if (kind === EDIT.skip) continue;
    check(4 * at + 4 <= out.length);
    if (kind === EDIT.low) v.setUint16(4 * at + 2, edit & 0xFFFF);
    else if (kind === EDIT.high) v.setUint16(4 * at, edit & 0xFFFF);
    else v.setUint32(4 * at, (v.getUint32(4 * at) & 0xFC000000 | edit & 0x3FFFFFF) >>> 0);
  }
  return out;
}

// One piece made by its program: the bytes it copies (as they are, or a transform's), then the addresses in them, then
// the words that are its own
function made(piece, sources, name) {
  const out = new Uint8Array(piece.size);
  const v = view(out);
  const of = (code) => piece.ops.filter((op) => op[0] === code);
  check(piece.ops.every((op) => Object.values(OP).includes(op[0])));
  for (const [, source, from, to, length] of of(OP.copy)) {
    const data = sources[source];
    check(data && from + length <= data.length && to + length <= out.length);
    out.set(data.subarray(from, from + length), to);
  }
  for (const [, how, source, from, length, to, outLength, ...edits] of of(OP.xform)) {
    const data = sources[source];
    check(name(how) === "edit_words" && outLength === length && data && from + length <= data.length &&
          to + length <= out.length);
    out.set(editWords(data.subarray(from, from + length), edits), to);
  }
  for (const [, to, segment, add] of of(OP.reloc)) {
    check(to + 4 <= out.length);
    v.setUint32(to, (((v.getUint32(to) & 0xFFFFFF) + add) & 0xFFFFFF | segment << 24) >>> 0);
  }
  for (const [, to, ...words] of of(OP.put32)) {
    check(to + 4 * words.length <= out.length);
    words.forEach((w, i) => v.setUint32(to + 4 * i, w));
  }
  return out;
}

// How many of a dungeon's holes are filled from a game ("oot")
export const countOf = (table, game) => (table ? table.pieces.filter((p) => p.games.includes(game)).length : 0);

// The dungeon's game with its holes filled from the player's own games ({mm, oot}: plainRom's and plainOot's bytes, or
// null for one that isn't here, whose holes stay as they are): a new game, or a RomError and nothing changed
export async function filled(rom, table, games) {
  const pieces = table.pieces.filter((p) => p.games.every((g) => games[g]));
  const used = new Set(pieces.flatMap((p) => read(p.ops)));
  const tables = {};
  const sources = [];
  for (const [i, s] of table.sources.entries()) {
    if (!used.has(i)) continue;
    const own = games[s.game];
    const files = tables[s.game] = tables[s.game] || fileTable(own, ...FILES[s.game]);
    const file = files.get(s.vrom);
    check(file);
    const [end, start, romEnd] = file;
    const data = romEnd ? yaz0(own.subarray(start, romEnd)) : own.subarray(start, start + end - s.vrom);
    check(data.length === s.size && await sha1(data) === s.sha1);
    sources[i] = data;
  }
  const out = rom.slice();
  const o = view(out);
  for (const piece of pieces) {
    const data = made(piece, sources, table.name);
    check(await sha1(data) === piece.sha1);
    check(piece.hole > 0x101000 && piece.mark > 0x101000);  // (past what the game's own checksum covers)
    out.set(data, piece.hole);
    o.setUint32(piece.mark, MARK + piece.id);
  }
  return out;
}
