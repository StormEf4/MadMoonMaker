// The cutscene maker's model (README.md, "Cutscenes"): a project's cutscenes as makerkit reads them
// (makerkit/parts/cutscenes.py's notes have every key), and what the editor works out from them with no DOM: each
// clip's length and words, the people of a scene, where Link starts, the film at any moment (the camera, everyone's
// place, the words up, the screen's cover, the music) as the runtime plays it (En_Maker_Cutscene), the store's edits
// and the recipes a beginner starts from.
import { join } from "../lib/pointer.js";
import { store } from "../store.js";
import { freshName } from "../refs.js";
import { pretty } from "../easy/words.js";
import { songWords as theSong } from "../forms/songs.js";
import { manifest } from "../manifest.js";
import { effectsOf, keysOf, moveOf, secondsOf, timesFor, timesOf } from "./moves.js";
import { flipped, poseAt, travelAt, travels } from "./rig.js";
import { DOLLS_MAX, EACH, filmOf, pictureAt, puppetSeconds, writeDoll } from "./puppet.js";

export const FPS = 20;  // the game's frames a second
export const arr = (v) => (Array.isArray(v) ? v : []);
export const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const num = (v, d) => (typeof v === "number" && isFinite(v) ? v : d);
const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
export const round1 = (v) => Math.round(v * 10) / 10;

// ------------------------------------------------------------------------------------------------- the format
export const KINDS = ["camera", "words", "actor", "puppet", "screen", "sound"];
export const KIND_WORDS = { camera: "Camera", words: "Words", actor: "Moves", puppet: "Stop motion", screen: "Screen", sound: "Sound" };
export const KIND_TIPS = {
  camera: "Where the camera is and what it looks at: each clip a shot, held until the next",
  words: "Boxes of words, said by someone or no one",
  actor: "What Link or a person does: walk, turn, face someone, play an animation, pose",
  puppet: "Stop motion: Link and the people posed like dolls, a picture at a time, in the puppet studio",
  screen: "Fades, flashes and shakes",
  sound: "Music and sounds",
};
// makerkit's lengths by default, in seconds (by the shot or what the clip does)
export const SECONDS = { camera: 3.0, words: 3.0, walk: 2.0, turn: 0.5, face: 0.5, place: 0.0, act: 1.0,
                         pose: 2.0, fade_out: 1.0, fade_in: 1.0, flash: 0.5, shake: 1.0, quake: 1.0, music: 1.0, silence: 1.0,
                         sound: 0.0 };
export const SHOTS = [
  ["still", "Still", "The camera stays put, looking at one spot"],
  ["move", "Move", "The camera travels from one view to another over the clip"],
  ["orbit", "Circle", "The camera circles round a spot"],
  ["follow", "Follow", "The camera stays behind someone as they move"],
  ["face", "Close-up", "A close look at someone's face"],
  ["two", "Two people", "Two people side by side in one view"],
];
export const EASES = [["smooth", "Smooth", "Gentle at both ends"], ["linear", "Steady", "The same speed all the way"],
                      ["out", "Slow down", "Fast, then gentle"], ["in", "Speed up", "Gentle, then fast"]];
export const DOES = [
  ["walk", "Walk", "Walks (or runs) to a spot over the clip"],
  ["turn", "Turn", "Turns to face a way"],
  ["face", "Face", "Turns to face someone or a spot"],
  ["place", "Jump to", "Is put at a spot at once (best behind a fade)"],
  ["act", "Animate", "Plays one of the game's animations: hundreds for Link, a set for each look"],
  ["pose", "Pose", "Your own animation: bend their joints on the rig, keyed over time"],
];
export const SPEED_MAX = 4, BLEND_MAX = 30;  // (makerkit's)

// ------------------------------------------------------------------------------------------------ the animations
// The runtime's library (runtime.json's "animations", the runtime's cutscene_anims.py): Link's, by group, and each
// look's. Each {name, group, frames, loop}; a name is what a clip's "act" says
const library = () => obj(obj(manifest).animations);
export const animGroups = () => arr(library().groups);
export const animsOf = (look) => (look === "link" ? arr(library().link) : arr(obj(library().looks)[look]));
export const animOf = (look, name) => animsOf(look).find((a) => a.name === name) || null;
export const animWords = (name) => pretty(String(name || "").replace(/_/g, " "));
// The look of someone in a scene ("link" for Link): a person's animations are their look's
export function lookOf(p, scene, who) {
  if (who === undefined || who === "link") return "link";
  const person = peopleOf(p, scene).find((q) => q.name === who);
  return person ? person.look : "man";
}
// An act's length by default (makerkit's act_seconds): its animation's at its speed; a loop or a held one, none
export function actSeconds(look, c) {
  const a = animOf(look, obj(c).act);
  const speed = num(obj(c).speed, 1);
  if (!a || speed <= 0 || (c.loop ?? a.loop)) return null;
  const first = num(c.first_frame, 0), last = num(c.last_frame, a.frames - 1);
  return Math.min(LENGTH_MAX, Math.round(((last - first + 1) / FPS / speed) * 100) / 100);
}
export const SCREENS = [
  ["fade_out", "Fade out", "The screen fades to a colour, and stays so until a fade in"],
  ["fade_in", "Fade in", "The screen comes back from the colour"],
  ["flash", "Flash", "A quick flash of a colour"],
  ["shake", "Shake", "The camera shakes"],
  ["quake", "Quake", "The ground rumbles"],
];
export const SOUND_DOES = [["music", "Music", "A song fades in, and keeps playing after"],
                           ["silence", "Silence", "The music fades out"],
                           ["sound", "Sound", "One of the game's sounds"]];
// The game's sounds a clip may play (makerkit's SOUNDS), in words
export const SOUNDS = [
  ["NA_SE_SY_CORRECT_CHIME", "Solved chime"], ["NA_SE_SY_ERROR", "Wrong buzz"], ["NA_SE_SY_GET_RUPY", "Rupee"],
  ["NA_SE_SY_GET_ITEM", "Got something"], ["NA_SE_SY_TRE_BOX_APPEAR", "Something appears"],
  ["NA_SE_SY_HP_RECOVER", "Healing"], ["NA_SE_SY_MESSAGE_PASS", "Next box"], ["NA_SE_SY_DEMO_CUT", "Cut"],
  ["NA_SE_SY_ATTENTION_ON", "Attention"], ["NA_SE_EV_DOOR_OPEN", "Door opens"], ["NA_SE_EV_STONEDOOR_STOP", "Stone door shuts"],
  ["NA_SE_EV_EXPLOSION", "Explosion"], ["NA_SE_EV_BOMB_BOUND", "Bomb bounce"], ["NA_SE_EV_FLAME_IGNITION", "Fire lights"],
  ["NA_SE_EV_BLOCK_BOUND", "Block lands"], ["NA_SE_EV_CHICKEN_CRY_M", "Chicken"], ["NA_SE_EV_DOG_CRY_EVENING", "Dog"],
  ["NA_SE_EV_BIGBELL", "Bell"], ["NA_SE_EV_WIND_TRAP", "Wind"], ["NA_SE_EV_EARTHQUAKE", "Rumble"],
  ["NA_SE_EN_DODO_J_CRY", "A monster roars"], ["NA_SE_EN_DEKU_ATTACK", "Spit"], ["NA_SE_IT_SWORD_SWING", "Sword swing"],
  ["NA_SE_IT_SHIELD_BOUND", "Shield clang"], ["NA_SE_VO_LI_SURPRISE", "Link's gasp"],
];
export const ZOOM = [10, 120];
export const STRENGTH_MAX = 200;
export const LENGTH_MAX = 300;  // seconds (the runtime's EN_MAKER_CUTSCENE_FRAMES_MAX)
export const COLOURS = [["black", [0, 0, 0]], ["white", [255, 255, 255]], ["red", [200, 30, 30]],
                        ["gold", [240, 190, 60]], ["blue", [40, 60, 180]], ["green", [40, 150, 70]]];
export const word = (list, id) => (list.find((e) => e[0] === id) || [id, pretty(id || "")])[1];

// The key a clip's length defaults by: its shot (the camera's one length) or what it does
export const clipKey = (kind, c) => (kind === "camera" ? "camera" : kind === "words" ? "words" : obj(c).do);
// (an act with no "seconds" lasts its animation, Link's or, on a person's track, the first look's that has it)
export function clipSeconds(kind, c, tr = null) {
  const o = obj(c);
  if (kind === "puppet") return puppetSeconds(c);  // (its pictures say)
  if (typeof o.seconds === "number") return num(o.seconds, 1.0);
  if (kind === "actor" && o.do === "act") {
    const who = obj(tr).who;
    const looks = who === undefined || who === "link" ? ["link"] : Object.keys(obj(library().looks));
    for (const look of looks) {
      if (animOf(look, o.act)) return actSeconds(look, o) ?? SECONDS.act;
    }
  }
  return SECONDS[clipKey(kind, c)] ?? 1.0;
}
export const clipAt = (c) => Math.max(0, num(obj(c).at, 0));
export const clipEnd = (kind, c, tr = null) => clipAt(c) + clipSeconds(kind, c, tr);

// Its length: its "seconds", else its last clip's end (half a second at least, as makerkit makes it)
export function endOfClips(cs) {
  let end = 0;
  for (const t of arr(obj(cs).tracks)) {
    if (t && t.muted) continue;
    for (const c of arr(t && t.clips)) end = Math.max(end, clipEnd(t.kind, c, t));
  }
  return end;
}
export const lengthOf = (cs) => Math.max(0.5, typeof obj(cs).seconds === "number" ? cs.seconds : endOfClips(cs));

// ------------------------------------------------------------------------------------------------ places
export const sceneIndex = (p, name) => arr(obj(p).scenes).findIndex((s) => s && s.name === name);
export function roomIndex(p, si, name) {
  const s = arr(obj(p).scenes)[si];
  return s ? arr(s.rooms).findIndex((r) => r && r.name === name) : -1;
}

// A room's bounds on the ground [x0, z0, x1, z1] and its floor's height
export function roomBounds(room) {
  const r = obj(room);
  if (Array.isArray(r.box) && r.box.length === 4) {
    const [a, b, c, d] = r.box;
    return { box: [Math.min(a, c), Math.min(b, d), Math.max(a, c), Math.max(b, d)], floor: num(r.floor, 0) };
  }
  const cell = num(r.cell, 100);
  const at = Array.isArray(r.at) ? r.at : [0, 0];
  const rows = arr(r.cells);
  const w = Math.max(1, ...rows.map((row) => String(row).length)) * cell;
  return { box: [at[0], at[1], at[0] + w, at[1] + Math.max(1, rows.length) * cell], floor: 0, cell, at };
}
export function roomCentre(room) {
  const { box, floor } = roomBounds(room);
  return [(box[0] + box[2]) / 2, floor, (box[1] + box[3]) / 2];
}

// A thing's spot in the game's units: its "pos", or its grid cell's middle
export function spotOf(room, t) {
  const o = obj(t);
  if (Array.isArray(o.pos) && o.pos.length === 3) return o.pos.slice();
  if (Array.isArray(o.cell)) {
    const b = roomBounds(room);
    const cell = b.cell || 100, at = b.at || [b.box[0], b.box[1]];
    return [at[0] + (o.cell[0] + 0.5) * cell, num(o.y, 0), at[1] + (o.cell[1] + 0.5) * cell];
  }
  return roomCentre(room);
}

// The people put in the scene's rooms (makerkit's: a cutscene's "who" is a person of its scene): [{name, look, pos,
// yaw, room}]
export function peopleOf(p, sceneName) {
  const s = arr(obj(p).scenes)[sceneIndex(p, sceneName)];
  const out = [];
  for (const r of arr(s && s.rooms)) {
    for (const t of arr(r && r.put)) {
      if (t && t.kind === "person" && typeof t.name === "string" && t.name) {
        out.push({ name: t.name, look: t.model ? "model" : t.look || "man", pos: spotOf(r, t), yaw: num(t.yaw, 0), room: r.name });
      }
    }
  }
  return out;
}
export const whoWords = (who) => (who === "link" || who === undefined ? "Link" : who === null ? "No one" :
  pretty(who));

// The events that play a cutscene, by pointer
export function eventsOf(p, name) {
  const out = [];
  arr(obj(p).scenes).forEach((s, i) => arr(s && s.rooms).forEach((r, j) => arr(r && r.put).forEach((t, k) => {
    if (t && t.kind === "event" && t.cutscene === name) out.push({ ptr: `/scenes/${i}/rooms/${j}/put/${k}`, event: t,
                                                                    room: r, si: i, ri: j });
  })));
  return out;
}

// The doors of a scene that are a room's (by their place in "doors", as makerkit counts them)
export function doorsOf(p, sceneName, roomName) {
  const s = arr(obj(p).scenes)[sceneIndex(p, sceneName)];
  const out = [];
  arr(s && s.doors).forEach((d, k) => {
    const rooms = arr(d && d.rooms);
    if (!roomName || rooms.includes(roomName)) out.push({ k, door: d, other: rooms.find((r) => r !== roomName) });
  });
  return out;
}

// Where Link stands as it begins (a guess for the preview: the game puts him where he is): the middle of the box of
// the event that plays it, a door's side of the room, the scene's spawn in the room, else the room's middle
export function linkStart(p, cs) {
  const si = sceneIndex(p, cs.scene);
  const s = arr(obj(p).scenes)[si];
  const ri = roomIndex(p, si, cs.room);
  const room = s && ri >= 0 ? s.rooms[ri] : arr(s && s.rooms)[0];
  const centre = roomCentre(room);
  const plays = cs.plays || "event";
  if (plays === "event") {
    const ev = eventsOf(p, cs.name)[0];
    if (ev) {
      const inside = obj(ev.event.when).inside;
      const pos = spotOf(ev.room, ev.event);
      if (Array.isArray(inside) && inside.length === 4) {
        return { pos: [(inside[0] + inside[2]) / 2, pos[1], (inside[1] + inside[3]) / 2], yaw: yawTo(pos, centre) };
      }
      return { pos, yaw: yawTo(pos, centre) };
    }
  } else if (plays && typeof plays === "object") {
    const d = arr(s && s.doors)[plays.door];
    const other = d && arr(s.rooms).find((r) => r && r.name === arr(d.rooms).find((n) => n !== cs.room));
    if (other) {
      // On the room's edge toward the other room, a step in
      const o = roomCentre(other);
      const b = roomBounds(room).box;
      const dx = o[0] - centre[0], dz = o[2] - centre[2];
      const pos = Math.abs(dx) > Math.abs(dz) ? [dx > 0 ? b[2] - 60 : b[0] + 60, centre[1], clamp(o[2], b[1], b[3])] :
        [clamp(o[0], b[0], b[2]), centre[1], dz > 0 ? b[3] - 60 : b[1] + 60];
      return { pos, yaw: yawTo(pos, centre) };
    }
  }
  const spawn = arr(s && s.spawns).find((sp) => sp && sp.room === cs.room);
  if (spawn) return { pos: spotOf(room, spawn), yaw: num(spawn.yaw, 0) };
  return { pos: centre, yaw: 180 };
}

// ------------------------------------------------------------------------------------------------ angles
const RAD = Math.PI / 180;
// The game's yaw (degrees here): 0 faces +z, 90 faces +x
export const yawTo = (a, b) => Math.atan2(b[0] - a[0], b[2] - a[2]) / RAD;
const turnTo = (a, b, p) => a + ((((b - a) % 360) + 540) % 360 - 180) * p;
// ModBoss_Offset: from a spot, along a yaw `dist`, to its side `side`, up `height`
export function offset(from, yaw, dist, side, height) {
  const s = Math.sin(yaw * RAD), c = Math.cos(yaw * RAD);
  return [from[0] + s * dist + c * side, from[1] + height, from[2] + c * dist - s * side];
}
const lerp3 = (a, b, p) => [a[0] + (b[0] - a[0]) * p, a[1] + (b[1] - a[1]) * p, a[2] + (b[2] - a[2]) * p];
// EnMakerCutscene_Progress: a clip's way through, eased
export function eased(ease, p) {
  p = clamp(p, 0, 1);
  if (ease === "linear") return p;
  if (ease === "out") return 1 - (1 - p) * (1 - p);
  if (ease === "in") return p * p;
  return p * p * (3 - 2 * p);
}

// ------------------------------------------------------------------------------------------------ the film at a time
const LINK_EYES = 40, PERSON_EYES = 50, TWO_MARGIN = 60, TWO_MIN = 150;
const GLIDE_SPEED = 0.12, GLIDE_FRAMES = 30, STEP_MAX = 200;
export const FOV = 60;

// Everyone's place and way at time t (seconds): {who: {pos, yaw, look, act, walking, pose, lift, doll}}: `act` the
// animation playing then (its name), `pose` the rig's bends laid over it then ({joint: [a, b, c]}) or null; a stop
// motion film's `doll` stands as its picture has it, its body `lift`ed over its place
export function castAt(p, cs, t) {
  const out = { link: { ...linkStart(p, cs), look: "link", act: null, walking: false, pose: null } };
  for (const person of peopleOf(p, cs.scene)) out[person.name] = { pos: person.pos, yaw: person.yaw, look: person.look,
                                                                   act: null, walking: false, pose: null };
  // Places first (walks and jumps need no one else's), then the ways they face. A stop motion film's clip is one of
  // each of its dolls'
  const mine = [];  // everyone's clips begun, in the order they begin: [who, clip, track, a film's picture then]
  for (const tr of arr(cs.tracks)) {
    if (!tr || tr.muted || (tr.kind !== "actor" && tr.kind !== "puppet")) continue;
    for (const c of arr(tr.clips)) {
      if (!c || clipAt(c) > t) continue;
      if (tr.kind === "actor") mine.push([tr.who || "link", c, tr, null]);
      else for (const [who, d] of Object.entries(dollsIn(c, t - clipAt(c)))) mine.push([who, c, tr, d]);
    }
  }
  const ways = {};  // the way each faces as the clips go by (a pose that moves them goes from it)
  for (const who of Object.keys(out)) ways[who] = out[who].yaw;
  const sorted = mine.filter(([who]) => out[who]).sort((a, b) => clipAt(a[1]) - clipAt(b[1]));
  for (const [who, c, tr, doll] of sorted) {
    const me = out[who];
    if (doll) {
      me.pos = doll.pos.slice();
      me.walking = false;
      ways[who] = doll.yaw;
      continue;
    }
    const len = clipSeconds("actor", c, tr);
    const pr = len > 0 ? clamp((t - clipAt(c)) / len, 0, 1) : 1;
    if (c.do === "walk" && Array.isArray(c.to)) {
      const from = me.pos;
      if (Math.hypot(c.to[0] - from[0], c.to[2] - from[2]) > 1) ways[who] = me.yaw = yawTo(from, c.to);
      me.pos = lerp3(from, c.to, pr);
      me.walking = pr < 1 ? (c.run ? "run" : "walk") : false;
    } else if (c.do === "place" && Array.isArray(c.to)) {
      me.pos = c.to.slice();
      ways[who] = me.yaw = num(c.yaw, me.yaw);
    } else if (c.do === "turn") ways[who] = turnTo(ways[who], num(c.yaw, 0), eased("smooth", pr));
    else if (c.do === "face") {
      const toward = Array.isArray(c.toward) ? c.toward : out[c.toward] ? out[c.toward].pos : null;
      if (toward) ways[who] = turnTo(ways[who], yawTo(me.pos, toward), eased("smooth", pr));
    } else if (c.do === "pose" && travels(c.keys)) {
      const { move, spin } = travelAt(c.keys, Math.min(t - clipAt(c), len));
      me.pos = offset(me.pos, ways[who], move[2], move[0], 0);
      ways[who] += spin;
    }
  }
  for (const [who, c, tr, doll] of sorted) {
    const me = out[who];
    if (doll) {
      me.yaw = doll.yaw;
      if (t < clipAt(c) + puppetSeconds(c) - 1e-6) Object.assign(me, { act: null, pose: doll.bends, lift: doll.lift,
                                                                       doll: true });
      continue;
    }
    const len = clipSeconds("actor", c, tr);
    const pr = len > 0 ? clamp((t - clipAt(c)) / len, 0, 1) : 1;
    if (c.do === "turn") me.yaw = turnTo(me.yaw, num(c.yaw, 0), eased("smooth", pr));
    else if (c.do === "face") {
      const toward = Array.isArray(c.toward) ? c.toward : out[c.toward] ? out[c.toward].pos : null;
      if (toward) me.yaw = turnTo(me.yaw, yawTo(me.pos, toward), eased("smooth", pr));
    } else if (c.do === "act") {
      const a = animOf(me.look, c.act);
      const end = clipAt(c) + len;
      me.act = (c.loop ?? (a && a.loop)) || t < end ? c.act || null : null;
    } else if (c.do === "pose") {
      // (a later pose clip takes over; one held keeps its last key to the film's end)
      const local = Math.min(t - clipAt(c), len);
      const { move, spin, flip } = travelAt(c.keys, local);
      me.yaw += spin;
      if (t <= clipAt(c) + len || c.hold) Object.assign(me, { pose: flipped(poseAt(c.keys, local), flip), lift: move[1] });
    }
  }
  return out;
}

const dollsIn = (c, local) => {
  const film = filmOf(c);
  return film.pictures.length ? film.pictures[pictureAt(c, local)] : {};
};

// A shot's eye and look at time t, with the cast then
function shotAt(c, local, cast) {
  const len = clipSeconds("camera", c);
  const pr = eased(c.ease, len > 0 ? local / len : 1);
  const who = (k) => cast[k === undefined ? "link" : k] || null;
  const eyes = (k) => (k === "link" || k === undefined ? LINK_EYES : PERSON_EYES);
  const fov = num(c.zoom, FOV);
  switch (c.shot) {
    case "move": {
      const eye = Array.isArray(c.eye) ? c.eye : [0, 200, 400], look = Array.isArray(c.look) ? c.look : [0, 0, 0];
      return { eye: lerp3(eye, Array.isArray(c.to_eye) ? c.to_eye : eye, pr),
               look: lerp3(look, Array.isArray(c.to_look) ? c.to_look : look, pr), fov };
    }
    case "orbit": {
      const look = Array.isArray(c.look) ? c.look : [0, 0, 0];
      const yaw = num(c.from, 0) + num(c.turn, 90) * pr;
      return { eye: offset(look, yaw, num(c.distance, 300), 0, num(c.height, 120)), look, fov };
    }
    case "follow": {
      const w = who(c.who);
      if (!w) return null;
      return { eye: offset(w.pos, w.yaw, -num(c.distance, 200), num(c.side, 0), num(c.height, 80)),
               look: [w.pos[0], w.pos[1] + num(c.look_up, 40), w.pos[2]], fov };
    }
    case "face": {
      const w = who(c.who);
      if (!w) return null;
      const e = eyes(c.who);
      return { eye: offset(w.pos, w.yaw, num(c.distance, 90), 0, e + num(c.height, 0)),
               look: [w.pos[0], w.pos[1] + e, w.pos[2]], fov };
    }
    case "two": {
      const a = who(c.who), b = who(c.with);
      if (!a || !b || a === b) return null;
      const fa = [a.pos[0], a.pos[1] + eyes(c.who), a.pos[2]], fb = [b.pos[0], b.pos[1] + eyes(c.with), b.pos[2]];
      const mid = lerp3(fa, fb, 0.5);
      const tanHalf = Math.tan(fov * 0.5 * RAD) * (320 / 240);
      const dist = Math.max(TWO_MIN, (Math.hypot(a.pos[0] - b.pos[0], a.pos[2] - b.pos[2]) * 0.5 + TWO_MARGIN) / tanHalf);
      return { eye: offset(mid, yawTo(a.pos, b.pos) + 90, dist, 0, num(c.height, 60)), look: mid, fov };
    }
    default:
      return { eye: Array.isArray(c.eye) ? c.eye : [0, 200, 400], look: Array.isArray(c.look) ? c.look : [0, 0, 0],
               fov };
  }
}

// The game's camera before the first shot: behind Link, as play left it
function playCamera(cast) {
  const l = cast.link;
  return { eye: offset(l.pos, l.yaw, -260, 0, 130), look: [l.pos[0], l.pos[1] + 50, l.pos[2]], fov: FOV };
}

const cameraClips = (cs) => {
  const out = [];
  for (const tr of arr(cs.tracks)) {
    if (tr && tr.kind === "camera" && !tr.muted) for (const c of arr(tr.clips)) if (c) out.push(c);
  }
  return out.sort((a, b) => clipAt(a) - clipAt(b));  // (stable: of two that begin together, the later in the list)
};

// The camera at time t: the latest shot begun, glided into from the one before over its first frames
export function cameraAt(p, cs, t, depth = 0) {
  const clips = cameraClips(cs);
  let c = null;
  for (const k of clips) if (clipAt(k) <= t + 1e-6) c = k;
  if (!c) return playCamera(castAt(p, cs, t));
  const at = clipAt(c), local = t - at;
  const target = (time) => shotAt(c, time - at, castAt(p, cs, time)) || playCamera(castAt(p, cs, time));
  if (!c.glide || local * FPS >= GLIDE_FRAMES || depth > 6) return target(t);
  // ModBossCam_Set and Math_ApproachF, frame by frame, from the camera the frame before the shot
  const before = at > 0 ? cameraAt(p, cs, at - 1 / FPS, depth + 1) : playCamera(castAt(p, cs, 0));
  let eye = before.eye.slice(), look = before.look.slice(), fov = before.fov;
  const frames = Math.floor(local * FPS);
  for (let f = 0; f <= frames; f++) {
    const want = target(at + f / FPS);
    for (let i = 0; i < 3; i++) {
      eye[i] += clamp((want.eye[i] - eye[i]) * GLIDE_SPEED, -STEP_MAX, STEP_MAX);
      look[i] += clamp((want.look[i] - look[i]) * GLIDE_SPEED, -STEP_MAX, STEP_MAX);
    }
    fov += (want.fov - fov) * 0.1;
  }
  return { eye, look, fov };
}

// Everything the film shows at time t: {camera, cast, words, cover: {alpha, rgb}, shake, sounds, music, waits}
export function filmAt(p, cs, t) {
  const cast = castAt(p, cs, t);
  let words = null, cover = { alpha: 0, rgb: [0, 0, 0] }, kept = { alpha: 0, rgb: [0, 0, 0] }, shake = 0;
  const sounds = [];
  let music = null;
  const list = [];
  for (const tr of arr(cs.tracks)) {
    if (!tr || tr.muted) continue;
    for (const c of arr(tr.clips)) if (c && clipAt(c) <= t + 1e-6) list.push([tr, c]);
  }
  list.sort((a, b) => clipAt(a[1]) - clipAt(b[1]));
  for (const [tr, c] of list) {
    const at = clipAt(c), len = clipSeconds(tr.kind, c, tr), local = t - at;
    const pr = len > 0 ? clamp(local / len, 0, 1) : 1;
    if (tr.kind === "words") {
      if (local < len || (c.wait !== false && Math.abs(local - len) < 1e-6)) {
        words = { text: c.text, who: c.who === undefined ? null : c.who, wait: c.wait !== false, end: at + len };
      }
    } else if (tr.kind === "screen") {
      const rgb = Array.isArray(c.color) ? c.color : c.do === "flash" ? [255, 255, 255] : [0, 0, 0];
      let a = -1;
      if (c.do === "fade_out") {
        a = 255 * pr;
        if (local >= len) kept = { alpha: 255, rgb };
      } else if (c.do === "fade_in") {
        kept = { alpha: 0, rgb: kept.rgb };
        if (local < len) a = 255 * (1 - pr);
      } else if (c.do === "flash") {
        if (local < len) a = 255 * (1 - pr);
      } else if ((c.do === "shake" || c.do === "quake") && local < len) {
        shake = Math.max(shake, num(c.strength, c.do === "shake" ? 10 : 4) * (1 - pr) * (c.do === "quake" ? 2 : 1));
      }
      if (a > cover.alpha) cover = { alpha: a, rgb };
    } else if (tr.kind === "sound") {
      if (c.do === "music") music = c.song || null;
      else if (c.do === "silence" && local >= len) music = null;
      if (local < Math.max(len, 0.6)) sounds.push({ do: c.do, song: c.song, sound: c.sound });
    }
  }
  if (kept.alpha > cover.alpha) cover = kept;
  return { camera: cameraAt(p, cs, t), cast, words, cover, shake, sounds, music };
}

// The moments a box waits for the player (a waiting box's clip end): the preview stops there
export function waitsOf(cs) {
  const out = [];
  for (const tr of arr(cs.tracks)) {
    if (!tr || tr.muted || tr.kind !== "words") continue;
    for (const c of arr(tr.clips)) if (c && c.wait !== false) out.push(clipEnd("words", c));
  }
  return out.sort((a, b) => a - b);
}

// ------------------------------------------------------------------------------------------------ in words
const short = (s, n = 26) => (s.length > n ? s.slice(0, n - 1) + "\u2026" : s);
export function messageText(p, name) {
  const m = obj(obj(p).text)[name];
  return typeof m === "string" ? m : m && typeof m.text === "string" ? m.text : "";
}
export function clipLabel(p, kind, c) {
  c = obj(c);
  if (kind === "camera") {
    const shot = word(SHOTS, c.shot || "still");
    if (c.shot === "follow" || c.shot === "face") return `${shot}: ${whoWords(c.who)}`;
    if (c.shot === "two") return `${whoWords(c.who)} and ${whoWords(c.with)}`;
    return shot + (c.glide ? " (glide)" : "");
  }
  if (kind === "words") {
    const t = messageText(p, c.text).replace(/\{[^}]*\}/g, " ").replace(/\s+/g, " ").trim();
    return short(t ? `\u201c${t}\u201d` : "(no words yet)");
  }
  if (kind === "actor") {
    if (c.do === "act") return animWords(c.act || "an animation") + (c.loop ? " (loop)" : "");
    if (c.do === "pose") return c.name ? (moveOf(c.name) || {}).words || animWords(c.name) : `Pose: ${arr(c.keys).length} key${arr(c.keys).length === 1 ? "" : "s"}`;
    if (c.do === "face") return "Face " + (Array.isArray(c.toward) ? "a spot" : whoWords(c.toward));
    if (c.do === "walk" && c.run) return "Run";
    return word(DOES, c.do);
  }
  if (kind === "puppet") {
    const n = arr(c.pictures).length;
    return `${c.name || "Stop motion"}: ${n} picture${n === 1 ? "" : "s"}`;
  }
  if (kind === "screen") return word(SCREENS, c.do);
  if (c.do === "music") return "\u266a " + songWords(c.song);
  if (c.do === "sound") return word(SOUNDS, c.sound);
  return "Silence";
}
export const songWords = (s) => (s ? theSong(s) : "a song");

// ------------------------------------------------------------------------------------------------ new clips
// A new clip of a track's kind at time `at`, set up from where things are then
export function newClip(p, cs, kind, at, who = "link") {
  at = round1(Math.max(0, at));
  const film = filmAt(p, cs, at);
  const cam = film.camera;
  const round = (v) => v.map((n) => Math.round(n));
  const people = peopleOf(p, cs.scene);
  if (kind === "camera") {
    return { at, seconds: 3, shot: "move", eye: round(cam.eye), look: round(cam.look),
             to_eye: round(offset(cam.eye, yawTo(cam.eye, cam.look) + 90, 120, 0, 0)), to_look: round(cam.look),
             glide: false };
  }
  if (kind === "words") return { at, seconds: 3, text: null, who: people.length ? people[0].name : null, wait: true };
  if (kind === "actor") {
    const me = film.cast[who] || film.cast.link;
    return { at, seconds: 2, do: "walk", to: round(offset(me.pos, me.yaw, 150, 0, 0)) };
  }
  if (kind === "puppet") return { at, each: EACH, pictures: [{ dolls: firstDolls(p, cs, at) }] };
  if (kind === "screen") return { at, seconds: 1, do: "fade_in", color: [0, 0, 0] };
  return { at, seconds: 1, do: "sound", sound: "NA_SE_SY_ATTENTION_ON" };
}

// A stop motion film's first picture: Link and the people of its room (as many as the game moves), standing where the
// film has them then
export function firstDolls(p, cs, at) {
  const cast = castAt(p, cs, at);
  const dolls = { link: writeDoll({ ...cast.link, lift: 0, bends: {} }) };
  for (const person of peopleOf(p, cs.scene).filter((q) => q.room === cs.room).slice(0, DOLLS_MAX)) {
    dolls[person.name] = writeDoll({ ...cast[person.name], lift: 0, bends: {} });
  }
  return dolls;
}

export function newTrack(kind, who) {
  const name = kind === "actor" ? whoWords(who) : KIND_WORDS[kind];
  return kind === "actor" ? { kind, name, who, clips: [] } : { kind, name, clips: [] };
}

// A message for a words clip: written into the project's text, its name the cutscene's
export function writeMessage(csName, text) {
  const name = freshName("message", `${String(csName || "cutscene").replace(/[^a-z0-9_]+/gi, "_").toLowerCase()}_says`);
  store.set("/text", { ...obj(store.get("/text")), [name]: text });
  return name;
}

// ------------------------------------------------------------------------------------------------ the store's edits
// The track of a kind (and who), made if there's none: its index
export function ensureTrack(csPtr, kind, who = undefined) {
  const tracks = arr(store.get(join(csPtr, "tracks")));
  const i = tracks.findIndex((t) => t && t.kind === kind && (kind !== "actor" || (t.who || "link") === (who || "link")));
  if (i >= 0) return i;
  store.set(join(csPtr, "tracks"), [...tracks, newTrack(kind, kind === "actor" ? who || "link" : undefined)]);
  return tracks.length;
}

// A track of a kind (an actor's: `who`'s) with nothing on it from `at` for `secs`: one there is, else a new one
function freeTrack(csPtr, kind, who, at, secs) {
  const tracks = arr(store.get(join(csPtr, "tracks")));
  const i = tracks.findIndex((t) => t && t.kind === kind && (kind !== "actor" || (t.who || "link") === who) &&
    arr(t.clips).every((c) => clipAt(c) >= at + secs - 0.01 || clipAt(c) + clipSeconds(c) <= at + 0.01));
  if (i >= 0) return i;
  store.set(join(csPtr, "tracks"), [...tracks, newTrack(kind, kind === "actor" ? who : undefined)]);
  return tracks.length;
}

export function addClip(csPtr, ti, clip) {
  const ptr = join(csPtr, "tracks", ti, "clips");
  const list = arr(store.get(ptr));
  store.set(ptr, [...list, clip], "add a clip");
  return list.length;
}

// ------------------------------------------------------------------------------------------------ ready animations
// A pose clip that's a ready move (moves.js) going round `times` times
export const moveClip = (m, at, times = 1) => ({ at, seconds: secondsOf(m, times), do: "pose", name: m.id,
  ...(m.over ? {} : { exact: true }), ...(m.hold ? { hold: true } : {}), keys: keysOf(m, times) });

// The ready move a pose clip still is, as it came: {m, times}, or null
function moveIn(c) {
  const m = obj(c).do === "pose" ? moveOf(c.name) : null;
  return m && m.fx ? { m, times: timesOf(m, arr(c.keys)) } : null;
}
const sameClip = (a, b) => {
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  return [...keys].every((k) => JSON.stringify(a[k]) === JSON.stringify(b[k]));
};
// Where the flashes, shakes and sounds a clip came with are, [track, clip] each: null when it has none, or one's been
// changed or taken out (they're the maker's own then, and stay where they are)
export function effectsWith(cs, c) {
  const is = moveIn(c);
  if (!is) return null;
  const out = [], taken = new Set();
  for (const e of effectsOf(is.m, clipAt(c), is.times)) {
    let at = null;
    arr(obj(cs).tracks).forEach((t, ti) => {
      if (!at && t && t.kind === e.kind) arr(t.clips).forEach((k, ci) => {
        if (!at && !taken.has(`${ti}/${ci}`) && sameClip(obj(k), e.clip)) at = [ti, ci];
      });
    });
    if (!at) return null;
    taken.add(at.join("/"));
    out.push(at);
  }
  return out;
}
// The effects of a clip made to go with it as it changes from `was` to `is` (null: there's none now): taken out from
// where they were and put where they go. In a batch of the caller's, the change itself made after or before
export function moveEffects(csPtr, was, is) {
  const found = was && effectsWith(store.get(csPtr), was);
  if (was && !found) return;
  const gone = new Set((found || []).map((e) => e.join("/")));
  if (gone.size) {
    arr(store.get(join(csPtr, "tracks"))).forEach((t, ti) => {
      const clips = arr(t && t.clips), left = clips.filter((_, ci) => !gone.has(`${ti}/${ci}`));
      if (left.length < clips.length) store.set(join(csPtr, "tracks", ti, "clips"), left);
    });
  }
  const now = is && moveIn(is);
  if (now) addEffects(csPtr, now.m, clipAt(is), now.times);
}
export function addEffects(csPtr, m, at, times = 1) {
  for (const { kind, clip } of effectsOf(m, at, times)) {
    // (a flash and a shake at once are a track each, so both are seen and can be taken hold of)
    addClip(csPtr, kind === "screen" ? freeTrack(csPtr, kind, null, clipAt(clip), clip.seconds) : ensureTrack(csPtr, kind),
            clip);
  }
}
// A clip changed, whatever flashes and sounds it came with moved along: `next` null takes it out
export function changeClip(csPtr, ti, ci, next, label) {
  const ptr = join(csPtr, "tracks", ti, "clips");
  store.batch(label, () => {
    const was = arr(store.get(ptr))[ci];
    if (next) store.set(join(ptr, ci), next);
    else store.set(ptr, arr(store.get(ptr)).filter((_, i) => i !== ci));
    if (was && moveIn(was) && (!next || clipAt(next) !== clipAt(was) || !moveIn(next))) moveEffects(csPtr, was, next);
  });
}
// A clip put in again at `at`, with the effects it has: its place in its track
export function copyClip(csPtr, ti, c, at) {
  return store.batch("copy a clip", () => {
    const has = effectsWith(store.get(csPtr), c);
    const ci = addClip(csPtr, ti, { ...c, at });
    if (has) moveEffects(csPtr, null, { ...c, at });
    return ci;
  });
}
// A ready move put in for someone at time `at`, one step of the undo: {t, c}
export function addMove(csPtr, who, m, at, fx) {
  return store.batch("add a ready animation", () => {
    const times = m.loop === undefined ? 1 : Math.max(2, timesFor(m, 3));
    const t = freeTrack(csPtr, "actor", who, at, secondsOf(m, times));
    const c = addClip(csPtr, t, moveClip(m, at, times));
    if (fx) addEffects(csPtr, m, at, times);
    return { t, c };
  });
}

// A cutscene's name free in the project
export function freshCutsceneName(p, stem = "cutscene") {
  const names = new Set(arr(obj(p).cutscenes).map((c) => c && c.name));
  if (!names.has(stem)) return stem;
  let n = 2;
  while (names.has(`${stem}${n}`)) n++;
  return `${stem}${n}`;
}

// Renamed: the events that play it follow
export function renameCutscene(ptr, from, to) {
  if (!to || to === from || arr(store.get("/cutscenes")).some((c) => c && c.name === to)) return false;
  store.batch("rename the cutscene", () => {
    store.set(join(ptr, "name"), to);
    for (const e of eventsOf(store.project, from)) store.set(join(e.ptr, "cutscene"), to);
  });
  return true;
}

// Deleted: the events that played it are let go of it (and an event made only to play it goes too)
export function deleteCutscene(ptr) {
  const cs = obj(store.get(ptr));
  store.batch("delete the cutscene", () => {
    const evs = eventsOf(store.project, cs.name).reverse();  // (from the last: the pointers stay good)
    for (const e of evs) {
      const ev = e.event;
      if (Object.keys(ev).every((k) => ["kind", "pos", "cell", "when", "chime", "cutscene",
                                                                      "every"].includes(k))) store.remove(e.ptr);
      else {
        const { cutscene, ...rest } = ev;
        store.set(e.ptr, rest);
      }
    }
    store.remove(ptr);
  });
}

// The spot Link sets it off at: the event in its room that plays it, made or moved there (a box round the spot)
export const SPOT_HALF = 100;
export function setTriggerSpot(p, cs, pos) {
  const si = sceneIndex(p, cs.scene);
  const ri = roomIndex(p, si, cs.room);
  if (si < 0 || ri < 0) return null;
  const at = pos.map((n) => Math.round(n));
  const inside = [at[0] - SPOT_HALF, at[2] - SPOT_HALF, at[0] + SPOT_HALF, at[2] + SPOT_HALF];
  const mine = eventsOf(p, cs.name).find((e) => e.si === si && e.ri === ri);
  return store.batch("choose where Link sets it off", () => {
    if (mine) {
      store.set(mine.ptr, { ...mine.event, pos: at, when: { ...obj(mine.event.when), inside } });
      return mine.ptr;
    }
    const list = arr(store.get(`/scenes/${si}/rooms/${ri}/put`));
    store.set(`/scenes/${si}/rooms/${ri}/put`, [...list, { kind: "event", pos: at, when: { inside }, chime: false,
                                                           cutscene: cs.name, every: true }]);
    return `/scenes/${si}/rooms/${ri}/put/${list.length}`;
  });
}

// ------------------------------------------------------------------------------------------------ recipes
// Quick starts for a beginner: each puts a few clips in at the playhead, set up from the room and its people. Each
// recipe: {id, label, tip, art, needs: "person" | null, make(ctx) -> [{kind, who, clip}] }, ctx {p, cs, at, person,
// centre, size, link, say(text)}
const R = (v) => v.map((n) => Math.round(n));
export const RECIPES = [
  { id: "reveal", label: "Show the room", art: "ct:reveal", tip: "The camera circles the room from up high as it fades in",
    make: ({ at, centre, size }) => [
      { kind: "screen", clip: { at, seconds: 1.2, do: "fade_in", color: [0, 0, 0] } },
      { kind: "camera", clip: { at, seconds: 5, shot: "orbit", look: R(centre), distance: Math.round(size * 0.6),
                                height: Math.round(Math.max(120, size * 0.35)), from: 200, turn: 100, ease: "smooth" } },
    ] },
  { id: "speaks", label: "Someone speaks", art: "ct:speaks", needs: "person",
    tip: "A close-up of someone, who turns to Link and says a line",
    make: ({ at, person, say }) => [
      { kind: "actor", who: person, clip: { at, seconds: 0.5, do: "face", toward: "link" } },
      { kind: "camera", clip: { at, seconds: 3.5, shot: "face", who: person, distance: 110, height: 10, glide: true } },
      { kind: "words", clip: { at: round1(at + 0.6), seconds: 2.5, text: say("Hello there, traveller!"), who: person,
                               wait: true } },
    ] },
  { id: "talk", label: "Two people talk", art: "ct:talk", needs: "person",
    tip: "Link and someone side by side, two lines of words",
    make: ({ at, person, say }) => [
      { kind: "actor", who: person, clip: { at, seconds: 0.5, do: "face", toward: "link" } },
      { kind: "actor", who: "link", clip: { at, seconds: 0.5, do: "face", toward: person } },
      { kind: "camera", clip: { at, seconds: 6, shot: "two", who: "link", with: person, height: 60, glide: true } },
      { kind: "words", clip: { at: round1(at + 0.8), seconds: 2.4, text: say("Did you hear that?"), who: person,
                               wait: true } },
      { kind: "words", clip: { at: round1(at + 3.4), seconds: 2.4, text: say("Something stirs below..."), who: person,
                               wait: true } },
    ] },
  { id: "walk", label: "Walk in, camera follows", art: "ct:walk",
    tip: "Link walks into the room with the camera behind him",
    make: ({ at, link, centre }) => [
      { kind: "actor", who: "link", clip: { at, seconds: 2.5, do: "walk", to: R(lerp3(link.pos, centre, 0.6)) } },
      { kind: "camera", clip: { at, seconds: 3, shot: "follow", who: "link", distance: 220, height: 90, look_up: 40,
                                glide: true } },
    ] },
  { id: "look", label: "Look at something", art: "ct:look",
    tip: "The camera glides over to look at a spot, then back to Link",
    make: ({ at, link, centre }) => [
      { kind: "camera", clip: { at, seconds: 3, shot: "still", eye: R(offset(link.pos, yawTo(link.pos, centre), -80, 40, 140)),
                                look: R(centre), glide: true } },
      { kind: "camera", clip: { at: round1(at + 3), seconds: 1.5, shot: "follow", who: "link", glide: true } },
    ] },
  { id: "arrival", label: "Big arrival", art: "ct:arrival",
    tip: "Black, a rumble and a flash, music, and the camera rising from low down",
    make: ({ at, centre, size }) => [
      { kind: "screen", clip: { at, seconds: 0.3, do: "fade_out", color: [0, 0, 0] } },
      { kind: "screen", clip: { at: round1(at + 0.5), seconds: 1.5, do: "quake", strength: 6 } },
      { kind: "sound", clip: { at: round1(at + 0.5), seconds: 0, do: "sound", sound: "NA_SE_EV_EARTHQUAKE" } },
      { kind: "screen", clip: { at: round1(at + 2), seconds: 0.4, do: "flash", color: [255, 255, 255] } },
      { kind: "screen", clip: { at: round1(at + 2), seconds: 0.8, do: "fade_in", color: [0, 0, 0] } },
      { kind: "screen", clip: { at: round1(at + 2), seconds: 1.2, do: "shake", strength: 14 } },
      { kind: "sound", clip: { at: round1(at + 2), seconds: 1, do: "music", song: "NA_BGM_MINI_BOSS" } },
      { kind: "camera", clip: { at, seconds: 5, shot: "move", eye: R(offset(centre, 0, size * 0.5, 0, 30)),
                                look: R([centre[0], centre[1] + 60, centre[2]]),
                                to_eye: R(offset(centre, 20, size * 0.6, 0, size * 0.4)),
                                to_look: R(centre), ease: "out", zoom: 50 } },
    ] },
  { id: "surprise", label: "Surprise!", art: "ct:surprise",
    tip: "Link is startled: a gasp, a flash and a close-up",
    make: ({ at }) => [
      { kind: "actor", who: "link", clip: { at, seconds: 1.2, do: "act", act: "startled" } },
      { kind: "sound", clip: { at, seconds: 0, do: "sound", sound: "NA_SE_VO_LI_SURPRISE" } },
      { kind: "screen", clip: { at, seconds: 0.3, do: "flash", color: [255, 255, 255] } },
      { kind: "camera", clip: { at, seconds: 1.6, shot: "face", who: "link", distance: 100, zoom: 45 } },
    ] },
  { id: "black", label: "Fade to black and back", art: "ct:black",
    tip: "The screen goes black for a moment: the time to move people about",
    make: ({ at }) => [
      { kind: "screen", clip: { at, seconds: 1, do: "fade_out", color: [0, 0, 0] } },
      { kind: "screen", clip: { at: round1(at + 1.5), seconds: 1, do: "fade_in", color: [0, 0, 0] } },
    ] },
];

// A recipe put in at time `at`, one step of the undo: its clips' pointers
export function applyRecipe(csPtr, recipe, at, person = null) {
  const p = store.project;
  const cs = obj(store.get(csPtr));
  const si = sceneIndex(p, cs.scene);
  const room = arr(obj(arr(p.scenes)[si]).rooms)[roomIndex(p, si, cs.room)];
  const { box } = roomBounds(room);
  const film = filmAt(p, cs, at);
  const ctx = { p, cs, at: round1(at), person, centre: roomCentre(room), size: Math.max(300, box[2] - box[0], box[3] - box[1]),
                link: film.cast.link, say: (text) => writeMessage(cs.name, text) };
  return store.batch(recipe.label.toLowerCase(), () => {
    const out = [];
    for (const part of recipe.make(ctx)) {
      const ti = ensureTrack(csPtr, part.kind, part.who);
      out.push(join(csPtr, "tracks", ti, "clips", addClip(csPtr, ti, part.clip)));
    }
    return out;
  });
}
