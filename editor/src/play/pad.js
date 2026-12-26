// The controls' panel (README.md, "Test-play", "The controls"): the keys and the game pad's buttons for each of the
// N64's, chosen from a layout, taken from an emulator's own settings or given one by one: a button's picture or its name
// is clicked, and what's pressed next is its. While nothing's asked for, what's pressed lights its button on the picture,
// so a layout can be tried before playing. Kept as it's changed (input.js), for the game being played too.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { ROWS, useControls, usePad } from "./controls.js";
import { KEY_LAYOUTS, PAD_LAYOUTS, TITLE, bound, controls, fromMupen, gamePads, keepControls, keyName, nameOf, padMap,
         padName, padState, pressedOn, pushed, restOf, unbound } from "./input.js";

// ------------------------------------------------------------------------------------------------------------ its picture
// A pad with the N64's buttons where they lie, a drawing of our own. `held`: input.js's padState, lit
const C = { cup: [341, 75], cdown: [341, 121], cleft: [318, 98], cright: [364, 98] };
const PADDLE = { dup: "M85 90h16v18H85z", ddown: "M85 124h16v18H85z", dleft: "M67 108h18v16H67z", dright: "M101 108h18v16h-18z" };
const TURN = { cup: 0, cright: 90, cdown: 180, cleft: 270 };

function Picture({ held, asking, onPick }) {
  const on = held ? held.on : {};
  const it = (id, inner, label) => html`<g key=${id} class=${"pc-b pc-" + id + (on[id] ? " on" : "") + (asking === id ? " ask" : "")}
    data-pick=${id} role="button" tabindex="-1" aria-label=${label || TITLE[id]} onClick=${() => onPick(id)}>${inner}</g>`;
  const at = held || { x: 0, y: 0 };
  const way = (id, d) => it(id, html`<path d=${d} />`);
  return html`<svg class="pc-picture" viewBox="0 0 420 304" aria-label="The N64's buttons">
    ${it("l", html`<path d="M58 52 72 24q2-6 10-7l38-4q12-1 14 8l5 27z" /><text x="101" y="40">L</text>`)}
    ${it("r", html`<path d="M362 52 348 24q-2-6-10-7l-38-4q-12-1-14 8l-5 27z" /><text x="319" y="40">R</text>`)}
    <path class="pc-body" d="M92 46H328C372 46 398 78 402 124L412 214C416 246 398 264 380 264 360 264 350 250 344 228L328 174
      C318 168 286 172 262 180L248 264C245 286 230 296 210 296 190 296 175 286 172 264L158 180C134 172 102 168 92 174L76 228C70
      250 60 264 40 264 22 264 4 246 8 214L18 124C22 78 48 46 92 46Z" />
    ${Object.entries(PADDLE).map(([id, d]) => way(id, d))}<path class="pc-hub" d="M85 108h16v16H85z" />
    ${it("start", html`<circle cx="210" cy="96" r="14" /><text class="pc-under" x="210" y="126">Start</text>`)}
    <path class="pc-gate" d="M210 163 233 172 242 195 233 218 210 227 187 218 178 195 187 172Z" />
    ${[["up", "M196 166h28l-14 20z"], ["down", "M196 224h28l-14-20z"], ["left", "M181 181v28l20-14z"], ["right",
      "M239 181v28l-20-14z"]].map(([id, d]) => way(id, d))}
    <circle class=${"pc-knob" + (at.x || at.y ? " on" : "")} cx=${210 + at.x * 0.17} cy=${195 - at.y * 0.17} r="15" />
    ${it("b", html`<circle cx="272" cy="112" r="17" /><text x="272" y="118">B</text>`)}
    ${it("a", html`<circle cx="296" cy="146" r="18" /><text x="296" y="152">A</text>`)}
    ${Object.entries(C).map(([id, [x, y]]) => it(id, html`<circle cx=${x} cy=${y} r="13" /><path class="pc-arrow"
      transform=${`rotate(${TURN[id]} ${x} ${y})`} d=${`M${x - 6} ${y + 3}h12l-6-9z`} />`))}
    ${it("z", html`<path d="M246 238h46q8 0 8 8v14q0 8-8 8h-50z" /><text x="272" y="259">Z</text>`)}
  </svg>`;
}

// ------------------------------------------------------------------------------------------------------------- the panel
const ORDER = ["up", "down", "left", "right", "a", "b", "z", "r", "l", "start", "cup", "cdown", "cleft", "cright", "dup",
               "ddown", "dleft", "dright"];
const ASK = { up: "Push the stick up", down: "Push the stick down", left: "Push the stick left", right: "Push the stick right",
              dup: "Press up on the direction pad", ddown: "Press down on the direction pad",
              dleft: "Press left on the direction pad", dright: "Press right on the direction pad" };
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);

// `btn`: the page's own classes for a button, its first choice and a link
export function ControlsPanel({ btn = "ez-btn", go = "ez-primary", link = "ez-link", start = null }) {
  const k = useControls();
  const pad = usePad();
  const [tab, setTab] = useState(start || (pad ? "pad" : "keys"));
  // What's asked for: {id, index: which of its inputs, or null: one more; turn: in the set-up's order}, or null. The
  // listeners below read the ref: a key can come before the panel is drawn again
  const [ask, askAgain] = useState(null);
  const asked = useRef(null);
  const setAsk = (a) => {
    asked.current = a;
    askAgain(a);
  };
  const [said, setSaid] = useState(null);  // {text, bad}
  const [held, setHeld] = useState(null);
  const [theirs, setTheirs] = useState(false);  // (where Rosalie's Mupen GUI keeps its settings, said)
  const file = useRef(null);
  const down = useRef(new Set());
  const given = useRef(null);  // (the key just given: let go of, it's no click of the button that asked for it)
  const keys = tab === "keys";
  const its = keys ? k.keys : pad ? padMap(pad, k) : null;
  const words = (x) => (keys ? keyName(x) : padName(x, pad));

  const keep = (layout, map) => (keys ? keepControls({ keys: { layout, map } }) :
    keepControls({ pads: { ...k.pads, [pad.id]: { layout, map } } }));
  const give = (id, input, index) => {
    const now = keys ? controls().keys : padMap(pad);
    const { map, from, swapped } = bound(now.map, id, input, index);
    keep("own", map);
    setSaid(!from ? null : { text: swapped ? `${words(input)} is ${TITLE[id]} now, and ${words(swapped)} is ${TITLE[from]}.` :
      `${words(input)} is ${TITLE[id]} now. ${TITLE[from]} ${map[from].length ? "has its other one still." :
      "has none: give it one."}` });
    sfx("put");
  };
  const asking = (id, index, turn = null) => {
    setSaid(null);
    setAsk(ask && ask.id === id && ask.index === index && turn === null ? null : { id, index, turn });
  };
  const next = (turn) => (turn !== null && turn + 1 < ORDER.length ? { id: ORDER[turn + 1], index: null, turn: turn + 1 } : null);

  // The keys: the one asked for, or those held, lit on the picture
  useEffect(() => {
    const press = (e) => {
      if (e.target.closest && e.target.closest("input, select, textarea")) return;
      const a = asked.current;
      if (a && keys) {
        e.preventDefault();
        e.stopImmediatePropagation();
        if (e.type !== "keydown" || e.repeat) return;
        if (e.code !== "Escape" && e.code) give(a.id, e.code, a.index);
        given.current = e.code;
        setAsk(null);
        return;
      }
      if (e.type === "keyup" && given.current === e.code) {
        given.current = null;
        e.preventDefault();
        return;
      }
      if (a && e.type === "keydown" && e.code === "Escape") {
        e.stopImmediatePropagation();
        setAsk(null);
        return;
      }
      if (e.type === "keydown") down.current.add(e.code);
      else down.current.delete(e.code);
      if (keys && Object.values(controls().keys.map).some((l) => l.includes(e.code)) && !["Enter", "Space", "Tab"].includes(e.code)) {
        e.preventDefault();
      }
      setHeld(padState(down.current));
    };
    const off = () => {
      down.current.clear();
      setHeld(null);
    };
    for (const t of ["keydown", "keyup"]) window.addEventListener(t, press, true);
    window.addEventListener("blur", off);
    return () => {
      for (const t of ["keydown", "keyup"]) window.removeEventListener(t, press, true);
      window.removeEventListener("blur", off);
    };
  }, [tab, pad && pad.id]);

  // The pad: each frame, the button asked for once one is pressed (and let go, before the next is asked for), or those held
  useEffect(() => {
    if (!pad) return undefined;
    let live = true, at = null, rest = null, got = null;
    const look = () => {
      if (!live) return;
      requestAnimationFrame(look);
      const p = gamePads().find((x) => x.id === pad.id), a = asked.current;
      if (!p) return;
      if (a !== at) [at, rest, got] = [a, null, null];
      if (!a || keys) {
        const s = padState(down.current);
        setHeld((was) => (same(was, s) ? was : s));
      } else if (got) {
        if (pushed(p, got) >= 0.3) return;
        const to = next(a.turn);
        setAsk(to);
        if (!to && a.turn !== null) setSaid({ text: "That's all of them. Try them: each lights up on the picture." });
      } else if (!rest) rest = restOf(p);
      else {
        got = pressedOn(p, rest);
        if (got) give(a.id, got, a.index);
      }
    };
    requestAnimationFrame(look);
    return () => {
      live = false;
    };
  }, [tab, pad && pad.id]);

  const choose = (layout, map) => {
    setAsk(null);
    setSaid(null);
    sfx("pick");
    keep(layout, map);
  };
  const setUp = () => {
    keep("own", {});
    setSaid(null);
    setAsk({ id: ORDER[0], index: null, turn: 0 });
    sfx("pick");
  };
  const readFile = async (f) => {
    if (!f) return;
    const got = f.size < 4e6 ? fromMupen(await f.text()) : { error: "That isn't Rosalie's Mupen GUI's settings file" };
    if (got.error) {
      setSaid({ text: got.error + ".", bad: true });
      sfx("hint");
      return;
    }
    // (its keys are the keys, its pad's buttons any pad's that has none of its own; each stays a layout to come back to)
    keepControls({ emulator: got, ...(got.keys ? { keys: { layout: "emulator", map: { ...EXTRAS(), ...got.keys } } } : {}),
                   ...(got.pad || got.raw ? { pads: {}, dead: got.dead, reach: got.reach } : {}) });
    setTheirs(false);
    if (!got.keys) setTab("pad");
    else if (!got.pad && !got.raw) setTab("keys");
    setSaid({ text: `These are your controls from ${got.name} now: ${[got.keys && "its keys", (got.pad || got.raw) &&
      `its pad's buttons${got.device ? ` (${got.device})` : ""}`].filter(Boolean).join(" and ")}.` });
    sfx("done");
  };

  const Read = ({ again }) => html`<div class=${"pc-emulator" + (again ? " again" : "")}>
    ${again ? null : html`<p>Choose its settings file, <code>mupen64plus.cfg</code>. It's in the <code>Config</code> folder
      beside the emulator, or in <code>%APPDATA%\\RMG\\Config</code>. Dropping it here works too.</p>`}
    <button type="button" class=${again ? link : btn} id="pc-read" onClick=${() => file.current.click()}>${again ?
      "Read its settings file again" : "Choose the file"}</button>
  </div>`;
  const layouts = keys ? KEY_LAYOUTS : PAD_LAYOUTS;
  const emu = k.emulator && (keys ? k.emulator.keys : pad && (pad.mapping === "standard" ? k.emulator.pad : k.emulator.raw));
  const Layout = (id, title, about, map) => html`<button type="button" class=${"pc-layout" + (its.layout === id ? " on" : "")} key=${id}
    data-layout=${id} aria-pressed=${its.layout === id} onClick=${() => choose(id, map)}><b>${title}</b><span>${about}</span></button>`;
  return html`<div class="pc" data-tab=${tab} data-asking=${ask ? ask.id : null}
    onDragOver=${(e) => e.preventDefault()} onDrop=${(e) => {
      e.preventDefault();
      e.stopPropagation();
      readFile(e.dataTransfer.files[0]);
    }}>
    <input type="file" id="pc-file" ref=${file} hidden accept=".cfg,.ini,.txt" onChange=${(e) => {
      readFile(e.currentTarget.files[0]);
      e.currentTarget.value = "";
    }} />
    <div class="pc-tabs" role="tablist">${[["keys", "Keyboard", "play:keyboard"], ["pad", "Game pad", "play:gamepad"]].map(([t, label, art]) =>
      html`<button type="button" role="tab" key=${t} data-controls=${t} aria-selected=${tab === t} class=${tab === t ? "on" : ""}
        onClick=${() => {
          setTab(t);
          setAsk(null);
          setSaid(null);
        }}><${Art} name=${art} size=${24} />${label}</button>`)}</div>
    ${!its ? html`<div class="pc-none"><${Art} name="play:gamepad" size=${84} /><p><b>Plug in a game pad, and press a button on it.</b>
      An Xbox, PlayStation or Nintendo pad is ready as it is. An N64 pad on an adapter works too: you press its buttons once, and
      it's kept.</p></div>` : html`<div class="pc-main">
      <div class="pc-left">
        <${Picture} held=${ask ? null : held} asking=${ask && ask.id} onPick=${(id) => asking(id, 0)} />
        <p class=${"pc-say" + (said && said.bad ? " bad" : "")} role=${said && said.bad ? "alert" : "status"}>${ask ? html`<b>${keys ?
          `Press a key for ${TITLE[ask.id]}` : ASK[ask.id] || `Press ${TITLE[ask.id]}`}</b>${ask.turn !== null ? html`<button
          type="button" class=${link} data-skip onClick=${() => setAsk(next(ask.turn))}>It has none: skip it</button>` : null}<button
          type="button" class=${link} data-cancel onClick=${() => setAsk(null)}>${ask.turn !== null ? "Stop here" :
          "Leave it"}</button>` : said ? said.text : keys ? "Press a key to see its button light up. To change one, click it, then press the key you want." :
          `${nameOf(pad)}: press anything on it to see its button light up. To change one, click it here, then press it on your pad.`}</p>
        <div class="pc-layouts">${Object.entries(layouts).map(([id, l]) => Layout(id, l.title, l.about, l.map))}${emu ?
          Layout("emulator", k.emulator.name, "Your own, from its settings", keys ? { ...EXTRAS(), ...emu } : emu) :
          html`<button type="button" class=${"pc-layout" + (theirs ? " open" : "")} data-layout="read" aria-expanded=${theirs}
          onClick=${() => setTheirs(!theirs)}><b>Rosalie's Mupen GUI</b><span>Use your own from it</span></button>`}</div>
        ${theirs || emu ? html`<${Read} again=${!!emu} />` : null}
        ${keys ? null : html`<div class="pc-stick">
          <button type="button" class=${btn} id="pc-set-up" onClick=${setUp}>Press each button in turn</button>
          <label>Ignore small moves of the stick<input type="range" min="0" max="50" value=${k.dead} data-set="dead"
            onInput=${(e) => keepControls({ dead: +e.currentTarget.value })} /><output>${k.dead}%</output></label>
          <label>How far the stick reaches<input type="range" min="50" max="150" step="5" value=${k.reach} data-set="reach"
            onInput=${(e) => keepControls({ reach: +e.currentTarget.value })} /><output>${k.reach}%</output></label>
        </div>`}
      </div>
      <div class="pc-list">${ROWS.map((r) => html`<div class="pc-row" key=${r.what}>
        <span class="pc-what"><b>${r.what}</b>${r.button || r.note ? html`<small>${[r.button, r.note].filter(Boolean).join(", ")}</small>` :
          null}</span>
        <span class="pc-has">${r.ids.map((id) => html`<span class="pc-of" key=${id} data-of=${id}>${(its.map[id] && its.map[id].length ?
          its.map[id] : [null]).map((x, i) => html`<span class="pc-one" key=${i}><button type="button"
          class=${"pc-key" + (x ? "" : " none") + (ask && ask.id === id && ask.index === i ? " ask" : "")} data-bind=${id} data-index=${i}
          title=${`${TITLE[id]}: click, then press what you want`} onClick=${() => asking(id, i)}>${x ? words(x) : "none"}</button>${
          x && its.map[id].length > 1 ? html`<button type="button" class="pc-x" aria-label=${`Take ${words(x)} off ${TITLE[id]}`}
          onClick=${() => keep("own", unbound(its.map, id, i))}>×</button>` : null}</span>`)}</span>`)}${r.ids.length === 1 &&
          (its.map[r.ids[0]] || []).length ? html`<button type="button" class="pc-more" data-add=${r.ids[0]}
          title=${`Another ${keys ? "key" : "button"} for ${TITLE[r.ids[0]]}`} aria-label=${`Another for ${TITLE[r.ids[0]]}`}
          onClick=${() => asking(r.ids[0], null)}>+</button>` : null}</span>
      </div>`)}</div>
    </div>`}
  </div>`;
}

// What the emulator has no word for: the maker's own of those stay
const EXTRAS = () => Object.fromEntries(["soft", "fast", "keep", "again"].map((id) => [id, KEY_LAYOUTS.n64.map[id]]));
