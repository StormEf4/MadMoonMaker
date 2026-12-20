// The runtime's manifest (runtime.json, beside the editor's folder) and its lists for the pickers (DESIGN.md, "The
// contract": manifest.js). Loaded once before the editor shows (loadManifest), so its exports are there for every
// part from then on.
//
//   manifest              runtime.json as it is
//   lists.actors          the game's and the runtime's actors, ACTOR_ names
//   lists.objects         objects, OBJECT_ and GAMEPLAY_ names
//   lists.songs           the game's songs, NA_BGM_ names (sequences)
//   lists.scenes          the game's scenes, SCENE_ names
//   lists.entrances       the game's entrances, ENTR_SCENE_ names without the prefix
//   lists.gis             the game's get-items, GI_ names
//   lists.fontWidths      each character's width in the message font (from " ")
//   lists.boxWidths       each box's widest line, by the box's type number
export let manifest = null;

export const lists = { actors: [], objects: [], songs: [], scenes: [], entrances: [], gis: [], fontWidths: [],
                       boxWidths: {} };

const names = (o, prefix = "") => Object.keys(o || {}).filter((k) => k.startsWith(prefix)).sort();

export async function loadManifest(url = new URL("../runtime.json", document.baseURI).href) {
  const r = await fetch(url);
  if (!r.ok) throw new Error(url + ": " + r.status);
  manifest = await r.json();
  lists.actors = names(manifest.actors);
  lists.objects = names(manifest.objects);
  lists.songs = names(manifest.sequences);
  lists.scenes = names(manifest.scenes);
  lists.entrances = names(manifest.entrance_scenes);
  lists.gis = names(manifest.values, "GI_");
  lists.fontWidths = manifest.font_widths || [];
  lists.boxWidths = manifest.box_line_max || {};
  return manifest;
}
