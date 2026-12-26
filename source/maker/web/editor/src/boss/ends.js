// What a boss's fight keeps Link from using, and what's left once it's beaten: the boss's "refuse" and "reward"
// (maker/README.md, "The boss"), on the page of one of the maker's own and of the game's own alike. BossEnds is simple
// mode's, switches with a picture; EndSections is advanced mode's, every field, with ToPick for where Link is sent.
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { useProblems } from "../checks.js";
import { Combo, Field, NumberInput, Row, Select, schemaAt } from "../forms/index.js";
import { lists } from "../manifest.js";
import { store, useProject } from "../store.js";
import { freshName } from "../refs.js";
import { EzSection, Toggle, arr, obj } from "../people/easy-ui.js";
import { Section } from "./common.js";

export const REFUSALS = {
  heal: { label: "Healing", what: "Potions, fairies and the project's healing items" },
  magic: { label: "Magic refills", what: "Whatever restores his magic" },
  masks: { label: "Masks", what: "Every mask and transformation" },
  explosives: { label: "Explosives", what: "Bombs, bombchus and powder kegs" },
};

// ------------------------------------------------------------------------------------------------- simple mode's
// [the refusal, its picture, its words, what it means]
const REFUSE = [["heal", "refuse:heal", "No healing", "Potions, fairies and healing items don't work in this fight"],
  ["magic", "refuse:magic", "No magic refills", "Nothing refills Link's magic in this fight"],
  ["masks", "refuse:masks", "No masks", "Link can't wear masks or change form in this fight"],
  ["explosives", "refuse:explosives", "No bombs", "Bombs, bombchus and powder kegs don't work in this fight"]];

export function BossEnds({ ptr, boss }) {
  const refuse = arr(boss.refuse), reward = obj(boss.reward);
  const set = (key, value, label) => store.set(join(ptr, key), value, label);
  const toggleRefuse = (k, on) => set("refuse", on ? [...refuse, k] : refuse.filter((r) => r !== k),
    on ? "refuse it in this fight" : "allow it in this fight");
  // (the heart container is out until its flag is set, so each has a flag of its own)
  const setHeart = (on) => {
    if (on) {
      const flag = freshName("flag", `${reward.flag || "boss"}_heart`);
      store.batch("leave a heart container", () => {
        store.set("/flags", [...arr(store.get("/flags")), flag]);
        set("reward", { ...reward, heart: flag });
      });
    } else {
      const { heart, ...rest } = reward;
      store.batch("no heart container", () => {
        set("reward", rest);
        if (typeof heart === "string") store.set("/flags", arr(store.get("/flags")).filter((f) => f !== heart));
      });
    }
  };
  const setWarp = (on) => {
    const { warp, ...rest } = reward;
    set("reward", on ? { ...rest, warp: "back" } : rest, on ? "leave a blue warp" : "no blue warp");
  };
  return html`<${EzSection} title="What Link can't use in this fight" name="refuse">
      <div class="ch-row">${REFUSE.map(([k, art, w, tip]) => html`<${Toggle} key=${k} name=${`refuse-${k}`} art=${art}
        label=${w} tip=${tip} on=${refuse.includes(k)} onChange=${(on) => toggleRefuse(k, on)} />`)}</div>
    <//>
    <${EzSection} title="When it's beaten" name="reward">
      <div class="ch-row">
        <${Toggle} name="heart" art="reward:heart" label="It leaves a heart container" on=${reward.heart != null}
          tip="Link gets one more heart" onChange=${setHeart} />
        <${Toggle} name="warp" art="reward:warp" label="A blue warp takes Link out" on=${!!reward.warp}
          tip="A blue light appears: stepping in takes Link back to where he came in" onChange=${setWarp} />
      </div>
    <//>`;
}

// ------------------------------------------------------------------------------------------------- advanced mode's
// Where Link is sent, as an exit's "to" says it: nowhere (`none`: its words), back, a start point of a scene of the
// project's, or an entrance of the game's
export function ToPick({ ptr, value, label, none }) {
  const scenes = useProject((p) => arr(p && p.scenes));
  const mode = value === undefined || value === false ? "none" : value === true || value === "back" ? "back" :
    value && typeof value === "object" ? ("game" in value ? "game" : "scene") : "none";
  const names = scenes.map((s) => s && s.name).filter((n) => typeof n === "string");
  const sc = mode === "scene" ? scenes.find((s) => s && s.name === value.scene) : null;
  const spawns = arr(sc && sc.spawns);
  const set = (v) => (v === undefined ? store.remove(ptr, "change " + label) : store.set(ptr, v, "change " + label));
  const modes = { none, back: "Back where Link came into the scene", scene: "To a spawn of one of the project's scenes",
                  game: "To an entrance of the game's" };
  return html`<div class="pick warp-pick">
    <${Select} label=${label} options=${Object.keys(modes)} labels=${Object.values(modes)}
      value=${mode} onChange=${(m) => set(m === "none" ? undefined : m === "back" ? "back" : m === "scene" ?
        { scene: names[0] || "", spawn: 0 } : { game: "SOUTH_CLOCK_TOWN", spawn: 0 })} />
    ${mode === "scene" ? html`<${Select} label="its scene" options=${names} value=${value.scene}
        onChange=${(n) => set({ ...value, scene: n, spawn: 0 })} blank="(choose a scene)" />
      <${Select} label="its spawn" options=${spawns.map((_, i) => i)} value=${value.spawn === undefined ? 0 :
        value.spawn} labels=${spawns.map((s, i) => `spawn ${i + 1}${s && s.room !== undefined ? ", in " + s.room :
        ""}`)} onChange=${(n) => set({ ...value, spawn: n })} />` : null}
    ${mode === "game" ? html`<${Combo} value=${value.game} list=${lists.entrances} listId="dl-entrances"
        label="the game's entrance" placeholder="SOUTH_CLOCK_TOWN" onChange=${(n) => set({ ...value, game: n })} />
      <${NumberInput} small value=${value.spawn} s=${{ type: "integer", minimum: 0, maximum: 31 }} label="its spawn"
        placeholder="0" onChange=${(n) => set({ ...value, spawn: n })} />` : null}
  </div>`;
}

// The project's first flag's name (a new heart container's, until the maker picks one), or "" with none
const firstFlag = (p) => {
  const f = arr(p && p.flags)[0];
  return typeof f === "string" ? f : f && typeof f.name === "string" ? f.name : "";
};

export function EndSections({ ptr, boss }) {
  const project = useProject();
  const refuse = arr(boss.refuse), reward = obj(boss.reward), its = (key) => join(ptr, "reward", key);
  const toggle = (r) => {
    const next = refuse.includes(r) ? refuse.filter((x) => x !== r) :
      Object.keys(REFUSALS).filter((x) => x === r || refuse.includes(x));
    if (next.length) store.set(join(ptr, "refuse"), next, "change what its fight refuses");
    else store.remove(join(ptr, "refuse"), "change what its fight refuses");
  };
  return html`<${Section} title="What Link can't use in its fight" note="Greyed on his buttons while it fights; everything
      works again once it's over">
      <div class="refusals" data-ptr=${join(ptr, "refuse")}>${Object.entries(REFUSALS).map(([r, w]) => html`<button
        type="button" key=${r} class=${"refusal" + (refuse.includes(r) ? " on" : "")} aria-pressed=${refuse
        .includes(r)} data-refuse=${r} onClick=${() => toggle(r)}><b>${w.label}</b><span>${w.what}</span>
        </button>`)}</div><//>
    <${Section} title="When it's beaten">
      <div class="form">
        <${Field} sref=${schemaAt(its("flag"), project)} ptr=${its("flag")} label="It sets" />
        <${Row} ptr=${its("heart")} label="A heart container" help="Out until its flag is set, as Link takes it"
          problems=${useProblems(its("heart"))}>
          <label class="check"><input type="checkbox" checked=${reward.heart !== undefined}
            aria-label="a heart container" onChange=${(e) => (e.currentTarget.checked ?
              store.set(its("heart"), firstFlag(project), "give a heart container") :
              store.remove(its("heart"), "no heart container"))} />
            <span>${reward.heart !== undefined ? "yes, until" : "no"}</span></label>
          ${reward.heart !== undefined ? html`<${Field} sref=${schemaAt(its("heart"), project)} ptr=${its("heart")}
            label="this flag is set" />` : null}<//>
        <${Row} ptr=${its("warp")} label="A blue warp" help="Out of the arena once it's beaten"
          problems=${useProblems(its("warp"))}>
          <${ToPick} ptr=${its("warp")} value=${reward.warp} label="its blue warp" none="No blue warp" /><//>
      </div><//>`;
}
