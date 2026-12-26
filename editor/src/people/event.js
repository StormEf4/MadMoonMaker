// An event's inspector, read as a sentence (makerkit/parts/puzzles.py, the runtime's En_Maker_Event): "When <all of /
// any one of> <these flags are set>, and <the room is cleared>, and <the foes here are beaten>, and <Link stands here>,
// held <n> seconds, then <it
// sets / clears a flag> (what that flag does, in words), <the solved chime>, <a look at a spot>, <once / every time>".
// Each part is what the runtime's event can do; a spot or an area is picked on a small plan of the room. "Wire it to"
// makes the flag it sets the one a shutter, a chest, a torch, a block or a thing waits on (one step).
import { isFoe } from "../boss/fighters.js";
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { select } from "../nav.js";
import { store } from "../store.js";
import { NumberInput } from "../forms/index.js";
import { setsFlag, waitsKey } from "../props/table.js";
import { doneWords, happensWords } from "../props/words.js";
import { Button, Menu } from "../ui/index.js";
import { FlagPick, flagKey, flagWords, freeSwitch, keyWords, useSceneFlags, usesWords } from "./flags.js";
import { HalfDays, Insp, Line, Seg, Where, setter, useThing } from "./common.js";
import { RoomPlan, middleOf, roomGeom, thingSpot } from "./plan.js";
import { giWords, thingNoun } from "./words.js";

const arr = (v) => (Array.isArray(v) ? v : []);
const MAX_FLAGS = 4;
const LOOK_SECONDS = 3;

const lookOf = (t) => (Array.isArray(t.look) ? { at: t.look, seconds: LOOK_SECONDS } : t.look && typeof t.look ===
  "object" ? { at: t.look.at, seconds: typeof t.look.seconds === "number" ? t.look.seconds : LOOK_SECONDS } : null);

const joinWords = (list, and = "and") => (list.length <= 1 ? list.join("") : list.length === 2 ?
  `${list[0]} ${and} ${list[1]}` : `${list.slice(0, -1).join(", ")} ${and} ${list[list.length - 1]}`);

// The event in a sentence
export function eventWords(t, scene, uses, ri) {
  const w = t.when && typeof t.when === "object" ? t.when : {};
  const parts = [];
  const flags = arr(w.flags).map((f) => flagWords(f, "s", scene));
  if (flags.length === 1) parts.push(`${flags[0]} is set`);
  else if (flags.length > 1) parts.push(w.any ? `any one of ${joinWords(flags, "or")} is set` :
    `${joinWords(flags)} are ${flags.length === 2 ? "both" : "all"} set`);
  if (w.cleared === true) parts.push("this room is cleared");
  else if (typeof w.cleared === "string") parts.push(`room ${w.cleared} is cleared`);
  if (Array.isArray(w.beaten)) parts.push("the foes of its part of the room are beaten");
  if (Array.isArray(w.inside)) parts.push("Link stands in its area");
  const after = typeof w.after === "number" && w.after > 0 ? `, for ${w.after} second${w.after === 1 ? "" : "s"}` : "";
  const when = parts.length ? `When ${joinWords(parts)}${after}` : `As Link comes into the room${after ? after.replace(
    ", for", ", after") : ""}`;
  const th = t.then && typeof t.then === "object" ? t.then : {};
  const does = [];
  const target = th.set !== undefined ? th.set : th.clear;
  if (target !== undefined) {
    const k = flagKey(target, "s");
    const what = usesWords(uses.get(k), null).filter((x) => !x.startsWith("an event"));
    does.push(`${th.set !== undefined ? "sets" : "clears"} ${keyWords(k, scene)}${what.length ? ` (${what.slice(0, 2)
      .join("; ")})` : ""}`);
  }
  if (t.chime !== false) does.push("plays the solved chime");
  const look = lookOf(t);
  if (look) does.push(`looks at a spot for ${look.seconds} seconds`);
  return `${when}, it ${does.length ? joinWords(does) : "does nothing"}. ${t.every ? "Every time it comes to hold again."
    : "Once."}`;
}

// The flags a part of the scene sets, by what it is ({switch, torch, prop, chest: [{label, value}]}), for "When"
function sources(scene, ri) {
  const out = { switch: [], torch: [], prop: [], chest: [] };
  arr(scene.rooms).forEach((r, j) => arr(r && r.put).forEach((t) => {
    if (!t || typeof t !== "object") return;
    const room = r && r.name ? r.name : `room ${j + 1}`;
    const here = j === ri ? " (here)" : ` in ${room}`;
    if (t.kind === "switch" && t.flag !== undefined) {
      out.switch.push({ label: `${thingNoun(t)}${here}, switch flag ${typeof t.flag === "object" ? t.flag.switch : t.flag}`,
                        value: { switch: typeof t.flag === "object" ? t.flag.switch : t.flag } });
    }
    if (t.kind === "torch" && t.lit === "sets_switch" && t.flag !== undefined) {
      out.torch.push({ label: `a torch${here}, switch flag ${typeof t.flag === "object" ? t.flag.switch : t.flag}`,
                       value: { switch: typeof t.flag === "object" ? t.flag.switch : t.flag } });
    }
    if (setsFlag(t) && t.sets !== undefined) {
      const n = typeof t.sets === "object" ? t.sets.switch : t.sets;
      out.prop.push({ label: `${thingNoun(t)} ${doneWords(t)}${here}, switch flag ${n}`, value: { switch: n } });
    }
    if (t.kind === "chest" && t.flag !== undefined) {
      const n = typeof t.flag === "object" ? t.flag.chest : t.flag;
      out.chest.push({ label: `the chest (${giWords(t.item)})${here}, chest flag ${n}`, value: { chest: n } });
    }
  }));
  return out;
}

// What a flag can be wired to: the scene's shutters, chests, torches, blocks and things, the game's own among them
function targets(scene, si) {
  const out = [];
  arr(scene.doors).forEach((d, i) => {
    if (!d || d.kind !== "shutter") return;
    const rs = arr(d.rooms).join(" and ");
    out.push({ group: "Open a shutter", label: `the shutter between ${rs}`, ptr: `/scenes/${si}/doors/${i}`,
               flagOf: (x) => (x.lock && typeof x.lock === "object" && "switch" in x.lock ? x.lock.switch : null),
               wire: (x, n) => ({ ...x, lock: { switch: n } }) });
  });
  arr(scene.rooms).forEach((r, j) => arr(r && r.put).forEach((t, k) => {
    if (!t || typeof t !== "object") return;
    const room = r && r.name ? r.name : `room ${j + 1}`;
    const ptr = `/scenes/${si}/rooms/${j}/put/${k}`;
    const num = (v) => (typeof v === "number" ? v : v && typeof v === "object" && "switch" in v ? v.switch : null);
    if (t.kind === "chest" && t.size !== "ornate") {
      out.push({ group: "Make a chest appear", label: `the chest (${giWords(t.item)}) in ${room}`, ptr,
                 flagOf: (x) => (x.appear !== "cleared" ? num(x.appear) : null),
                 wire: (x, n) => ({ ...x, appear: { switch: n } }) });
    }
    if (t.kind === "torch") {
      out.push({ group: "Light a torch", label: `a torch in ${room}`, ptr,
                 flagOf: (x) => (x.lit === "by_switch" ? num(x.flag) : null),
                 wire: (x, n) => ({ ...x, lit: "by_switch", flag: n }) });
    }
    if (t.kind === "block") {
      out.push({ group: "Make a block appear", label: `the push block in ${room}`, ptr,
                 flagOf: (x) => num(x.appears_on),
                 wire: (x, n) => {
                   const y = { ...x, appears_on: n };
                   delete y.gone_on;
                   return y;
                 } });
      out.push({ group: "Take a block away", label: `the push block in ${room}`, ptr, flagOf: (x) => num(x.gone_on),
                 wire: (x, n) => {
                   const y = { ...x, gone_on: n };
                   delete y.appears_on;
                   return y;
                 } });
    }
    const waits = waitsKey(t);
    if (waits) {
      out.push({ group: "Work one of the game's things", label: `${thingNoun(t)} in ${room} (it ${happensWords(t, waits)})`, ptr,
                 flagOf: (x) => num(x[waits]), wire: (x, n) => ({ ...x, [waits]: { switch: n },
                   ...(x.prop === "hookshot_post" ? { variant: "rises" } : {}) }) });
    }
    if (t.kind === "thing") {
      out.push({ group: "Show a thing", label: `${thingNoun(t)} in ${room}`, ptr,
                 flagOf: (x) => num(x.need), wire: (x, n) => ({ ...x, need: { switch: n } }) });
      if (t.model) {
        out.push({ group: "Move a thing", label: `${thingNoun(t)} in ${room}`, ptr, flagOf: (x) => num(x.moves_on),
                   wire: (x, n) => ({ ...x, moves_on: { switch: n }, ...(x.motion === "path" && !x.moves ?
                     { moves: "starts" } : {}) }) });
      }
    }
  }));
  return out;
}

export function EventInsp({ ptr }) {
  const { value: t, room, scene, si, ri, k } = useThing(ptr);
  const { uses } = useSceneFlags(si);
  const set = setter(ptr);
  const when = t.when && typeof t.when === "object" ? t.when : {};
  const flags = arr(when.flags);
  const th = t.then && typeof t.then === "object" ? t.then : {};
  const act = th.set !== undefined ? "set" : th.clear !== undefined ? "clear" : "none";
  const target = act === "set" ? th.set : act === "clear" ? th.clear : undefined;
  const look = lookOf(t);
  const g = roomGeom(room);
  const things = arr(room.put);
  const src = sources(scene, ri);
  const setWhen = (key, v, label) => {
    const next = { ...when };
    if (v === undefined) delete next[key];
    else next[key] = v;
    if (Object.keys(next).length) store.set(join(ptr, "when"), next, label);
    else store.remove(join(ptr, "when"), label);
  };
  const addFlag = (v) => {
    if (flags.length >= MAX_FLAGS || flags.some((f) => flagKey(f, "s") === flagKey(v, "s"))) return;
    setWhen("flags", [...flags, v], "add a flag the event waits for");
  };
  // Its areas, each drawn on a small plan: where Link stands, and the part of the room whose foes are to be beaten
  const flat = (b) => (b.length === 6 ? [b[0], b[2], b[3], b[5]] : b.slice(0, 4));
  const area = Array.isArray(when.inside) ? flat(when.inside) : null;
  const foes = Array.isArray(when.beaten) ? flat(when.beaten) : null;
  const putArea = (key) => (b) => {
    const box = when[key];
    setWhen(key, box.length === 6 ? [b[0], box[1], b[1], b[2], box[4], b[3]] : b, "change the event's area");
  };
  const newArea = (key, half, label) => {
    const s = thingSpot(g, t) || middleOf(g);
    setWhen(key, [s[0] - half, s[2] - half, s[0] + half, s[2] + half], label);
  };
  const AreaCond = ({ of, at, words, stop, label }) => html`<div class="pp-cond pp-cond-area" data-ptr=${join(ptr,
      "when", of)}><span class="pp-cond-word">${words}</span>
    <${Button} small icon="x" title=${stop} onClick=${() => setWhen(of, undefined, "stop waiting for " + label)} />
    <${RoomPlan} room=${room} things=${things} current=${k} area=${at} onArea=${putArea(of)} height=${170}
      label=${label} />
    <div class="pp-sub">From ${at[0]}, ${at[1]} to ${at[2]}, ${at[3]}: ${at[2] - at[0]} by ${at[3] - at[1]}</div></div>`;
  const wireTo = (tg) => {
    store.batch("make the event " + tg.group.toLowerCase(), () => {
      const cur = store.get(tg.ptr);
      const own = tg.flagOf(cur);
      const mine = flagKey(target, "s");
      let n;
      if (mine && mine.startsWith("s:")) n = +mine.slice(2);
      else if (own !== null) n = own;
      else n = freeSwitch(si);
      if (own !== n) store.set(tg.ptr, tg.wire(cur, n));
      if (!(mine && mine === "s:" + n)) store.set(join(ptr, "then"), { [act === "clear" ? "clear" : "set"]: { switch: n } });
    });
  };
  const roomOptions = arr(scene.rooms).map((r, j) => [j === ri ? true : r && r.name ? r.name : j, j === ri ?
    "this room" : `room ${r && r.name ? r.name : j + 1}`]);
  const clearedNow = when.cleared === true ? true : when.cleared;
  const enemiesIn = (j) => arr(arr(scene.rooms)[j] && scene.rooms[j].put).filter(isFoe).length;
  const clearedRoom = when.cleared === true ? ri : arr(scene.rooms).findIndex((r) => r && r.name === when.cleared);
  const another = () => {
    const spot = middleOf(g);
    const n = freeSwitch(si);
    const ev = { kind: "event", ...(Array.isArray(t.cell) ? { cell: t.cell } : { pos: spot }),
                 when: { inside: [spot[0] - 100, spot[2] - 100, spot[0] + 100, spot[2] + 100] },
                 then: { set: { switch: n } } };
    const at = arr(room.put).length;
    store.batch("add an event", () => {
      if (!Array.isArray(store.get(`/scenes/${si}/rooms/${ri}/put`))) store.set(`/scenes/${si}/rooms/${ri}/put`, []);
      store.insert(`/scenes/${si}/rooms/${ri}/put/-`, ev);
    });
    select(`/scenes/${si}/rooms/${ri}/put/${at}`);
  };
  const tg = targets(scene, si);
  const groups = [...new Set(tg.map((x) => x.group))];
  return html`<${Insp} ptr=${ptr} kind="event" say=${eventWords(t, scene, uses, ri)}>
    <div class="pp-sentence">
      <section class="pp-clause" data-part="when">
        <h3>When</h3>
        ${flags.length > 1 ? html`<${Seg} label="all or any" value=${!!when.any} onChange=${(v) => setWhen("any",
          v ? true : undefined, v ? "any one of the event's flags" : "all the event's flags")}
          options=${[[false, "All of these are set"], [true, "Any one of these is set"]]} />` : null}
        ${flags.map((f, i) => html`<div class="pp-cond" key=${i} data-ptr=${join(ptr, "when", "flags", i)}>
          <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${f} self=${join(ptr, "when", "flags", i)}
            label=${"flag " + (i + 1)} onChange=${(v) => v !== undefined && setWhen("flags", flags.map((x, j) =>
              (j === i ? v : x)), "change a flag the event waits for")} />
          <span class="pp-cond-word">${flags.length === 1 ? "is set" : ""}</span>
          <${Button} small icon="x" title="Don't wait for this flag" onClick=${() => setWhen("flags", flags.length > 1 ?
            flags.filter((_, j) => j !== i) : undefined, "stop waiting for a flag")} /></div>`)}
        ${clearedNow !== undefined && clearedNow !== false ? html`<div class="pp-cond" data-ptr=${join(ptr, "when",
            "cleared")}><span class="pp-cond-word">${parts(flags) ? "and " : ""}the enemies of</span>
          <select class="in" aria-label="the room whose enemies" value=${String(clearedNow)} onChange=${(e) => {
            const v = e.currentTarget.value;
            setWhen("cleared", v === "true" ? true : v, "change the room the event waits on");
          }}>${roomOptions.map(([v, w]) => html`<option value=${String(v)}>${w}</option>`)}</select>
          <span class="pp-cond-word">are all beaten</span>
          <${Button} small icon="x" title="Don't wait for the room's clear"
            onClick=${() => setWhen("cleared", undefined, "stop waiting for a room's clear")} />
          ${clearedRoom >= 0 && !enemiesIn(clearedRoom) ? html`<div class="pp-note warn">No enemy is put there: it's
            never cleared.</div>` : null}</div>` : null}
        ${foes ? AreaCond({ of: "beaten", at: foes, words: `${parts(flags) || clearedNow ? "and " : ""}the foes in this
          part of the room are beaten (drag it, or its corners; drag on the floor for a new one)`, stop:
          "Don't wait for the foes of a part of the room", label: "the part whose foes are beaten" }) : null}
        ${area ? AreaCond({ of: "inside", at: area, words: `${parts(flags) || clearedNow || foes ? "and " : ""}Link
          stands in this area (drag it, or its corners; drag on the floor for a new one)`, stop:
          "Don't wait for Link to stand anywhere", label: "the area Link stands in" }) : null}
        <div class="pp-adds">
          ${flags.length < MAX_FLAGS ? html`<${Menu} label="A flag is set..." icon="plus" id=${"pp-when-flag"} items=${[
            ...src.switch.map((s) => ({ label: "A switch is pressed: " + s.label, onClick: () => addFlag(s.value) })),
            ...src.torch.map((s) => ({ label: "A torch is lit: " + s.label, onClick: () => addFlag(s.value) })),
            ...src.prop.map((s) => ({ label: s.label.charAt(0).toUpperCase() + s.label.slice(1), onClick: () =>
              addFlag(s.value) })),
            ...src.chest.map((s) => ({ label: "A chest is opened: " + s.label, onClick: () => addFlag(s.value) })),
            (src.switch.length + src.torch.length + src.prop.length + src.chest.length ? null : undefined),
            { label: "Another flag (chosen next)", id: "flag", onClick: () => addFlag({ switch: freeSwitch(si) }) },
          ].filter((x) => x !== undefined)} />` : null}
          ${clearedNow === undefined || clearedNow === false ? html`<${Button} small icon="plus"
            onClick=${() => setWhen("cleared", true, "wait for the room's clear")}>The room is cleared<//>` : null}
          ${foes ? null : html`<${Button} small icon="plus" onClick=${() => newArea("beaten", 200,
            "wait for the foes of a part of the room")}>The foes of a part of it are beaten<//>`}
          ${area ? null : html`<${Button} small icon="plus" onClick=${() => newArea("inside", 100,
            "wait for Link in an area")}>Link stands in an area<//>`}
        </div>
        ${!flags.length && !area && !foes && !(clearedNow !== undefined && clearedNow !== false) ? html`<p class="pp-sub">With
          nothing here, it happens as Link comes into the room.</p>` : null}
        <div class="pp-cond" data-ptr=${join(ptr, "when", "after")}><span class="pp-cond-word">held for</span>
          <${NumberInput} small value=${when.after} s=${{ type: "number", minimum: 0 }} label="seconds held"
            placeholder="0" onChange=${(v) => setWhen("after", v || undefined, "change how long the event waits")} />
          <span class="pp-cond-word">seconds in a row first</span></div>
      </section>
      <section class="pp-clause" data-part="then">
        <h3>Then</h3>
        <div class="pp-cond" data-ptr=${join(ptr, "then")}>
          <${Seg} label="what it does to a flag" value=${act} onChange=${(v) => {
            if (v === "none") store.remove(join(ptr, "then"), "the event sets no flag");
            else store.set(join(ptr, "then"), { [v]: target !== undefined ? target : { switch: freeSwitch(si) } },
              v === "set" ? "the event sets its flag" : "the event clears its flag");
          }} options=${[["set", "Set a flag"], ["clear", "Clear a flag"], ["none", "No flag"]]} />
        </div>
        ${act !== "none" ? html`<div class="pp-cond" data-ptr=${join(ptr, "then", act)}>
          <${FlagPick} si=${si} allow=${["p", "s", "c", "o", "r"]} value=${target} self=${join(ptr, "then", act)}
            label="the flag it changes" onChange=${(v) => v !== undefined && set("then", { [act]: v },
              "change the event's flag")} />
        </div>
        <div class="pp-adds">${groups.map((gr) => html`<${Menu} key=${gr} label=${gr + "..."} icon="link"
          items=${tg.filter((x) => x.group === gr).map((x) => ({ label: x.label, onClick: () => wireTo(x) }))} />`)}
        </div>` : null}
        <label class="check pp-cond"><input type="checkbox" checked=${t.chime !== false} data-field="chime"
          onChange=${(e) => set("chime", e.currentTarget.checked ? undefined : false, e.currentTarget.checked ?
            "the event plays the chime" : "the event plays no chime")} /><span>Play the solved chime</span></label>
        <label class="check pp-cond"><input type="checkbox" checked=${!!look} data-field="look"
          onChange=${(e) => {
            if (!e.currentTarget.checked) return set("look", undefined, "no look");
            const s = thingSpot(g, t) || middleOf(g);
            set("look", { at: [s[0], s[1] + 20, s[2]], seconds: LOOK_SECONDS }, "look at a spot");
          }} /><span>Look at a spot for a moment (click a spot or a thing below)</span></label>
        ${look ? html`<div class="pp-cond" data-ptr=${join(ptr, "look")}>
          <${NumberInput} small value=${look.seconds} s=${{ type: "number", minimum: 1.5, maximum: 20 }} label="seconds"
            onChange=${(v) => set("look", { at: look.at, seconds: v }, "change how long the look lasts")} />
          <span class="pp-cond-word">seconds, at ${arr(look.at).join(", ")}</span>
          <${RoomPlan} room=${room} things=${things} current=${-1} height=${150} label="the spot it looks at"
            spot=${Array.isArray(look.at) ? [look.at[0], look.at[2]] : null}
            onSpot=${(x, z, y) => set("look", { at: [x, y + 20, z], seconds: look.seconds },
              "change where the event looks")} /></div>` : null}
      </section>
      <section class="pp-clause" data-part="every">
        <h3>How often</h3>
        <${Seg} label="how often" value=${!!t.every} onChange=${(v) => set("every", v ? true : undefined,
          v ? "the event happens every time" : "the event happens once")}
          options=${[[false, "Once", "A once event that sets its flag is done while its flag is set"],
                     [true, "Every time", "Each time what it waits for comes to hold again"]]} />
      </section>
    </div>
    <${Line} label="Itself" help="Unseen: where it stands doesn't matter, but for its room"><span class="pp-plain">
      An event of ${room.name || "this room"}</span><//>
    <${Where} ptr=${ptr} value=${t} room=${room} yaw=${false} />
    <${HalfDays} ptr=${ptr} value=${t} />
    <div class="pp-actions"><${Button} small icon="plus" onClick=${another}>Another event in this room<//></div>
  <//>`;
}

const parts = (flags) => flags.length > 0;
