// The runtime's manifest (runtime.json, beside the editor's folder) and its lists for the pickers (DESIGN.md, "The
// contract": manifest.js). Loaded once before the editor shows (loadManifest), so its exports are there for every
// part from then on.
//
//   manifest              runtime.json as it is
//   ootModels             Ocarina of Time's models (oot_models.json, beside it: makerkit/oot.py's list): {groups, list}
//   book                  what fights (fighters.json, beside it: makerkit's parts/fight.py's book()): every ready-made
//                         body as a boss and as a creature, and what a card, a body and a creature can be; with the
//                         game's own boss fights (fights: fights.py's table()) and what Link can begin with (link:
//                         parts/link.py's tables())
//   onManifest(f)         f told once they're all in
//   lists.actors          the game's and the runtime's actors, ACTOR_ names
//   lists.objects         objects, OBJECT_ and GAMEPLAY_ names
//   lists.songs           the game's songs, NA_BGM_ names (sequences)
//   lists.scenes          the game's scenes, SCENE_ names
//   lists.entrances       the game's entrances, ENTR_SCENE_ names without the prefix
//   lists.gis             the game's get-items, GI_ names
//   lists.fontWidths      each character's width in the message font (from " ")
//   lists.boxWidths       each box's widest line, by the box's type number
export let manifest = null;
export let ootModels = { groups: [], list: [] };
export let book = { fighters: {}, kinds: [], limits: {}, poses: [], creature: {}, boss: {}, fights: [],
                    link: { things: [], swords: [], shields: [], bottles: [], songs: [], bottles_max: 6, hearts: [3, 1, 20],
                            quivers: [30], bags: [20], wallets: [99], buttons: 3, bow: [], magic: [] } };

// Ocarina of Time's songs and its floors, walls and ceilings (oot_lists.json: makerkit's oot_songs.py and
// oot_textures.py): {songs: [{id, name, group}], textures: {groups: [[key, words]], list: [{id, group, use, name,
// size, mean}]}, icons: [{id, name}]}
export let ootLists = { songs: [], textures: { games: [], list: [] }, icons: [] };

export const lists = { actors: [], objects: [], songs: [], scenes: [], entrances: [], gis: [], fontWidths: [],
                       boxWidths: {} };

const waiting = [];
export const onManifest = (f) => void waiting.push(f);  // (told once it's all in: what a part makes of its lists)

const names = (o, prefix = "") => Object.keys(o || {}).filter((k) => k.startsWith(prefix)).sort();

export async function loadManifest(url = new URL("../runtime.json", document.baseURI).href) {
  const [r, o, f, l] = await Promise.all([fetch(url), fetch(new URL("oot_models.json", url)).catch(() => null),
                                       fetch(new URL("fighters.json", url)).catch(() => null),
                                       fetch(new URL("oot_lists.json", url)).catch(() => null)]);
  if (!r.ok) throw new Error(url + ": " + r.status);
  manifest = await r.json();
  if (o && o.ok) ootModels = await o.json();
  if (f && f.ok) book = await f.json();
  if (l && l.ok) ootLists = await l.json();
  for (const m of ootModels.list) if (m.anims === "link") m.anims = ootModels.link;  // (his, once in the file)
  lists.actors = names(manifest.actors);
  lists.objects = names(manifest.objects);
  lists.songs = names(manifest.sequences).filter((s) => !s.startsWith("NA_BGM_MAKER_SONG_"));  // (its own lines)
  lists.scenes = names(manifest.scenes);
  lists.entrances = names(manifest.entrance_scenes);
  lists.gis = names(manifest.values, "GI_");
  lists.fontWidths = manifest.font_widths || [];
  lists.boxWidths = manifest.box_line_max || {};
  for (const f of waiting) f();
  return manifest;
}
