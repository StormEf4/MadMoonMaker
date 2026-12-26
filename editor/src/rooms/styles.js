// Ready styles for a room: its floor, walls, ceiling and the song that goes with them, chosen as one (their picker is
// style-picker.js). The games' are a place's own surfaces (makerkit/game_textures.py's names, read from the maker's own
// ROM), the last few the maker's own textures. A room's look is written as if each surface had been picked by hand
// (look.js), so any of them can be changed after.
const of = (place, floor, wall, ceiling) => {
  const one = (v) => (Array.isArray(v) ? { texture: `${place}/${v[0]}`, color: v[1] } : v.includes(":") ? v : `${place}/${v}`);
  return { floor: one(floor), wall: one(wall), ceiling: one(ceiling) };
};
const own = (texture, color) => ({ texture, color });

// (a texture with a colour beside it is one of the game's grey ones, which it colours as it draws them)
export const STYLES = [
  { id: "stone_tower", game: "mm", name: "Stone Tower", music: "NA_BGM_STONE_TOWER_TEMPLE",
    look: of("mm:stone_tower_temple", "floor_1", "wall_1", "ceiling_1") },
  { id: "woodfall", game: "mm", name: "Woodfall", music: "NA_BGM_WOODFALL_TEMPLE",
    look: of("mm:woodfall_temple", "floor_1", "wall_1", "ceiling_1") },
  { id: "snowhead", game: "mm", name: "Snowhead", music: "NA_BGM_SNOWHEAD_TEMPLE",
    look: of("mm:snowhead_temple", "floor_4", "wall_17", "ceiling_4") },
  { id: "great_bay", game: "mm", name: "Great Bay", music: "NA_BGM_GREAT_BAY_TEMPLE",
    look: of("mm:great_bay_temple", "floor_2", "wall_1", "ceiling_1") },
  { id: "ikana_castle", game: "mm", name: "Ikana Castle", music: "NA_BGM_IKANA_CASTLE",
    look: of("mm:ikana_castle", "floor_1", "wall_2", "ceiling_1") },
  { id: "graves", game: "mm", name: "The graves", music: "NA_BGM_CAVERN",
    look: of("mm:graves", ["floor_1", [150, 142, 124]], ["wall_4", [128, 122, 112]], ["wall_1", [84, 80, 76]]) },
  { id: "clock_tower", game: "mm", name: "Clock Tower", music: "NA_BGM_CLOCK_TOWER",
    look: of("mm:clock_tower", "floor_6", "wall_3", "ceiling_1") },
  { id: "town_house", game: "mm", name: "Town house", music: "NA_BGM_INSIDE_A_HOUSE",
    look: of("mm:town_houses", "mm:clock_town/floor_18", "wall_4", "ceiling_3") },
  { id: "goron", game: "mm", name: "Goron cave", music: "NA_BGM_GORON_VILLAGE",
    look: of("mm:mountain", "floor_5", "wall_26", "wall_28") },
  { id: "deku_palace", game: "mm", name: "Deku Palace", music: "NA_BGM_DEKU_PALACE",
    look: of("mm:deku_palace", "floor_9", "wall_3", "floor_14") },
  { id: "pirates", game: "mm", name: "Pirates", music: "NA_BGM_PIRATES_FORTRESS",
    look: of("mm:pirates_fortress", "floor_2", ["wall_2", [150, 142, 128]], "ceiling_1") },
  { id: "zora_hall", game: "mm", name: "Zora Hall", music: "NA_BGM_ZORA_HALL",
    look: of("mm:great_bay", "floor_14", "wall_9", "ceiling_3") },
  { id: "fairy", game: "mm", name: "Fairy Fountain", music: "NA_BGM_FAIRY_FOUNTAIN",
    look: of("mm:fairy_fountain", ["floor_2", [170, 190, 214]], "wall_2", ["ceiling_1", [150, 160, 200]]) },
  { id: "moon", game: "mm", name: "The Moon", music: "NA_BGM_INTO_THE_MOON",
    look: of("mm:moon", "floor_7", "wall_24", "ceiling_4") },
  { id: "deku_tree", game: "oot", name: "Deku Tree", music: "oot:deku_tree",
    look: of("oot:deku_tree", "floor_1", "wall_2", "ceiling_8") },
  { id: "dodongo", game: "oot", name: "Dodongo's", music: "oot:dodongos_cavern",
    look: of("oot:dodongos_cavern", "floor_1", "wall_7", "ceiling_4") },
  { id: "jabu", game: "oot", name: "Jabu-Jabu", music: "oot:jabu_jabu",
    look: of("oot:jabu_jabu", "floor_5", "wall_2", "ceiling_2") },
  { id: "forest", game: "oot", name: "Forest", music: "oot:forest_temple",
    look: of("oot:forest_temple", "floor_1", "wall_2", "floor_1") },
  { id: "fire", game: "oot", name: "Fire", music: "oot:fire_temple",
    look: of("oot:fire_temple", "floor_8", "wall_2", "wall_1") },
  { id: "water", game: "oot", name: "Water", music: "oot:water_temple",
    look: of("oot:water_temple", "floor_1", "wall_2", "ceiling_1") },
  { id: "shadow", game: "oot", name: "Shadow", music: "oot:shadow_temple",
    look: of("oot:shadow_temple", "wall_1", "wall_2", "wall_2") },
  { id: "spirit", game: "oot", name: "Spirit", music: "oot:spirit_temple",
    look: of("oot:spirit_temple", "floor_3", "wall_1", "wall_20") },
  { id: "ganon", game: "oot", name: "Ganon's Castle", music: "oot:ganons_castle",
    look: of("oot:ganons_castle", "floor_2", "wall_6", "ceiling_4") },
  { id: "ivy", game: "own", name: "Ivy ruins", music: "NA_BGM_WOODFALL_TEMPLE",
    look: { floor: own("cobbles", [142, 136, 118]), wall: own("ivy", [104, 128, 80]), ceiling: [52, 62, 44] } },
  { id: "crystal", game: "own", name: "Crystal cave", music: "NA_BGM_ASTRAL_OBSERVATORY",
    look: { floor: own("hexes", [96, 108, 142]), wall: own("crystal", [118, 132, 196]), ceiling: own("rock", [54, 54, 84]) } },
  { id: "dragon", game: "own", name: "Dragon's den", music: "NA_BGM_MAJORAS_LAIR",
    look: { floor: own("plates", [118, 96, 82]), wall: own("scales", [142, 66, 48]), ceiling: own("rock", [62, 40, 36]) } },
  { id: "sand", game: "own", name: "Buried hall", music: "NA_BGM_IKANA_REGION",
    look: { floor: own("sand", [196, 168, 116]), wall: own("glyphs", [176, 146, 100]), ceiling: own("strata", [112, 90, 62]) } },
];

export const FIRST_STYLE = STYLES[0];  // (a new dungeon's)
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
export const styleOf = (room) => STYLES.find((s) => room && room.look && ["floor", "wall", "ceiling"].every((k) =>
  same(room.look[k], s.look[k]))) || null;

export const copy = (v) => JSON.parse(JSON.stringify(v));
// What a new room takes after the one it's put beside: its surfaces and its sky
export function lookLike(room) {
  const out = {};
  for (const k of ["look", "ceiling"]) if (room && room[k] !== undefined) out[k] = copy(room[k]);
  if (room && !out.look && (room.floor_color || room.wall_color)) {  // (a box room's two colours)
    out.look = { ...(room.floor_color ? { floor: copy(room.floor_color) } : {}),
                 ...(room.wall_color ? { wall: copy(room.wall_color) } : {}) };
  }
  return out;
}
