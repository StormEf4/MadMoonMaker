// The puppet studio (README.md, "Puppets"): stop motion made the way it's made with dolls on a table. Link and the
// people stand on the set as dolls; a maker takes one by a hand, a foot, its head or its body and moves it a little,
// presses Snap, and moves it a little again. Every picture is a frame on the strip below; the ghost of the picture
// before shows how far each doll has come, and Play runs them. The picture that's up is always the one being changed,
// kept as it's made (nothing to save, Ctrl+Z undoes anything): Snap keeps it and puts a copy after it to go on from.
// Beside the set, its helpers: ready poses, a move acted out over a few pictures, steps to a spot, the pictures between
// two filled in, and every joint's sliders.
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { sfx } from "../ui/sfx.js";
import { Art } from "../ui/art.js";
import { EzSection, undoToast } from "../people/easy-ui.js";
import { FPS, addClip, addEffects, arr, clipAt, ensureTrack, filmAt, lookOf, newClip, obj, peopleOf, whoWords } from "./model.js";
import { DOLLS_MAX, HANDLES, HOLD_MAX, PACES, actedOut, bendsOf, dollOf, drawPicture, eachOf, filmOf, frameOf, holdOf,
         inBetweens, mirrorBends, pictureAt, sameDoll, stepsTo, turnsOf, writeDoll } from "./puppet.js";
import { JOINTS, MISSING, POSES, bendOf } from "./rig.js";
import { MovePicker } from "./movepick.js";
import { keysOf } from "./moves.js";
import { BendSlider } from "./rigpanel.js";
import { PuppetStage, VIEWS } from "./puppetstage.js";

const PICTURES_MAX = 1200;
let clipboard = null;  // a pose copied (its bends and lift)
const seconds = (s) => `${Math.round(s * 10) / 10}s`;
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;

// Every stop motion film of a cutscene: [{t, c, clip}], from the first to play
export function filmsOf(cs) {
  const out = [];
  arr(cs.tracks).forEach((tr, t) => {
    if (tr && tr.kind === "puppet") arr(tr.clips).forEach((clip, c) => clip && out.push({ t, c, clip }));
  });
  return out.sort((a, b) => clipAt(a.clip) - clipAt(b.clip));
}

// A new film at `at`: its track (made if there's none), its first picture everyone standing where they are then
export function newFilm(ptr, project, cs, at) {
  return store.batch("start a stop motion film", () => {
    const t = ensureTrack(ptr, "puppet");
    return { t, c: addClip(ptr, t, newClip(project, cs, "puppet", at)) };
  });
}

// ------------------------------------------------------------------------------------------------- the strip

// One picture's little drawing, drawn again only when its dolls (or the strip's framing) change
function Thumb({ dolls, frame, way, looks }) {
  const ref = useRef(null);
  const key = frame.map((n) => Math.round(n)).join() + way;
  useEffect(() => {
    const el = ref.current;
    const css = getComputedStyle(el);
    const c = (v) => css.getPropertyValue(v).trim();
    drawPicture(el, dolls, frame, way, looks, { link: c("--pp-link"), other: c("--pp-other"), line: c("--pp-line"),
                                                floor: c("--pp-floor") });
  }, [dolls, key]);
  return html`<canvas ref=${ref} width="176" height="120" aria-hidden="true" />`;
}

function Strip({ film, clip, n, who, looks, go, playing }) {
  const box = useRef(null);
  const first = film.pictures[0] || {};
  const lead = first[who] || Object.values(first)[0];
  const way = lead ? Math.round(lead.yaw) + 35 : 0;
  const frame = frameOf(film, way, looks, who);
  useEffect(() => {
    const el = box.current && box.current.querySelector(`[data-picture="${n}"]`);
    if (!el) return;
    const b = box.current;
    if (el.offsetLeft < b.scrollLeft + 20) b.scrollLeft = Math.max(0, el.offsetLeft - 60);
    else if (el.offsetLeft + el.offsetWidth > b.scrollLeft + b.clientWidth - 20) {
      b.scrollLeft = el.offsetLeft + el.offsetWidth - b.clientWidth + 60;
    }
  }, [n, film.pictures.length]);
  return html`<div class="pp-strip" ref=${box} role="listbox" aria-label="The film's pictures" data-pictures=${
      film.pictures.length}>
    ${film.pictures.map((dolls, i) => html`<button type="button" role="option" key=${i} data-picture=${i}
      aria-selected=${i === n} class=${"pp-frame" + (i === n ? " on" : "") + (playing ? " playing" : "")}
      title=${`Picture ${i + 1}, ${seconds(film.starts[i])} in: click to go to it`} onClick=${() => go(i)}>
      <${Thumb} dolls=${dolls} frame=${frame} way=${way} looks=${looks} />
      <span class="pp-frame-n">${i + 1}</span>
      ${holdOf(arr(clip.pictures)[i]) > 1 ? html`<span class="pp-frame-hold">\u00d7${holdOf(clip.pictures[i])}</span>` :
        null}
    </button>`)}
  </div>`;
}

// ------------------------------------------------------------------------------------------------- the studio

/**
 * A cutscene's puppet studio: `ptr` its pointer, `at` the playhead's time (where a new film starts), `film` the film
 * open ({t, c}) or null, `setFilm`, `close(time)` back to the timeline, `fx` and `setFx` whether an epic move brings its
 * flashes, shakes and sounds
 */
export function PuppetStudio({ ptr, cs, project, si, at, film: open, setFilm, close, fx, setFx }) {
  const films = filmsOf(cs);
  const on = films.find((f) => open && f.t === open.t && f.c === open.c) || films[0] || null;
  const clip = on ? on.clip : null;
  const cptr = on ? join(ptr, "tracks", on.t, "clips", on.c) : null;
  const film = filmOf(clip);
  const count = film.pictures.length;
  const [at_n, setN] = useState(0);
  const [playing, setPlaying] = useState(null);  // the picture up as it plays, or null
  const [loop, setLoop] = useState(true);
  const [ghost, setGhost] = useState(true);
  const [plant, setPlant] = useState(true);
  const [who, setWho] = useState("link");
  const [joint, setJoint] = useState("right_shoulder");
  const [live, setLive] = useState(null);     // a doll as a slider moves it
  const [picking, setPicking] = useState(null);  // {words, fn}: a spot wanted
  const [through, setThrough] = useState(false);
  const [fill, setFill] = useState(3);
  const [flash, setFlash] = useState(0);      // counts the snaps: the set blinks
  const stage = useRef(null);
  const root = useRef(null);

  const people = peopleOf(project, cs.scene);
  const n = Math.max(0, Math.min(count - 1, at_n));
  const up = playing !== null ? Math.min(playing, count - 1) : n;
  const looks = { link: "link" };
  for (const p of people) looks[p.name] = p.look;
  const names = Object.keys(film.pictures[n] || {}).filter((k) => looks[k]);
  const picked = names.includes(who) ? who : names[0];
  const withLooks = (dolls) => Object.fromEntries(Object.entries(dolls || {}).filter(([k]) => looks[k])
    .map(([k, d]) => [k, { ...d, look: looks[k] }]));
  const dolls = withLooks(film.pictures[up]);
  if (live && playing === null && dolls[picked]) dolls[picked] = { ...live, look: looks[picked] };
  const doll = dolls[picked];
  const each = eachOf(clip);

  // Its pictures written back, one step of the undo each time
  const writeAll = (list, label) => store.batch(label, () => store.set(join(cptr, "pictures"), list));
  const written = (all) => Object.fromEntries(Object.entries(all).map(([k, d]) => [k, writeDoll(d)]));
  const picture = (i, all, hold) => ({ ...(hold > 1 ? { hold } : {}), dolls: written(all) });
  const now = () => arr(obj(store.get(cptr)).pictures);
  // Doll(s) of the picture that's up changed. A later picture that left one out (a hand-written project's) keeps how
  // it was: it stood as this one had it
  const change = (patch, label) => {
    const list = now().slice();
    const after = list[n + 1] && film.pictures[n + 1];
    list[n] = picture(n, { ...film.pictures[n], ...patch }, holdOf(list[n]));
    if (after && Object.keys(patch).some((k) => after[k] && !obj(list[n + 1].dolls)[k])) {
      list[n + 1] = picture(n + 1, after, holdOf(list[n + 1]));
    }
    setLive(null);
    writeAll(list, label);
  };
  const changeDoll = (patch, label) => {
    if (doll) change({ [picked]: { ...dollOf(film.pictures[n][picked]), ...patch } }, label);
  };
  const room = PICTURES_MAX - count;
  // Pictures put after the one that's up (each every doll's stance), the last of them up
  const addAfter = (many, label) => {
    const list = now().slice();
    const add = many.slice(0, room).map((all) => picture(0, all, 1));
    if (!add.length) return;
    list.splice(n + 1, 0, ...add);
    writeAll(list, label);
    setN(n + add.length);
  };
  const go = (i) => {
    setPlaying(null);
    setLive(null);
    setN(Math.max(0, Math.min(count - 1, i)));
  };
  const snap = () => {
    if (!clip || room <= 0) return;
    if (playing !== null) {
      go(up);
      return;
    }
    addAfter([film.pictures[n]], "snap a picture");
    setFlash(flash + 1);
    sfx("snap");
  };
  const remove = () => {
    if (count < 2) return;
    // (the next one is written whole: it may have left out a doll this one had)
    const list = now().slice();
    if (list[n + 1]) list[n + 1] = picture(n + 1, film.pictures[n + 1], holdOf(list[n + 1]));
    list.splice(n, 1);
    writeAll(list, "delete a picture");
    setN(Math.max(0, n === count - 1 ? n - 1 : n));
    sfx("erase");
  };
  const swap = (dir) => {
    const j = n + dir;
    if (j < 0 || j >= count) return;
    const list = now().map((pic, i) => picture(i, film.pictures[i], holdOf(pic)));
    [list[n], list[j]] = [list[j], list[n]];
    writeAll(list, "move a picture");
    setN(j);
    sfx("place");
  };
  const hold = (d) => {
    const list = now().slice();
    const h = Math.max(1, Math.min(HOLD_MAX, holdOf(list[n]) + d));
    const { hold: _, ...rest } = obj(list[n]);
    list[n] = h > 1 ? { hold: h, ...rest } : rest;
    writeAll(list, "hold a picture");
    sfx("pick");
  };

  // Playing: at the game's own speed, from the picture that's up (or from the start, at the end)
  useEffect(() => {
    if (playing === null) return undefined;
    let raf = 0;
    const from = film.starts[n >= count - 1 ? 0 : n] || 0;
    const t0 = performance.now();
    const tick = (t) => {
      let s = from + (t - t0) / 1000;
      if (s >= film.seconds) {
        if (!loop) {
          setPlaying(null);
          return;
        }
        s %= film.seconds;
      }
      setPlaying(pictureAt(clip, Math.floor(s * FPS) / FPS));
      raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [playing !== null, clip, loop]);
  const play = () => {
    setLive(null);
    setPicking(null);
    setPlaying(playing === null ? (n >= count - 1 ? 0 : n) : null);
  };

  const keys = useRef(null);
  keys.current = (e) => {
    if (!clip || e.ctrlKey || e.metaKey || e.altKey) return;
    if (e.target.closest && e.target.closest("input, textarea, select, [contenteditable]")) return;
    const button = e.target.closest && e.target.closest("button:not([data-handle]):not([data-picture])");
    const act = { s: snap, Enter: button ? null : snap, " ": button ? null : play, ArrowLeft: () => go(n - 1),
                  ArrowRight: () => go(n + 1), Home: () => go(0), End: () => go(count - 1), Delete: remove,
                  Backspace: remove, g: () => setGhost(!ghost) }[e.key.length === 1 ? e.key.toLowerCase() : e.key];
    if (!act) return;
    e.preventDefault();
    act();
  };
  useEffect(() => {
    const key = (e) => root.current && document.contains(root.current) && keys.current(e);
    window.addEventListener("keydown", key);
    return () => window.removeEventListener("keydown", key);
  }, []);

  const begin = () => {
    setFilm(newFilm(ptr, project, cs, at));
    setN(0);
    sfx("open");
  };
  if (!clip) {
    return html`<div class="pp-start" ref=${root} data-studio="empty"><${Art} name="ct:puppet" size=${96} />
      <h2>Make a stop motion film</h2>
      <p>${people.length ? "Link and the people of this room" : "Link"} will stand on the set like dolls. Move one a
        little, press Snap, move it a little more, and press Snap again. Play shows them come to life.</p>
      <button type="button" class="ct-btn big" data-act="begin" onClick=${begin}><${Art} name="ct:puppet" size=${26} />
        Set up the dolls</button>
      <p class="ct-hint">The film starts at the playhead, ${seconds(at)} into the cutscene.</p></div>`;
  }

  const before = ghost && playing === null && n > 0 ? withLooks(film.pictures[n - 1]) : null;
  const ghosts = before && Object.fromEntries(Object.entries(before).filter(([k, d]) => dolls[k] &&
    !sameDoll(d, dolls[k])));
  const camera = through ? filmAt(project, cs, clipAt(clip) + (film.starts[up] || 0)).camera : null;
  const missing = MISSING[looks[picked]] || [];
  const bends = doll ? doll.bends : {};
  const words = JOINTS.find((j) => j[0] === joint);
  const inFilm = (name) => names.includes(name);
  const crowd = names.filter((k) => k !== "link").length;

  // Someone put on the set, or taken off it, in every picture
  const toggleDoll = (name) => {
    const taking = inFilm(name);
    if (taking && names.length < 2) return;
    let stands = null;
    if (!taking) {
      const c = filmAt(project, cs, Math.max(0, clipAt(clip) - 1 / FPS)).cast[name];
      if (!c) return;
      stands = { pos: c.pos, yaw: c.yaw, lift: 0, bends: {} };
    }
    writeAll(now().map((pic, i) => {
      const all = { ...film.pictures[i] };
      if (taking) delete all[name];
      else all[name] = stands;
      return picture(i, all, holdOf(pic));
    }), taking ? "take a doll off the set" : "put a doll on the set");
    setWho(taking ? "link" : name);
    sfx(taking ? "erase" : "place");
  };
  const actOut = (m) => {
    const made = actedOut(dollOf(film.pictures[n][picked]), keysOf(m), each);
    const from = clipAt(clip) + (n + 1 < count ? film.starts[n + 1] : film.seconds);
    store.batch("act out a move", () => {
      addAfter(made.map((d) => ({ ...film.pictures[n], [picked]: d })), "act out a move");
      if (fx && m.fx) addEffects(ptr, m, from);
    });
    sfx("done");
    undoToast(`${m.words}: ${plural(Math.min(room, made.length), "picture")} added.`);
  };
  const walkTo = (run) => {
    go(n);
    setPicking({ words: `Where ${whoWords(picked)} ${run ? "runs" : "walks"} to`, fn: (spot) => {
      const made = stepsTo(dollOf(film.pictures[n][picked]), looks[picked], spot, each, run);
      if (!made.length) return;
      addAfter(made.map((d) => ({ ...film.pictures[n], [picked]: d })), "walk a doll");
      sfx("done");
      undoToast(`${run ? "Running" : "Walking"} there: ${plural(made.length, "picture")} added.`);
    } });
  };
  const fillGap = () => {
    if (n >= count - 1) return;
    addAfter(inBetweens(film.pictures[n], film.pictures[n + 1], fill), "fill in pictures");
    sfx("done");
    undoToast(`${plural(fill, "picture")} filled in.`);
  };

  // (a button clicked with the mouse lets go of the keys: Space after Snap plays, and doesn't snap again)
  return html`<div class="pp-studio" ref=${root} data-studio="open" data-n=${n} data-count=${count}
      onClick=${(e) => {
        const b = e.detail > 0 && e.target.closest && e.target.closest("button");
        if (b) b.blur();
      }}>
    <div class="pp-main">
      <div class="pp-set">
        <${PuppetStage} key=${cs.scene} si=${si} dolls=${dolls} ghosts=${ghosts} picked=${picked} camera=${camera}
          busy=${playing !== null} plant=${plant && looks[picked] !== "model"} picking=${picking ? picking.words : null} stageRef=${stage}
          onSpot=${(pos) => {
            const p = picking;
            setPicking(null);
            if (p && pos) p.fn(pos);
          }}
          onPick=${(w) => {
            setWho(w);
            setLive(null);
            sfx("pick");
          }}
          onTouch=${(id) => {
            const h = HANDLES.find((k) => k[0] === id);
            if (h) setJoint(h[3]);
          }}
          onDoll=${(w, d, id) => {
            change({ [w]: d }, `move ${whoWords(w)}`);
            const h = HANDLES.find((k) => k[0] === id);
            if (h) setJoint(h[3]);
          }} />
        ${flash ? html`<i class="pp-blink" key=${flash} aria-hidden="true" />` : null}
        <div class="ct-stage-tools pp-views">
          ${VIEWS.map(([id, w, way, all]) => html`<button type="button" key=${id} class="ct-chip" data-look=${id}
            disabled=${through} onClick=${() => stage.current.look(way, all)}>${w}</button>`)}
          <button type="button" class=${"ct-chip" + (through ? " on" : "")} aria-pressed=${through} data-look="film"
            title="See it as the player will, through the cutscene's own camera"
            onClick=${() => {
              setThrough(!through);
              if (through) requestAnimationFrame(() => stage.current && stage.current.look(20));
            }}>Film's camera</button>
        </div>
        <div class="pp-hint">${playing !== null ? `Picture ${up + 1} of ${count}` : picking ? "" :
          looks[picked] === "model" ? `${whoWords(picked)} is one of the game's models: slide, turn or lift it. Then press Snap.` :
          `Drag a dot on ${whoWords(picked)} to move that part. Then press Snap.`}</div>
      </div>
      <aside class="ct-side pp-side">
        <${EzSection} title="The dolls" name="dolls" help="Click one here or on the set to take hold of it.">
          <div class="pp-dolls">
            ${["link", ...people.map((p) => p.name)].map((name) => html`<span key=${name} class=${"pp-doll" +
              (name === picked ? " on" : "") + (inFilm(name) ? "" : " off")}>
              <button type="button" class="pp-doll-name" data-doll=${name} aria-pressed=${name === picked}
                disabled=${!inFilm(name) && crowd >= DOLLS_MAX}
                title=${inFilm(name) ? `Take hold of ${whoWords(name)}` : crowd >= DOLLS_MAX ?
                  `The game moves ${DOLLS_MAX} people at most` : `Put ${whoWords(name)} on the set`}
                onClick=${() => {
                  if (!inFilm(name)) toggleDoll(name);
                  else {
                    setWho(name);
                    if (name !== picked && !through) stage.current.look(20, false, name);
                  }
                }}><${Art} name=${name === "link" ? "ct:link" : "ct:person"} size=${22} />${whoWords(name)}${inFilm(name) ?
                  "" : " (add)"}</button>
              ${inFilm(name) && names.length > 1 ? html`<button type="button" class="ct-ib" data-doll-off=${name}
                title=${`Take ${whoWords(name)} off the set, in every picture`}
                onClick=${() => toggleDoll(name)}>\u2715</button>` : null}</span>`)}
          </div>
          <button type="button" class=${"ct-chip" + (plant ? " on" : "")} aria-pressed=${plant} data-act="plant"
            title="Pull the body down and the knees bend; turn it off to move the legs with the body"
            onClick=${() => setPlant(!plant)}>Feet stay on the floor</button>
        </${EzSection}>
        <${EzSection} title="Ready poses" name="poses" help=${`Stand ${whoWords(picked)} in one, then change it.`}>
          <div class="ct-rig-tiles">${POSES.map(([id, w, b]) => html`<button type="button" class="ct-chip" key=${id}
            data-pose=${id} onClick=${() => {
              changeDoll({ bends: b }, "put a ready pose");
              sfx("place");
            }}>${w}</button>`)}</div>
          <div class="ct-row">
            <button type="button" class="ct-btn ghost" data-act="straight" onClick=${() => {
              changeDoll({ bends: {}, lift: 0 }, "stand a doll straight");
              sfx("place");
            }}>Stand straight</button>
            <button type="button" class="ct-btn ghost" data-act="mirror" onClick=${() => {
              changeDoll({ bends: mirrorBends(bends) }, "mirror a doll");
              sfx("place");
            }}>Mirror</button>
            <button type="button" class="ct-btn ghost" data-act="copy-pose" onClick=${() => {
              clipboard = { bends, lift: doll.lift };
              setFill(fill);
              sfx("pick");
            }}>Copy pose</button>
            <button type="button" class="ct-btn ghost" data-act="paste-pose" onClick=${() => {
              if (!clipboard) return;
              changeDoll(clipboard, "paste a pose");
              sfx("place");
            }}>Paste pose</button>
            <button type="button" class="ct-btn ghost" data-act="as-before" disabled=${n < 1 || !film.pictures[n - 1][picked]}
              onClick=${() => {
                changeDoll(film.pictures[n - 1][picked], "put a doll back");
                sfx("undo");
              }}>Back to the last picture</button>
          </div>
        </${EzSection}>
        <${EzSection} title="Let it act" name="acts"
          help=${`${whoWords(picked)} does it over the next few pictures, each one yours to change after.`}>
          <div class="ct-row">
            <button type="button" class="ct-btn" data-act="walk-to" onClick=${() => walkTo(false)}><${Art}
              name="ct:walk" size=${20} />Walk to a spot</button>
            <button type="button" class="ct-btn" data-act="run-to" onClick=${() => walkTo(true)}>Run to a spot</button>
          </div>
          <${MovePicker} fx=${fx} setFx=${setFx} onPick=${actOut} />
          <div class="ct-row pp-fill">
            <button type="button" class="ct-btn ghost" data-act="fill" disabled=${n >= count - 1} onClick=${fillGap}
              title="Every doll moved part of the way to the next picture in each">Fill in ${plural(fill, "picture")}
              before the next one</button>
            <button type="button" class="ct-ib" aria-label="Fewer" onClick=${() => setFill(Math.max(1, fill - 1))}>\u2212</button>
            <button type="button" class="ct-ib" aria-label="More" onClick=${() => setFill(Math.min(12, fill + 1))}>+</button>
          </div>
        </${EzSection}>
        <${EzSection} title="Fine tune" name="fine" help="Every joint, a degree at a time.">
          <label class="ct-field" data-field="joint"><span>The joint</span>
            <select value=${joint} onChange=${(e) => setJoint(e.currentTarget.value)}>
              ${JOINTS.map(([id, w]) => html`<option value=${id} disabled=${missing.includes(id)}>${w}${missing.includes(id) ?
                " (this look hasn't it)" : bendOf(bends, id).some((v) => v) ? " \u2022" : ""}</option>`)}</select></label>
          ${doll ? html`<div class="ct-bends">${words[2].map((w, axis) => html`<${BendSlider} key=${joint + axis}
            joint=${joint} axis=${axis} words=${w} value=${bendOf(bends, joint)[axis]}
            onLive=${(v) => setLive(v === null ? null : { ...dollOf(film.pictures[n][picked]), bends: bent(
              film.pictures[n][picked].bends, joint, axis, v) })}
            onDone=${(v) => changeDoll({ bends: bent(film.pictures[n][picked].bends, joint, axis, v) }, "bend a joint")}
            />`)}</div>` : null}
        </${EzSection}>
        <${EzSection} title="How to" name="howto"><ul class="ct-help">
          <li>Move each doll only a little, then Snap. Small moves look smooth, big ones look quick.</li>
          <li>The see-through doll is where it stood in the picture before.</li>
          <li>Snap while an earlier picture is up puts the new one after it.</li>
          <li>Drag the empty set to look round it, the wheel to come nearer.</li>
          <li>Keys: S or Enter snaps, the arrows step, Space plays, Delete takes a picture out, G is the ghost.</li>
        </ul></${EzSection}>
      </aside>
    </div>
    <div class="pp-deck">
      <button type="button" class="pp-snap" data-act="snap" disabled=${room <= 0} onClick=${snap}
        title="Keep this picture and go on to the next (S)"><${Art} name="ct:snap" size=${40} /><b>Snap</b></button>
      <div class="pp-tools">
        <div class="pp-row">
          <button type="button" class="ct-tbtn" data-act="step-back" title="The picture before (left arrow)"
            disabled=${n < 1} onClick=${() => go(n - 1)}>\u25c0</button>
          <button type="button" class=${"ct-tbtn play" + (playing !== null ? " on" : "")} data-act="play-film"
            title=${playing !== null ? "Stop (Space)" : "Play the pictures (Space)"} aria-pressed=${playing !== null}
            onClick=${play}>${playing !== null ? "\u23f8" : "\u25b6"}</button>
          <button type="button" class="ct-tbtn" data-act="step-on" title="The picture after (right arrow)"
            disabled=${n >= count - 1} onClick=${() => go(n + 1)}>\u25b6\ufe0e</button>
          <span class="ct-time" data-film-length=${film.seconds}>Picture ${up + 1} of ${count} <small>${
            seconds(film.seconds)}</small></span>
          <button type="button" class=${"ct-chip" + (loop ? " on" : "")} aria-pressed=${loop} data-act="loop"
            title="Play it round and round" onClick=${() => setLoop(!loop)}>Loop</button>
          <button type="button" class=${"ct-chip" + (ghost ? " on" : "")} aria-pressed=${ghost} data-act="ghost"
            title="Show where the dolls stood in the picture before (G)" onClick=${() => setGhost(!ghost)}>Ghost</button>
          <label class="pp-pace" title="How long each picture is up"><span>Pace</span>
            <select data-pace value=${each} onChange=${(e) => {
              store.set(join(cptr, "each"), Number(e.currentTarget.value), "change the film's pace");
              sfx("pick");
            }}>${PACES.map(([f, w, tip]) => html`<option value=${f}>${w}: ${tip.split(":")[0].toLowerCase()}</option>`)}
              ${PACES.some(([f]) => f === each) ? null : html`<option value=${each}>${each} frames each</option>`}
            </select></label>
        </div>
        <div class="pp-row">
          <span class="pp-this">This picture:</span>
          <button type="button" class="ct-chip" data-act="hold-less" disabled=${holdOf(arr(clip.pictures)[n]) < 2}
            onClick=${() => hold(-1)} title="Show it for less time">\u2212</button>
          <span class="pp-hold" data-hold=${holdOf(arr(clip.pictures)[n])}>held \u00d7${holdOf(arr(clip.pictures)[n])}</span>
          <button type="button" class="ct-chip" data-act="hold-more" onClick=${() => hold(1)}
            title="Show it for longer">+</button>
          <button type="button" class="ct-chip" data-act="earlier" disabled=${n < 1} onClick=${() => swap(-1)}>Move
            earlier</button>
          <button type="button" class="ct-chip" data-act="later" disabled=${n >= count - 1} onClick=${() => swap(1)}>Move
            later</button>
          <button type="button" class="ct-chip" data-act="delete-picture" disabled=${count < 2} onClick=${remove}>Delete
            it</button>
          <span class="pp-films">
            ${films.length > 1 ? html`<label class="pp-pace"><span>Film</span><select data-films value=${films.indexOf(on)}
              onChange=${(e) => {
                const f = films[Number(e.currentTarget.value)];
                setFilm({ t: f.t, c: f.c });
                setPlaying(null);
                setN(0);
              }}>${films.map((f, i) => html`<option value=${i}>${i + 1}, at ${seconds(clipAt(f.clip))}</option>`)}
              </select></label>` : null}
            <button type="button" class="ct-chip" data-act="new-film" title=${`Another film, starting ${seconds(
              clipAt(clip) + film.seconds)} into the cutscene, where this one ends`} onClick=${() => {
                setFilm(newFilm(ptr, project, cs, clipAt(clip) + film.seconds));
                setPlaying(null);
                setN(0);
                sfx("open");
              }}>New film after this</button>
            <button type="button" class="ct-btn" data-act="done" onClick=${() => close(clipAt(clip))}>Done</button>
          </span>
        </div>
      </div>
    </div>
    <${Strip} film=${film} clip=${clip} n=${up} who=${picked} looks=${looks} go=${go} playing=${playing !== null} />
  </div>`;
}

// Bends with one joint's number changed, all it carries going with it (a doll's forearm keeps to its arm)
function bent(bends, joint, axis, v) {
  const own = bendOf(bends, joint);
  own[axis] = v;
  const turns = turnsOf(bends), next = turnsOf({ ...bends, [joint]: own });
  const turn = next[joint].clone().multiply(turns[joint].clone().invert());
  const out = {};
  const below = (j) => j === joint || (JOINT_UP[j] ? below(JOINT_UP[j]) : false);
  for (const j of Object.keys(turns)) out[j] = below(j) ? turn.clone().multiply(turns[j]) : turns[j];
  return { ...bendsOf(out), [joint]: own };
}
const JOINT_UP = { chest: "hips", head: "chest" };
for (const s of ["left", "right"]) {
  Object.assign(JOINT_UP, { [`${s}_shoulder`]: "chest", [`${s}_elbow`]: `${s}_shoulder`, [`${s}_wrist`]: `${s}_elbow`,
                            [`${s}_hip`]: "hips", [`${s}_knee`]: `${s}_hip`, [`${s}_ankle`]: `${s}_knee` });
}
