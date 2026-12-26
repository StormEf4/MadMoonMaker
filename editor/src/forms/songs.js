// A song chosen, wherever one is (a scene's, a boss's, a cutscene's): the game's own by its NA_BGM_ name, and Ocarina of
// Time's ("oot:forest_temple", makerkit/oot_songs.py), which play with their own instruments, read from the maker's own
// ROM of it.
//
//   songWords(id)     a song in words
//   SongOptions({value, none})   a <select>'s options, by game and by kind; `none`: words for no song at all
//   SongSelect({value, onChange, none, label, ...})   the select itself
import { html } from "../lib/html.js";
import { lists, ootLists } from "../manifest.js";

const upper = (s) => s.charAt(0).toUpperCase() + s.slice(1);

export function songWords(id) {
  if (!id) return "no music";
  const o = ootLists.songs.find((s) => s.id === id);
  return o ? o.name : upper(String(id).replace(/^NA_BGM_|^oot:/, "").toLowerCase().replace(/_/g, " "));
}

export function SongOptions({ value = null, none = "no music" }) {
  const opt = (id) => html`<option key=${id} value=${id} selected=${value === id}>${songWords(id)}</option>`;
  const known = !value || lists.songs.includes(value) || ootLists.songs.some((s) => s.id === value);
  const groups = [...new Set(ootLists.songs.map((s) => s.group))];
  return html`${none === null ? null : html`<option key="none" value="" selected=${!value}>${none}</option>`}
    ${known ? null : opt(value)}
    <optgroup key="mm" label="Majora's Mask">${lists.songs.map(opt)}</optgroup>
    ${groups.map((g) => html`<optgroup key=${g} label=${"Ocarina of Time: " + g.toLowerCase()}>${
      ootLists.songs.filter((s) => s.group === g).map((s) => opt(s.id))}</optgroup>`)}`;
}

export function SongSelect({ value, onChange, none = "no music", label = "music", ...rest }) {
  return html`<select ...${rest} aria-label=${label} value=${value || ""}
    onChange=${(e) => onChange(e.currentTarget.value || null)}><${SongOptions} value=${value || null} none=${none} /></select>`;
}
