// A game's look, put together from its own pictures: {vars: the pictures game.css lays out, by the names it calls them},
// its letters, and its icons (icons.js). Every colour here is one the game's own code gives that picture.
import { GAMES } from "./numbers.js";
import { address, canvas, crop, each, flip, grow, join, pictures, tile, tint, trim } from "./pix.js";
import { facesOf } from "./font.js";

// The stone of each game's pause screen; what its A, B and C buttons are; its files' windows; and its menus' page
const COLOURS = {
  mm: { stone: [180, 180, 120], plate: [150, 140, 90], a: [100, 200, 255], b: [100, 255, 120], c: [255, 240, 0],
        window: [100, 150, 255], low: [0, 0, 0] },
  oot: { stone: [120, 160, 200], plate: [90, 100, 130], a: [90, 90, 255], b: [0, 200, 80], c: [255, 200, 40],
         window: [100, 150, 255], low: [0, 0, 0] },
};
const HEART = { full: [[255, 70, 50], [50, 40, 60]], magic: [0, 200, 0] };
const PAPER = { mm: { high: [255, 255, 215], low: [100, 100, 100] }, oot: { high: [250, 244, 222], low: [60, 60, 70] } };

const lift = (c, by) => c.map((v) => Math.min(255, Math.round(v * by)));

// The stone smoothed out: its grain about one brightness, so words can be read anywhere on it
function even(c, level, grain) {
  const { data } = c.getContext("2d").getImageData(0, 0, c.width, c.height);
  let sum = 0;
  for (let i = 0; i < data.length; i += 4) sum += data[i];
  const mean = sum / (data.length / 4);
  return each(c, ([r]) => { const v = Math.max(0, Math.min(255, level + (r - mean) * grain)); return [v, v, v, 255]; });
}

// A plate with its face the same all over, its worn edge as it is: a word anywhere on it is read
function level(plate) {
  const [w, h, e] = [plate.width, plate.height, 3];
  const face = crop(plate, e, e, w - 2 * e, h - 2 * e), out = crop(plate, 0, 0, w, h);
  out.getContext("2d").drawImage(even(face, 176, 0.45), e, e);
  return out;
}

// The page of the pause screen: its frame of stone round a dark well, 240 by 160
function page(at, game) {
  const name = game === "mm" ? (x, y) => (x === 1 && !y ? "pause_game_over_1_0" : `pause_save_${x}_${y}`) :
    (x, y) => (x === 1 && !y ? "PauseGameOver10" : `PauseSave${x}${y}`);
  return join([0, 1, 2, 3, 4].map((y) => [0, 1, 2].map((x) => at(name(x, y)))));
}

// A window of the file screen, whole: the game lets its right side fade out, so the left's is turned over onto it
function windowOf(at, colour) {
  const all = tint(join([0, 1, 2, 3, 4].map((y) => [0, 1, 2, 3].map((x) => at(`window_${y}${x}`)))), colour);
  const w = 160, out = canvas(2 * w, 160), g = out.getContext("2d");
  g.drawImage(all, 0, 0, w, 160, 0, 0, w, 160);
  g.setTransform(-1, 0, 0, 1, 2 * w, 0);
  g.drawImage(all, 0, 0, w, 160, 0, 0, w, 160);
  return out;
}

export async function dress(files, game) {
  const of = GAMES[game], at = pictures(files, of), C = COLOURS[game];
  const vars = {};
  const put = (name, c) => { vars["--g-" + name] = c; };

  // Stone: the frame's bars
  const rock = game === "mm" ? crop(at("pause_map_1_2"), 34, 2, 46, 28) : crop(at("InfoPanelBgLeft"), 10, 6, 60, 14);
  put("stone", grow(tile(tint(even(rock, 172, game === "mm" ? 0.7 : 0.75), lift(C.stone, 1.12))), 2));
  put("stone-dark", grow(tile(tint(even(rock, 88, 0.62), C.stone)), 2));

  // The pause screen's page, and its plates
  const framed = page(at, game);
  put("page", grow(tint(framed, lift(C.stone, 1.12)), 3));
  put("page-dark", grow(tint(framed, lift(C.stone, 0.74)), 3));
  const plate = trim(game === "mm" ? join([[at("name_panel_left"), at("name_panel_right")]]) :
    join([[at("InfoPanelBgLeft"), at("InfoPanelBgRight")]]));
  const plates = { plate: lift(C.stone, 1.18), "plate-dark": lift(C.plate, 0.8), a: C.a, b: C.b, c: C.c };
  for (const [name, colour] of Object.entries(plates)) put(name, grow(tint(level(plate), colour), 3));

  // Slots: a square let into the map page's stone, and the outline of what's equipped
  put("slot", grow(tint(at("equipped_item_outline"), lift(C.stone, 1.1)), 3));
  put("chosen", grow(tint(at("equipped_item_outline"), [255, 255, 0]), 3));
  // What's chosen: Majora's Mask's four dots, going round, or Ocarina of Time's four corners
  const dot = at("pause_menu_cursor");
  put("dot", dot ? grow(trim(each(dot, ([r, , , a]) => [255, 160 + (r * 95) / 255, r * 0.4, a])), 3) : canvas(1, 1));
  if (!dot) {
    const [tl, tr, bl, br] = ["TopLeft", "TopRight", "BottomLeft", "BottomRight"].map((k) => at("PauseMenuCursor" + k));
    put("corners", grow(tint(join([[tl, tr], [bl, br]]), [255, 255, 0]), 3));
  }

  // The file screen's windows
  put("window", grow(windowOf(at, C.window), 2));
  put("name-box", grow(tint(trim(at("file_name_box")), C.window), 3));

  // By day, the panels' stone, as pale as the notebook's paper
  const { high, low } = PAPER[game];
  put("paper", grow(tile(tint(even(rock, 214, 0.28), high, low)), 2));
  if (game === "mm") {
    put("sun", grow(tint(trim(at("three_day_clock_sun_hour")), [255, 210, 60]), 3));
    put("moon", grow(tint(trim(at("three_day_clock_moon_hour")), [110, 160, 255]), 3));
  }
  // The message box: black, wood or blue
  const box = at("message_default_background"), half = join([[box, flip(box)]]);
  put("box", each(half, ([, , , a]) => [0, 0, 0, a * 0.667]));
  put("box-2", each(half, ([, , , a]) => [0, 10, 50, a * 0.667]));
  put("more-blue", grow(tint(trim(at("message_continue_triangle")), [50, 130, 255]), 3));
  put("end-blue", grow(tint(trim(at("message_end_square")), [50, 130, 255]), 3));
  put("sign", grow(tint(at("message_sign_background"), [120, 84, 48], [58, 38, 20]), 2));

  // The buttons, the hearts and the magic meter of the screen as it's played
  for (const k of ["a", "b", "c"]) put("disc-" + k, grow(tint(trim(at("button_background")), C[k]), 3));
  for (const [k, name] of [["full", "heart_full"], ["half", "heart_half"], ["empty", "heart_empty"]]) {
    put("heart-" + k, grow(tint(trim(at(name)), ...HEART.full), 4));
  }
  const [end, mid, fill] = ["magic_meter_end", "magic_meter_mid", "magic_meter_fill"].map(at);
  put("meter", grow(trim(join([[end, mid, flip(end)]])), 3));
  for (const [k, colour] of [["ok", HEART.magic], ["warn", [250, 250, 0]], ["over", [255, 60, 40]]]) {
    put("fill-" + k, grow(tint(fill, colour), 2));
  }
  put("more", grow(tint(trim(at("message_continue_triangle")), [255, 255, 255]), 3));
  const map = at("world_map_image");
  if (map) put("map", grow(map, 4));

  const out = {};
  await Promise.all(Object.entries(vars).map(async ([k, c]) => { out[k] = `url(${await address(c)})`; }));
  const { em, faces } = facesOf(files[of.font.row], of.font.widths, game);
  return { vars: { ...out, "--g-em": em }, at, faces };
}
