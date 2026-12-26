// The cutscene maker's clip panel (README.md, "Cutscenes"): the chosen clip in plain words, each kind's choices as
// pictures and sliders. A spot is chosen by a click in the preview, or taken from the view as it is ("Use this
// view"), so a maker never types a number unless they want to. Every change is one step of the undo.
import { html } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { SongSelect } from "../forms/songs.js";
import { manifest } from "../manifest.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { BoxWriter } from "../text/writer.js";
import { EzSection, Tiles, Toggle, WordSlider } from "../people/easy-ui.js";
import { pretty } from "../easy/words.js";
import { COLOURS, DOES, EASES, FOV, KIND_WORDS, SCREENS, SHOTS, SOUNDS, SOUND_DOES, ZOOM, actSeconds, addEffects,
         animOf, animsOf, arr, changeClip, clipAt, clipLabel, clipSeconds, copyClip, effectsWith, filmAt, lookOf, messageText, moveClip, moveEffects, obj, offset, peopleOf,
         round1, whoWords, word, writeMessage, yawTo } from "./model.js";
import { ActPanel } from "./animpick.js";
import { RigPanel } from "./rigpanel.js";
import { timesFor } from "./moves.js";
import { PACES, eachOf, puppetSeconds } from "./puppet.js";
import { removeClip, timeWords } from "./timeline.js";

const R = (v) => v.map((n) => Math.round(n));
const tiles = (list, art) => list.map(([id, label, tip]) => ({ id, label, tip, art: art(id) }));
const spotWords = (p) => (Array.isArray(p) ? `(${p.map((n) => Math.round(n)).join(", ")})` : "not chosen yet");
const compass = (deg) => {
  const d = ((Math.round(deg) % 360) + 360) % 360;
  const names = ["south", "south-east", "east", "north-east", "north", "north-west", "west", "south-west"];
  return `${d}\u00b0, ${names[Math.round(d / 45) % 8]}`;
};

// Someone: Link or a person of the scene (and, for words, no one)
function WhoPick({ value, onChange, people, label, none = false, name = "who" }) {
  const v = value === undefined ? "link" : value === null ? "" : value;
  return html`<label class="ct-field" data-field=${name}><span>${label}</span>
    <select value=${v} onChange=${(e) => onChange(e.currentTarget.value === "" ? null : e.currentTarget.value)}>
      ${none ? html`<option value="">No one (just words)</option>` : null}
      <option value="link">Link</option>
      ${people.map((p) => html`<option value=${p.name}>${pretty(p.name)}</option>`)}
    </select></label>`;
}

// A spot: chosen with a click in the preview, or from a quick choice
function Spot({ label, value, onPick, quick = [], name }) {
  return html`<div class="ct-field ct-spot" data-spot=${name}><span>${label}</span>
    <div class="ct-spot-row"><code>${spotWords(value)}</code>
      <button type="button" class="ct-btn" data-choose=${name} onClick=${onPick}>Choose in the view</button>
      ${quick.map(([words, fn]) => html`<button type="button" class="ct-btn ghost" key=${words}
        onClick=${fn}>${words}</button>`)}
    </div></div>`;
}

function Swatches({ value, onChange }) {
  const v = Array.isArray(value) ? value.join(",") : "0,0,0";
  return html`<div class="ct-field" data-field="color"><span>Colour</span><div class="ct-swatches">
    ${COLOURS.map(([n, rgb]) => html`<button type="button" key=${n} class=${"ct-swatch" + (rgb.join(",") === v ? " on" : "")}
      style=${{ background: `rgb(${rgb.join(",")})` }} title=${pretty(n)} aria-label=${pretty(n)}
      onClick=${() => onChange(rgb)} />`)}
    <input type="color" title="Any colour" value=${"#" + (Array.isArray(value) ? value : [0, 0, 0])
      .map((n) => n.toString(16).padStart(2, "0")).join("")} onChange=${(e) => {
        const h = e.currentTarget.value;
        onChange([1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
      }} />
  </div></div>`;
}

function Num({ label, value, onChange, min = 0, max = 300, step = 0.1, name, unit = "s" }) {
  return html`<label class="ct-field ct-num" data-field=${name}><span>${label}</span>
    <span class="ct-num-row"><input type="number" min=${min} max=${max} step=${step} value=${value}
      onChange=${(e) => {
        const n = Number(e.currentTarget.value);
        if (isFinite(n)) onChange(Math.max(min, Math.min(max, n)));
      }} />${unit}</span></label>`;
}

export function ClipPanel({ ptr, cs, project, sel, setSel, time, setTime, stage, pick, openStudio, fx, setFx }) {
  const tr = obj(arr(cs.tracks)[sel.t]);
  const c = obj(arr(tr.clips)[sel.c]);
  const cptr = join(ptr, "tracks", sel.t, "clips", sel.c);
  const kind = tr.kind;
  const people = peopleOf(project, cs.scene);
  const set = (patch, label = "change the clip") => {
    const now = store.get(cptr);
    if (!now) return;
    const next = { ...now, ...patch };
    for (const k of Object.keys(next)) if (next[k] === undefined) delete next[k];
    changeClip(ptr, sel.t, sel.c, next, label);
  };
  const film = filmAt(project, cs, clipAt(c));
  const view = () => stage.current && stage.current.view();
  const useView = (keys, label) => {
    const v = view();
    if (!v) return;
    set({ [keys[0]]: v.eye, [keys[1]]: v.look }, label);
    sfx("place");
  };
  const choose = (label, key) => pick(label, (pos) => set({ [key]: pos }, "choose a spot"));
  const at = clipAt(c), len = clipSeconds(kind, c, tr);

  let body = null;
  if (kind === "camera") {
    const shot = c.shot || "still";
    const pickShot = (s) => {
      const cam = film.camera;
      const patch = { shot: s };
      if ((s === "still" || s === "move") && !Array.isArray(c.eye)) Object.assign(patch, { eye: R(cam.eye), look: R(cam.look) });
      if (s === "move" && !Array.isArray(c.to_eye)) {
        Object.assign(patch, { to_eye: R(offset(cam.eye, yawTo(cam.eye, cam.look) + 90, 150, 0, 0)), to_look: R(cam.look) });
      }
      if (s === "orbit" && !Array.isArray(c.look)) patch.look = R(cam.look);
      if (s === "two" && !c.with) Object.assign(patch, { who: "link", with: people.length ? people[0].name : undefined });
      set(patch, "change the shot");
    };
    const rows = [];
    if (shot === "still") {
      rows.push(html`<div class="ct-row"><button type="button" class="ct-btn" data-act="use-view"
        onClick=${() => useView(["eye", "look"], "set the shot from the view")}>Use this view</button>
        <span class="ct-hint">Turn to "Look around", frame the shot, then click this.</span></div>`);
      rows.push(html`<${Spot} label="It looks at" name="look" value=${c.look} onPick=${() => choose("What it looks at", "look")}
        quick=${[]} />`);
    } else if (shot === "move") {
      rows.push(html`<div class="ct-row"><button type="button" class="ct-btn" data-act="use-view-start"
        onClick=${() => useView(["eye", "look"], "set where the move starts")}>Start from this view</button>
        <button type="button" class="ct-btn" data-act="use-view-end"
        onClick=${() => useView(["to_eye", "to_look"], "set where the move ends")}>End at this view</button></div>
        <p class="ct-hint">"Look around", frame the start, click "Start from this view"; frame the end, click "End at
        this view". Play to see the move.</p>`);
      rows.push(html`<${Tiles} label="How it moves" options=${EASES.map(([id, label, tip]) => ({ id, label, tip,
        art: "ct:move" }))} value=${c.ease || "smooth"} onPick=${(v) => set({ ease: v })} size=${30} />`);
    } else if (shot === "orbit") {
      rows.push(html`<${Spot} label="It circles round" name="look" value=${c.look}
        onPick=${() => choose("The spot it circles", "look")} quick=${[["Where Link starts", () => set({ look: R(film.cast.link.pos) })]]} />`);
      rows.push(html`<${WordSlider} name="distance" label="How far away" value=${c.distance ?? 300} min=${50} max=${2000}
        step=${10} ends=${["Near", "Far"]} words=${(v) => `${v}`} onChange=${(v) => set({ distance: v })} />`);
      rows.push(html`<${WordSlider} name="height" label="How high" value=${c.height ?? 120} min=${-200} max=${1200}
        step=${10} ends=${["Low", "High"]} words=${(v) => `${v}`} onChange=${(v) => set({ height: v })} />`);
      rows.push(html`<${WordSlider} name="from" label="Where it starts" value=${c.from ?? 0} min=${0} max=${359}
        ends=${["South", "Round again"]} words=${compass} onChange=${(v) => set({ from: v })} />`);
      rows.push(html`<${WordSlider} name="turn" label="How far round it goes" value=${c.turn ?? 90} min=${-360}
        max=${360} step=${5} ends=${["Back", "On"]} words=${(v) => `${v}\u00b0`} onChange=${(v) => set({ turn: v })} />`);
      rows.push(html`<${Tiles} label="How it moves" options=${EASES.map(([id, label, tip]) => ({ id, label, tip,
        art: "ct:orbit" }))} value=${c.ease || "smooth"} onPick=${(v) => set({ ease: v })} size=${30} />`);
    } else if (shot === "follow") {
      rows.push(html`<${WhoPick} label="Who it follows" value=${c.who} people=${people} onChange=${(v) => set({ who: v })} />`);
      rows.push(html`<${WordSlider} name="distance" label="How far behind" value=${c.distance ?? 200} min=${40}
        max=${1000} step=${10} ends=${["Close", "Far"]} words=${(v) => `${v}`} onChange=${(v) => set({ distance: v })} />`);
      rows.push(html`<${WordSlider} name="height" label="How high" value=${c.height ?? 80} min=${-100} max=${600}
        step=${10} ends=${["Low", "High"]} words=${(v) => `${v}`} onChange=${(v) => set({ height: v })} />`);
      rows.push(html`<${WordSlider} name="side" label="To the side" value=${c.side ?? 0} min=${-300} max=${300}
        step=${10} ends=${["Left", "Right"]} words=${(v) => (v ? `${Math.abs(v)} ${v < 0 ? "left" : "right"}` : "Behind")}
        onChange=${(v) => set({ side: v })} />`);
    } else if (shot === "face") {
      rows.push(html`<${WhoPick} label="Whose face" value=${c.who} people=${people} onChange=${(v) => set({ who: v })} />`);
      rows.push(html`<${WordSlider} name="distance" label="How close" value=${c.distance ?? 90} min=${30} max=${400}
        step=${5} ends=${["Very close", "Further"]} words=${(v) => `${v}`} onChange=${(v) => set({ distance: v })} />`);
      rows.push(html`<${WordSlider} name="height" label="From above or below" value=${c.height ?? 0} min=${-100}
        max=${150} step=${5} ends=${["Below", "Above"]} words=${(v) => (v ? `${v}` : "Level")}
        onChange=${(v) => set({ height: v })} />`);
    } else if (shot === "two") {
      rows.push(html`<${WhoPick} label="One" value=${c.who} people=${people} onChange=${(v) => set({ who: v })} name="who" />`);
      rows.push(html`<${WhoPick} label="And the other" value=${c.with} people=${people} onChange=${(v) => set({ with: v })}
        name="with" />`);
      rows.push(html`<${WordSlider} name="height" label="How high" value=${c.height ?? 60} min=${-100} max=${500}
        step=${10} ends=${["Low", "High"]} words=${(v) => `${v}`} onChange=${(v) => set({ height: v })} />`);
    }
    body = html`
      <${Tiles} label="The shot" options=${tiles(SHOTS, (id) => "ct:" + id)} value=${shot} onPick=${pickShot} size=${34} cls="small" />
      ${rows}
      <${Toggle} name="glide" art="ct:move" label="Glide in from the shot before (else a cut)" on=${!!c.glide}
        onChange=${(v) => set({ glide: v || undefined })} />
      <${WordSlider} name="zoom" label="Zoom" value=${c.zoom ?? FOV} min=${ZOOM[0]} max=${ZOOM[1]}
        ends=${["Narrow (zoomed in)", "Wide"]} words=${(v) => (v === FOV ? "Usual" : `${v}\u00b0`)}
        onChange=${(v) => set({ zoom: v === FOV ? undefined : v })} />`;
  } else if (kind === "words") {
    const text = c.text ? messageText(project, c.text) : "";
    const write = (t) => {
      if (!c.text) {
        store.batch("write the words", () => set({ text: writeMessage(cs.name, t) }));
      } else store.set(join("/text", c.text), typeof obj(project.text)[c.text] === "object" ?
        { ...project.text[c.text], text: t } : t, "write the words");
    };
    body = html`
      <${WhoPick} label="Who says it" value=${c.who === undefined ? null : c.who} people=${people} none
        onChange=${(v) => set({ who: v })} />
      <div class="ct-field ct-writer" data-field="text"><span>The words</span>
        <${BoxWriter} text=${text} onChange=${write} manifest=${manifest} name=${c.text || "words"} />
      </div>
      <label class="ct-field" data-field="message"><span>Or words written before</span>
        <select value=${c.text || ""} onChange=${(e) => set({ text: e.currentTarget.value || null }, "choose the words")}>
          <option value="">(new words)</option>
          ${Object.keys(obj(project.text)).map((k) => html`<option value=${k}>${pretty(k)}</option>`)}
        </select></label>
      <${Toggle} name="wait" art="ct:words" label="Wait at the clip's end until the player closes the box"
        on=${c.wait !== false} onChange=${(v) => set({ wait: v })} />
      <p class="ct-hint">${c.wait !== false ? "The film plays on while the words are up, and stops at this clip's end " +
        "until the player presses A." : "The box closes by itself at the clip's end, and the film plays on."}</p>`;
  } else if (kind === "actor") {
    const who = tr.who || "link";
    const me = film.cast[who] || film.cast.link;
    const look = lookOf(project, cs.scene, who);
    const does = DOES;
    const pickDo = (d) => {
      const patch = { do: d };
      if (d === "act" && !animOf(look, c.act)) {
        const first = animOf(look, look === "link" ? "wave" : "talk") || animsOf(look)[0];
        patch.act = first ? first.name : undefined;
        patch.seconds = first ? actSeconds(look, { act: first.name }) ?? 2 : 2;
      }
      if (d === "pose" && !arr(c.keys).length) Object.assign(patch, { keys: [{ at: 0, bends: {} }], seconds: 2 });
      if ((d === "walk" || d === "place") && !Array.isArray(c.to)) patch.to = R(offset(me.pos, me.yaw, 150, 0, 0));
      if (d === "face" && c.toward === undefined) patch.toward = who === "link" ? (people[0] ? people[0].name : [0, 0, 0]) : "link";
      if (d === "turn" && c.yaw === undefined) patch.yaw = Math.round((me.yaw + 180) % 360);
      set(patch, "change what they do");
    };
    const rows = [];
    if (c.do === "walk") {
      rows.push(html`<${Spot} label="Walks to" name="to" value=${c.to} onPick=${() => choose("Where they walk to", "to")} />`);
      rows.push(html`<${Toggle} name="run" art="ct:walk" label="Run" on=${!!c.run} onChange=${(v) => set({ run: v || undefined })} />`);
    } else if (c.do === "turn") {
      rows.push(html`<${WordSlider} name="yaw" label="Turns to face" value=${c.yaw ?? 0} min=${0} max=${359} step=${5}
        ends=${["South", "Round again"]} words=${compass} onChange=${(v) => set({ yaw: v })} />`);
    } else if (c.do === "face") {
      const spot = Array.isArray(c.toward);
      rows.push(html`<label class="ct-field" data-field="toward"><span>Faces</span>
        <select value=${spot ? "@spot" : c.toward || "link"} onChange=${(e) => {
          const v = e.currentTarget.value;
          set({ toward: v === "@spot" ? R(me.pos.map((n, i) => n + (i === 2 ? 100 : 0))) : v });
        }}>${[["link", "Link"], ...people.map((p) => [p.name, pretty(p.name)])].filter(([id]) => id !== who)
          .map(([id, w]) => html`<option value=${id}>${w}</option>`)}<option value="@spot">A spot</option></select></label>`);
      if (spot) rows.push(html`<${Spot} label="The spot" name="toward" value=${c.toward}
        onPick=${() => choose("The spot they face", "toward")} />`);
    } else if (c.do === "place") {
      rows.push(html`<${Spot} label="Put at" name="to" value=${c.to} onPick=${() => choose("Where they're put", "to")} />`);
      rows.push(html`<${WordSlider} name="yaw" label="Facing" value=${c.yaw ?? 0} min=${0} max=${359} step=${5}
        ends=${["South", "Round again"]} words=${compass} onChange=${(v) => set({ yaw: v })} />`);
      rows.push(html`<p class="ct-hint">A jump is sudden: put a fade out before it and a fade in after.</p>`);
    } else if (c.do === "act") {
      rows.push(html`<${ActPanel} key=${who} c=${c} look=${look} set=${set} />`);
    } else if (c.do === "pose") {
      // (the cutscene's keys in its other pose clips: a cutscene has KEYS_MAX at most)
      let used = 0;
      arr(cs.tracks).forEach((t, ti) => arr(t && t.clips).forEach((k, ki) => {
        if (t && t.kind === "actor" && k && k.do === "pose" && !(ti === sel.t && ki === sel.c)) used += arr(k.keys).length;
      }));
      rows.push(html`<${RigPanel} key=${`${sel.t}/${sel.c}`} c=${c} look=${look} set=${set} local=${time - at} len=${len}
        goTo=${(s) => setTime(at + s)} used=${used} fx=${fx} setFx=${setFx} become=${(m, times) => {
          // (its old effects go with it; the new one's come if they're wanted, or if it had its own)
          const had = effectsWith(cs, c);
          const next = moveClip(m, at, times || (m.loop === undefined ? 1 : Math.max(2, timesFor(m, len))));
          const bring = times ? !!had : fx;
          store.batch("make it a ready animation", () => {
            if (had) moveEffects(ptr, c, null);
            store.set(join(ptr, "tracks", sel.t, "clips", sel.c), next);
            if (bring) addEffects(ptr, m, at, times || timesFor(m, next.seconds));
          });
          sfx("place");
        }} />`);
    }
    body = html`
      <${Tiles} label="What they do" options=${does.map(([id, label, tip]) => ({ id, label, tip,
        art: id === "face" ? "ct:face-to" : "ct:" + id }))} value=${c.do} onPick=${pickDo} size=${34} cls="small" />
      ${rows}`;
  } else if (kind === "puppet") {
    const n = arr(c.pictures).length;
    body = html`
      <p class="ct-hint">A stop motion film of ${n} picture${n === 1 ? "" : "s"}, ${round1(puppetSeconds(c))}s long. Its
        pictures say how long it is.</p>
      <button type="button" class="ct-btn big" data-act="open-studio" onClick=${() => openStudio({ t: sel.t, c: sel.c })}>
        <${Art} name="ct:puppet" size=${26} />Open it in the puppet studio</button>
      <label class="ct-field" data-field="each"><span>Its pace</span>
        <select value=${eachOf(c)} onChange=${(e) => set({ each: Number(e.currentTarget.value) }, "change the film's pace")}>
          ${PACES.map(([f, w, tip]) => html`<option value=${f}>${w}: ${tip.split(":")[0].toLowerCase()}</option>`)}
          ${PACES.some(([f]) => f === eachOf(c)) ? null : html`<option value=${eachOf(c)}>${eachOf(c)} frames each</option>`}
        </select></label>`;
  } else if (kind === "screen") {
    const d = c.do || "fade_in";
    body = html`
      <${Tiles} label="What the screen does" options=${tiles(SCREENS, (id) => "ct:" + id)} value=${d}
        onPick=${(v) => set({ do: v, color: v === "flash" ? [255, 255, 255] : v === "shake" || v === "quake" ? undefined :
          c.color || [0, 0, 0], strength: v === "shake" || v === "quake" ? c.strength : undefined }, "change the screen")}
        size=${34} cls="small" />
      ${d === "shake" || d === "quake" ? html`<${WordSlider} name="strength" label="How strong" value=${c.strength ??
        (d === "shake" ? 10 : 4)} min=${1} max=${d === "shake" ? 60 : 20} ends=${["Gentle", "Violent"]}
        words=${(v) => `${v}`} onChange=${(v) => set({ strength: v })} />` :
        html`<${Swatches} value=${c.color} onChange=${(v) => set({ color: v }, "change the colour")} />`}
      ${d === "fade_out" ? html`<p class="ct-hint">The screen stays this colour until a fade in.</p>` : null}`;
  } else if (kind === "sound") {
    const d = c.do || "sound";
    body = html`
      <${Tiles} label="What it plays" options=${tiles(SOUND_DOES, (id) => id === "sound" ? "ct:sfx" : "ct:" + id)}
        value=${d} onPick=${(v) => set({ do: v, song: v === "music" ? c.song || "NA_BGM_FAIRY_FOUNTAIN" : undefined,
          sound: v === "sound" ? c.sound || SOUNDS[0][0] : undefined }, "change the sound")} size=${34} cls="small" />
      ${d === "music" ? html`<label class="ct-field" data-field="song"><span>The song</span>
        <${SongSelect} value=${c.song || "NA_BGM_FAIRY_FOUNTAIN"} none=${null} label="the song"
          onChange=${(song) => set({ song })} /></label>
        <p class="ct-hint">It fades in over the clip and keeps playing after the cutscene: add Silence to stop it.</p>` : null}
      ${d === "sound" ? html`<label class="ct-field" data-field="sound"><span>The sound</span>
        <select value=${c.sound || ""} onChange=${(e) => set({ sound: e.currentTarget.value })}>
          ${SOUNDS.map(([s, w]) => html`<option value=${s}>${w}</option>`)}</select></label>` : null}`;
  }

  return html`<div class="ct-panel" data-clip-panel=${kind}>
    <${EzSection} title=${`${KIND_WORDS[kind] || "Clip"}: ${clipLabel(project, kind, c)}`} name="clip"
      actions=${html`<button type="button" class="ct-btn ghost" onClick=${() => setSel(null)}>Done</button>`}>
      <div class="ct-when">
        <${Num} name="at" label="Starts at" value=${round1(at)} onChange=${(v) => set({ at: round1(v) }, "move a clip")} />
        ${kind === "puppet" ? null : html`<${Num} name="seconds" label="Lasts" value=${round1(len)} onChange=${(v) => set({ seconds: round1(v) }, "resize a clip")} />`}
        <button type="button" class="ct-btn ghost" title="Start it where the playhead is"
          onClick=${() => set({ at: round1(time) }, "move a clip")}>To the playhead (${timeWords(time)})</button>
      </div>
      ${body}
      <div class="ct-row ct-clip-acts">
        <button type="button" class="ct-btn ghost" onClick=${() => setTime(at)}>Go to its start</button>
        <button type="button" class="ct-btn ghost" data-act="copy" onClick=${() => {
          const ci = copyClip(ptr, sel.t, c, round1(at + len));
          setSel({ t: sel.t, c: ci });
          sfx("place");
        }}>Copy it after</button>
        <button type="button" class="ct-btn danger" data-act="delete" onClick=${() => {
          removeClip(ptr, sel.t, sel.c);
          setSel(null);
          sfx("erase");
        }}>Delete</button>
      </div>
    </${EzSection}>
  </div>`;
}

export { whoWords, word };
