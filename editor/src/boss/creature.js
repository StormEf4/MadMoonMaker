// A creature (a room's {"kind": "creature"}, or one of the project's own, /creatures/NAME): an enemy of the maker's with
// any body. One page for both modes (README.md, "Creatures"): its body, its size, how tough it is and what hurts it, what
// it does before it sees Link and after, its attacks as picture cards, and what's left when it's beaten; advanced mode
// has every field at its foot. The palette's Creatures part puts the ready-made ones and the project's own.
import { html } from "../lib/html.js";
import { get, join } from "../lib/pointer.js";
import { book, onManifest } from "../manifest.js";
import { isSimple } from "../mode.js";
import { navigate } from "../nav.js";
import { store, useProject } from "../store.js";
import { freshName, renameRef } from "../refs.js";
import { registerInspector, registerView } from "../views.js";
import { registerCategory, registerPart, registerParts } from "../rooms/palette.js";
import { fitsThing } from "../rooms/easy-parts.js";
import { pathFor } from "../rooms/paths.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { toast } from "../ui/index.js";
import { modelOf } from "../models/catalog.js";
import { Looks } from "../models/settings.js";
import { EzButton, EzHead, EzSection, Tiles, Toggle, WordSlider, arr, backToRoom, capital, obj, slug }
  from "../people/easy-ui.js";
import { putInRoom, spotOf } from "../people/easy.js";
import { AttackCards } from "./attacks.js";
import { BodyPick, PosesPick, ToughPick, lookArt, lookAs, setPose } from "./body.js";
import { addCreature, bodyOf, creatureName, creatureOf, creatures, fighter, isOot, nameCards } from "./fighters.js";
import { FormFallback, hearts, plural } from "./common.js";

const PUT = /\/(?:put|add)\/\d+$/;
const OWN = /^\/creatures\/[^/]+$/;
const lim = (k) => (book.creature && book.creature[k]) || [0, 0, 1];

const TOUGHNESS = [["weak", 2, "Weak", "A slash or two"], ["normal", 4, "Normal", "A few slashes"],
  ["tough", 10, "Tough", "A real fight"], ["mighty", 25, "Mighty", "Nearly a boss"]];
const SIZES = [["small", 0.6, "Small"], ["normal", 1, "Normal"], ["big", 1.5, "Big"], ["huge", 2.5, "Huge"]];
const IDLES = [["stand", "Stands still", "It waits where it is"], ["wander", "Wanders", "It walks about near its place"],
  ["buried", "Hides underground", "It comes up when Link is near"],
  ["patrol", "Walks a beat", "It goes from stop to stop along a path you draw in its room"]];
export const MOVES = [["chase", "Comes after Link", "Straight at Link"], ["circle", "Circles Link", "It keeps moving to his side"],
  ["keep", "Keeps its distance", "It stays back to shoot"], ["flee", "Runs away", "It keeps away from him"],
  ["stay", "Stays put", "It turns to him, and never leaves its place"]];
const DROPS = [["a_bit_of_everything", "A bit of anything", "item:given"], ["hearts", "Hearts", "item:heart"],
  ["rupees", "Rupees", "item:rupee_blue"], ["arrows", "Arrows", "item:arrows"], ["bombs", "Bombs", "item:bombs"],
  ["magic", "Magic", "item:magic_small"], ["sticks_and_nuts", "Sticks and nuts", "item:deku_nuts"],
  ["nothing", "Nothing", "item:nothing"]];
const near = (list, v) => (list.find(([, n]) => n === v) || ["custom"])[0];
const words = (list) => (n, lo, hi) => list[Math.min(list.length - 1, Math.floor(((n - lo) / (hi - lo || 1)) * list.length))];
const PACE = words(["Slow", "Steady", "Fast", "Very fast"]);
const SPEED = (n, lo, hi) => (n ? PACE(n, lo, hi) : "Doesn't move");
const SIGHT = words(["Only up close", "Near", "Across a room", "Far off", "From anywhere"]);

export function CreatureView({ ptr, inspector = false }) {
  const project = useProject((p) => p);
  const v = obj(get(project, ptr));
  const c = creatureOf(v, project);
  const own = OWN.test(ptr);
  const stem = slug(own ? ptr.split("/").pop() : creatureName(v), "creature");
  const body = bodyOf(c.look);
  const m = body && modelOf(body.model);
  const n = (k) => (typeof c[k] === "number" ? c[k] : lim(k)[0]);
  const set = (key, value, label) => (value === undefined ? store.remove(join(ptr, key), label) :
    store.set(join(ptr, key), value, label));
  const start = (key) => { // Another ready-made one: what's been changed on this one is kept, but its body
    const next = { ...store.get(ptr), creature: key };
    delete next.look;
    store.set(ptr, next, "make it a " + fighter(key).name);
  };
  const cards = {
    list: arr(c.cards), most: lim("cards_max") > 0 ? book.creature.cards_max : 4,
    set: (list, label) => store.set(join(ptr, "cards"), list, label),
    name: (list) => nameCards(list, stem),
  };
  const flag = v.flag;
  const setGone = (on) => {
    if (on) {
      const name = freshName("flag", `${stem}_beaten`);
      store.batch("gone for good once it's beaten", () => {
        store.set("/flags", [...arr(store.get("/flags")), name]);
        set("flag", name);
      });
    } else {
      store.batch("it comes back", () => {
        set("flag", undefined);
        if (typeof flag === "string") store.set("/flags", arr(store.get("/flags")).filter((f) => f !== flag));
      });
    }
  };
  // What it does before it sees Link: a beat needs its stops, in the room it's in
  const setIdle = (id) => {
    const { path, round, ...rest } = obj(store.get(ptr));
    if (id !== "patrol") return store.set(ptr, { ...rest, idle: id }, "change what it does");
    const stops = path || pathFor(get(project, ptr.split("/").slice(0, 5).join("/")), { ...rest, idle: id });
    if (!stops) return toast("It has nowhere to walk from there: put it where there's more floor", { kind: "bad" });
    return store.set(ptr, { ...rest, idle: id, path: stops }, "have it walk a beat");
  };
  const keep = () => {
    const name = freshName("creature", stem);
    const { name: called, ...rest } = obj(store.get(ptr)), next = { kind: rest.kind, creature: name };
    // (what's about its place stays with it, its beat too)
    const its = ["kind", "pos", "cell", "yaw", "on", "raise", "flag", "path", "round"];
    if (rest.idle === "patrol") its.push("idle");
    for (const k of its) {
      if (rest[k] !== undefined) next[k] = next[k] || rest[k];
      delete rest[k];
    }
    store.batch("keep it as a creature of your own", () => {
      store.set("/creatures", { ...obj(store.get("/creatures")), [name]: rest });
      store.set(ptr, next);
    });
    sfx("place");
    navigate("/creatures/" + name);
  };
  const base = typeof v.creature === "string" && obj(project.creatures)[v.creature] ? v.creature : null;
  const say = `${capital(plural(n("health"), "sword slash", "sword slashes"))} to beat. ${
    c.catches ? "A guard: it sends Link back when it sees him." : arr(c.cards).length ? `It has ${plural(arr(c.cards).length, "attack")}.` : "It only bumps into Link."}`;
  if (inspector) {
    return html`<div class="ch ch-creature narrow"><${EzHead} art=${lookArt(c.look)} name=${creatureName(v)} say=${say} />
      <div class="ch-row"><${EzButton} name="open-creature" onClick=${() => navigate(ptr)}>Open its page<//></div>
      <${FormFallback} ptr=${ptr} /></div>`;
  }
  const rename = own ? (to) => {
    const name = slug(to, "");
    if (name && renameRef("creature", ptr.split("/").pop(), name)) navigate("/creatures/" + name);
  } : (x) => set("name", x || undefined, "name it");
  return html`<div class="ch ch-creature" data-easy="creature">
    <${EzHead} art=${lookArt(c.look)} name=${own ? ptr.split("/").pop() : creatureName(v)} placeholder="Its name"
      onName=${own ? null : rename} say=${say} back=${own ? null : backToRoom(project, ptr)} />
    ${base ? html`<div class="ch-row bk-based"><p class="ch-help">It's one of your own creatures: what you change here
      is for this one alone.</p><${EzButton} name="open-own" onClick=${() => navigate("/creatures/" + base)}>Change all of
      them<//></div>` : own ? html`<p class="ch-help">Every one of these in your rooms changes with it. Put more from the
      palette's Fighters.</p>` : html`<div class="ch-row"><${EzButton} name="keep-own" art="cat:creatures"
      title="Then it's in the palette, and changing it changes every one of them" onClick=${keep}>Keep it as my own
      creature<//></div>`}
    <${EzSection} title="Its body" name="look">
      <${BodyPick} look=${c.look} as="creature" onLike=${start} onModel=${(id) => lookAs(ptr, id)} />
      <${Tiles} label="Its size" cls="wide" value=${near(SIZES, c.scale ?? 1)} options=${SIZES.map(([id, s, label]) => ({ id,
        label, art: "size:" + id }))} onPick=${(id) => set("scale", SIZES.find(([k]) => k === id)[1], "change its size")} />
      ${m ? html`<details class="md-fold" data-fold="poses"><summary>How it moves in each thing it does</summary>
        <${PosesPick} look=${c.look} onChange=${(p, a) => setPose(ptr, c.look, p, a)} /></details>` : null}
      ${m && obj(v.look).model ? html`<details class="md-fold" data-fold="looks"><summary>Its face and colours</summary>
        <${Looks} ptr=${join(ptr, "look")} t=${v.look} m=${{ ...m, anims: null }} /></details>` : null}
    <//>
    <${EzSection} title="How tough it is" name="tough">
      <${Tiles} label="How tough it is" cls="wide" value=${near(TOUGHNESS, n("health"))} options=${TOUGHNESS.map(([id, , label,
        tip]) => ({ id, label, tip, art: "tough:" + id }))} onPick=${(id) => set("health", TOUGHNESS.find(([k]) => k ===
        id)[1], "change how tough it is")} />
      <${WordSlider} name="health" label="How much it takes" value=${n("health")} min=${1} max=${60} ends=${["Little", "Lots"]}
        words=${(h) => plural(h, "slash", "slashes")} onChange=${(h) => set("health", h, "change how tough it is")} />
      <b class="bk-sub">When it can be hurt</b>
      <${ToughPick} tough=${c.tough} onChange=${(t, label) => set("tough", t, label)} />
    <//>
    <${EzSection} title="Before it sees Link" name="idle">
      <${Tiles} label="Before it sees Link" value=${c.idle || "stand"} options=${IDLES.filter(([id]) => !own || id !==
        "patrol").map(([id, label, tip]) => ({ id, label, tip, art: "idle:" + id }))} onPick=${setIdle} />
      ${c.idle === "patrol" ? html`<p class="ch-help">Draw its beat in its room: choose it there and drag its numbered
        stops.</p>` : null}
      <${WordSlider} name="notice" label="How far off it sees Link" value=${n("notice")} min=${lim("notice")[1]}
        max=${1200} step=${10} ends=${["Near", "Far"]} words=${(x) => SIGHT(x, lim("notice")[1], 1200)}
        onChange=${(x) => set("notice", x, "change how far it sees")} />
    <//>
    <${EzSection} title="Once it has" name="move">
      <div class="ch-row"><${Toggle} name="catches" art="use:return" label="It catches him: he's back where he came in"
        on=${!!c.catches} tip="A guard: it doesn't fight. Seen by it, Link is back where he came into the dungeon"
        onChange=${(on) => set("catches", on, "change what it does as it sees Link")} /></div>
      ${c.catches ? null : html`<${Tiles} label="Once it has" value=${c.move || "chase"} options=${MOVES.map(([id, label,
        tip]) => ({ id, label, tip, art: "move:" + id }))} onPick=${(id) => set("move", id, "change how it goes")} />`}
      <${WordSlider} name="speed" label="How fast" value=${n("speed")} min=${lim("speed")[1]} max=${lim("speed")[2]} step=${0.5}
        ends=${["Slow", "Fast"]} words=${(x) => SPEED(x, lim("speed")[1], lim("speed")[2])}
        onChange=${(x) => set("speed", x, "change how fast it is")} />
      <div class="ch-row"><${Toggle} name="hops" art="move:hops" label="It goes in hops" on=${!!c.hops}
        onChange=${(on) => set("hops", on, "change how it goes")} /></div>
    <//>
    ${c.catches ? null : html`<${EzSection} title="Its attacks" name="attacks" help="It uses one now and then, whichever suits how far off Link is. Click one to change it.">
      <${AttackCards} ...${cards} />
      ${arr(c.cards).length ? html`<${WordSlider} name="pause" label="How long between them" value=${n("pause")}
        min=${lim("pause")[1]} max=${lim("pause")[2]} step=${5} ends=${["Short", "Long"]}
        words=${(x) => `${Math.round(x / 2) / 10} seconds`} onChange=${(x) => set("pause", x, "change its pause")} />` : null}
      <${WordSlider} name="touch" label="Bumping into it" value=${n("touch")} min=${0} max=${lim("touch")[2]} step=${4}
        ends=${["Harmless", "Fierce"]} words=${(x) => (x ? `takes ${hearts(x)}` : "Harmless")}
        onChange=${(x) => set("touch", x, "change what bumping into it does")} />
    <//>`}
    <${EzSection} title="When it's beaten" name="beaten">
      <${Tiles} label="It leaves" value=${c.drop || "a_bit_of_everything"} options=${DROPS.map(([id, label, art]) => ({ id, label,
        art }))} onPick=${(id) => set("drop", id, "change what it leaves")} />
      <div class="ch-row">
        <${Toggle} name="bursts" art="hit:break" label="It goes up in an explosion" on=${!!c.bursts}
          onChange=${(on) => set("bursts", on, "change how it goes")} />
        ${own ? null : html`<${Toggle} name="gone" art="lock:cleared" label="It never comes back" on=${flag != null}
          tip="Once it's beaten it's gone for good, and other things can wait for it" onChange=${setGone} />`}</div>
    <//>
    <${EzSection} title="More about it" name="more"><div class="ch-row">
      <${Toggle} name="steady" art="tough:mighty" label="A blow doesn't stop it" on=${!!c.steady}
        tip="It goes on with what it's doing when it's hit" onChange=${(on) => set("steady", on, "change how it takes a blow")} />
      <${Toggle} name="lens" art="item:lens" label="Seen only with the Lens" on=${!!c.lens}
        tip="Only the Lens of Truth shows it" onChange=${(on) => set("lens", on, "change how it's seen")} /></div>
    <//>
    ${isSimple() ? null : html`<${FormFallback} ptr=${ptr} />`}
  </div>`;
}

// The project's own creatures side by side (/creatures)
function CreaturesView() {
  const own = useProject((p) => obj(p && p.creatures));
  return html`<div class="ch ch-creatures"><p class="ch-help">Your own creatures. Each is in the palette, and changing one
    here changes every one of them in your rooms.</p>
    <div class="ch-attacks">${Object.keys(own).map((k) => html`<button type="button" class="ch-card" key=${k} data-own=${k}
      onClick=${() => navigate(join("/creatures", k))}><span class="ch-card-pic"><${Art} name=${lookArt(creatureOf(k).look)}
      size=${88} /></span><span class="ch-card-words"><b>${capital(k.replace(/_/g, " "))}</b></span></button>`)}
      <button type="button" class="ch-card-add" onClick=${() => navigate(join("/creatures", addCreature()))}><b>+</b>
        <span>A new creature</span></button></div></div>`;
}
const isCreature = (v) => obj(v).kind === "creature";
registerView({ id: "creature", priority: 20, component: CreatureView,
  match: (ptr) => ((PUT.test(ptr) && isCreature(store.get(ptr))) || (OWN.test(ptr) && store.get(ptr)) ? {} : null) });
registerView({ id: "creatures", priority: 10, component: CreaturesView,
  match: (ptr) => (ptr === "/creatures" ? {} : null) });
registerInspector({ id: "creature", priority: 10, component: (p) => html`<${CreatureView} ...${p} inspector />`,
  match: (ptr, v) => (PUT.test(ptr) && isCreature(v) ? {} : null) });

// ------------------------------------------------------------------------------------------------------ the palette
const put = (creature, what) => (ctx) => store.batch("put " + what, () => putInRoom(ctx.ptr, { kind: "creature", creature,
                                                                                              ...spotOf(ctx) }));
const spoken = (k) => capital(k.replace(/_/g, " "));
registerCategory({ id: "creatures", label: "Fighters", art: "cat:creatures", order: 42,
  tip: "Creatures you can change: any body, any attacks",
  more: (project) => Object.keys(obj(obj(project).creatures)).map((k) => ({ id: "own-creature:" + k, label: spoken(k),
    art: lookArt(creatureOf(k, project).look), tip: "One of your own creatures" })) });
registerParts("own-creature:", (id) => {
  const k = id.slice("own-creature:".length);
  return { id, category: "creatures", label: spoken(k), art: lookArt(creatureOf(k).look), tip: "One of your own creatures",
           fits: fitsThing, place: put(k, "a " + spoken(k).toLowerCase()) };
});
onManifest(() => creatures().forEach(([key, f], i) => registerPart({
  id: "creature:" + key, category: "creatures", label: f.name, art: "fighter:" + key, order: (isOot(f) ? 100 : 300) + i,
  tip: `${f.name}: open it to change its attacks, how tough it is, even its body`, fits: fitsThing, place: put(key, "a " +
    f.name),
})));
// A guard: it walks a beat (where there's floor for one) and sends Link back
const GUARD = "deku_guard";
onManifest(() => fighter(GUARD) && registerPart({
  id: "guard", category: "creatures", label: "Guard", art: "fighter:" + GUARD, order: 10, fits: fitsThing,
  tip: "It walks a beat, and when it sees Link he's back where he came in. Drag its numbered stops to draw its beat",
  place: (ctx) => store.batch("put a guard", () => {
    const v = { kind: "creature", creature: GUARD, catches: true, ...spotOf(ctx) };
    const path = pathFor(ctx.room, { ...v, idle: "patrol" });
    return putInRoom(ctx.ptr, path ? { ...v, idle: "patrol", path } : v);
  }),
}));
