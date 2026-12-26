// The few files of a game's ROM that its menus are in, read in the page: only those are unpacked, so the editor can be
// dressed before makerkit is even loaded. `bytes` is the ROM as the maker's file has it, in any of the three orders.

const u32 = (b, at) => ((b[at] << 24) | (b[at + 1] << 16) | (b[at + 2] << 8) | b[at + 3]) >>> 0;

// A stretch of the ROM, in the console's own order
export function stretch(bytes, from, to) {
  const order = { 0x37: 1, 0x40: 3 }[bytes[0]];
  if (!order) return bytes.slice(from, to);
  const start = from & ~3;
  const out = new Uint8Array(to - from);
  for (let i = from; i < to; i++) out[i - from] = bytes[start + ((i - start) ^ order)];
  return out;
}

// The game's own packing (makerkit/yaz0.py has how it goes)
export function unpack(b) {
  if (u32(b, 0) !== 0x59617A30) return b;  // ("Yaz0")
  const out = new Uint8Array(u32(b, 4));
  let i = 16, o = 0, bits = 0, group = 0;
  while (o < out.length) {
    if (!bits) {
      group = b[i++];
      bits = 8;
    }
    if (group & 0x80) {
      out[o++] = b[i++];
    } else {
      const from = o - (((b[i] & 15) << 8) | b[i + 1]) - 1;
      let n = b[i] >> 4;
      i += 2;
      n = n ? n + 2 : b[i++] + 0x12;
      for (let k = 0; k < n && o < out.length; k++, o++) out[o] = out[from + k];
    }
    group <<= 1;
    bits--;
  }
  return out;
}

// A row of the ROM's file table: its file
export function fileOf(bytes, table, row) {
  const line = stretch(bytes, table + row * 16, table + row * 16 + 16);
  const [from, to, at, end] = [0, 4, 8, 12].map((k) => u32(line, k));
  if (to <= from || to - from > 0x400000 || at >= bytes.length) throw new Error("the ROM's file table isn't there");
  return unpack(stretch(bytes, at, end || at + to - from));
}

// {a row: its file}, for the rows a game's menus need (numbers.js)
export function filesOf(bytes, game) {
  const rows = new Set([game.font.row, ...Object.values(game.pictures).map((p) => p[0])]);
  return Object.fromEntries([...rows].map((row) => [row, fileOf(bytes, game.table, row)]));
}

// One picture of a file that keeps each of them packed: its table has where each ends
export function pieceOf(file, n) {
  const start = u32(file, 0);
  const from = n ? u32(file, 4 * n) : 0;
  return unpack(file.subarray(start + from, start + u32(file, 4 * n + 4)));
}
