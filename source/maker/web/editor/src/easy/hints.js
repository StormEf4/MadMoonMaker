// Hints (EASY.md, "The screen": the check's problems as a light in the top bar; each in plain words). makerkit's
// diagnostics, {level, code, path, message}, said as a maker would: a table from each code to a sentence that names the
// part, the room and the dungeon in the project's own words (never an id, a pointer, a letter, a flag or a coordinate),
// and where a click on it goes. A code the table lacks falls back to makerkit's own message with its ids and pointers
// taken out. The codes are makerkit's (base.py: a guard's topic and the key, "room.box", or a need's own code,
// "room-touch"), read in maker/makerkit/*.py and parts/*.py, and seen by breaking the samples.
//
//   plainHint(d, project)  {text, level, go: {ptr, focus} | {settings: true} | {dialog}}
//   HintsLight             the top bar's light and its list
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { get } from "../lib/pointer.js";
import { useCheck } from "../checks.js";
import { useKit } from "../kit.js";
import { navigate } from "../nav.js";
import { store } from "../store.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { tipProps } from "../ui/tip.js";
import { nodeAt } from "../app/outline.js";
import { openDialog } from "./state.js";
import { messageWords, pieceWords, plural, pretty, roomName, sceneTitle, talkWords, thingWords,
         wayWords } from "./words.js";

const obj = (v) => (v && typeof v === "object" && !Array.isArray(v) ? v : {});
const arr = (v) => (Array.isArray(v) ? v : []);
const cap = (s) => (s ? s[0].toUpperCase() + s.slice(1) : s);

// What a diagnostic's path is about, in words: {what (its part, "the chest in Entry"), room ("Entry"), scene, kind}
export function subjectOf(path, p) {
  let m;
  const scene = (i) => sceneTitle(p, +i);
  const room = (i, j) => roomName(get(p, `/scenes/${i}/rooms/${j}`), +j);
  if ((m = /^\/scenes\/(\d+)\/rooms\/(\d+)\/put\/(\d+)/.exec(path))) {
    const t = get(p, `/scenes/${m[1]}/rooms/${m[2]}/put/${m[3]}`);
    return { kind: "thing", part: thingWords(t, p), what: `${thingWords(t, p)} in ${room(m[1], m[2])}`,
             room: room(m[1], m[2]), scene: scene(m[1]), value: t };
  }
  if ((m = /^\/scenes\/(\d+)\/rooms\/(\d+)\/pieces\/(\d+)/.exec(path))) {
    const t = get(p, `/scenes/${m[1]}/rooms/${m[2]}/pieces/${m[3]}`);
    return { kind: "piece", part: pieceWords(t), what: `${pieceWords(t)} in ${room(m[1], m[2])}`,
             room: room(m[1], m[2]), scene: scene(m[1]) };
  }
  if ((m = /^\/scenes\/(\d+)\/rooms\/(\d+)\/exits/.exec(path))) {
    return { kind: "exit", what: `a way out of ${room(m[1], m[2])}`, room: room(m[1], m[2]), scene: scene(m[1]) };
  }
  if ((m = /^\/scenes\/(\d+)\/rooms\/(\d+)/.exec(path))) {
    return { kind: "room", what: room(m[1], m[2]), room: room(m[1], m[2]), scene: scene(m[1]) };
  }
  if ((m = /^\/scenes\/(\d+)\/doors\/(\d+)/.exec(path))) {
    const s = get(p, `/scenes/${m[1]}`);
    return { kind: "door", what: wayWords(s, get(p, `/scenes/${m[1]}/doors/${m[2]}`)), scene: scene(m[1]) };
  }
  if ((m = /^\/scenes\/(\d+)\/spawns\/(\d+)/.exec(path))) {
    const sp = obj(get(p, `/scenes/${m[1]}/spawns/${m[2]}`));
    const rooms = arr(get(p, `/scenes/${m[1]}/rooms`));
    const ri = typeof sp.room === "string" ? rooms.findIndex((r) => r && r.name === sp.room) :
      typeof sp.room === "number" ? sp.room : 0;
    const rn = ri >= 0 && rooms[ri] ? roomName(rooms[ri], ri) : pretty(sp.room);
    return { kind: "spawn", what: `a start point in ${rn}`, room: rn, scene: scene(m[1]) };
  }
  if ((m = /^\/scenes\/(\d+)/.exec(path))) return { kind: "scene", what: scene(m[1]), scene: scene(m[1]) };
  if ((m = /^\/text\/([^/]+)/.exec(path))) {
    const name = m[1].replace(/~1/g, "/").replace(/~0/g, "~");
    const w = messageWords(p, name);
    return { kind: "text", what: w ? `the words "${w.length > 42 ? w.slice(0, 40) + "..." : w}"` : "some words" };
  }
  if ((m = /^\/talks\/([^/]+)/.exec(path))) {
    return { kind: "talk", what: talkWords(p, m[1].replace(/~1/g, "/").replace(/~0/g, "~")) };
  }
  if ((m = /^\/items\/(\d+)/.exec(path))) {
    const it = obj(get(p, `/items/${m[1]}`));
    return { kind: "item", what: it.name ? `the item ${it.name}` : "an item" };
  }
  if (/^\/cards\//.test(path)) return { kind: "card", what: "one of the attacks" };
  if (/^\/creatures\//.test(path)) return { kind: "creature", what: "one of your creatures" };
  if (/^\/places\//.test(path)) return { kind: "place", what: "a door in Termina" };
  if (/^\/flags/.test(path)) return { kind: "flag", what: "a connection" };
  if (/^\/start/.test(path)) return { kind: "start", what: "where Link starts" };
  if (/^\/(begin|clock)/.test(path)) return { kind: "begin", what: "how your game begins" };
  if (/^\/link/.test(path)) return { kind: "link", what: "what Link begins with" };
  if (/^\/items$/.test(path)) return { kind: "items", what: "your items" };
  return { kind: "project", what: "your project" };
}

// The quoted names in makerkit's message, in order ("rooms 'entry' and 'gallery' touch": entry, gallery)
const quoted = (msg) => [...String(msg).matchAll(/'([^']+)'/g)].map((x) => pretty(x[1]));
const twoRooms = (msg) => {
  const m = /rooms '([^']+)' and '([^']+)'/.exec(msg);
  return m ? `${pretty(m[1])} and ${pretty(m[2])}` : "Two rooms";
};
const number = (msg, re) => {
  const m = re.exec(msg);
  return m ? +m[1] : null;
};

const METER = {
  heap: (s, over) => over ? `${s.room} is too full: the game can't hold all that's in it. Take something out.` :
    `${s.room} is nearly full. A few more parts and the game can't hold it.`,
  heap_door: (s, over) => over ? `${s.room} and the room next door are too full together: the game can't hold both ` +
    "as Link goes through. Take something out of one." :
    `${s.room} and the room next door are nearly too full together.`,
  objects: (s, over) => over ? `${s.room} has too many different kinds of parts: the game can't hold them all. Use ` +
    "fewer kinds." : `${s.room} has nearly as many different kinds of parts as the game can hold.`,
  object_slots: (s, over) => METER.objects(s, over),
  room_buffer: (s, over) => `${s.scene}'s biggest rooms are ${over ? "too" : "nearly too"} big together.`,
  collision_nodes: (s, over) => `${s.scene} has ${over ? "more ground than" : "nearly as much ground as"} the game ` +
    "can hold. Make some rooms simpler.",
  collision_verts: (s, over) => METER.collision_nodes(s, over),
  rooms_count: (s, over) => `${s.scene} has ${over ? "more rooms than" : "nearly as many rooms as"} the game can hold.`,
  spawns: (s, over) => `${s.scene} has ${over ? "more start points than" : "nearly as many start points as"} the ` +
    "game can hold.",
  exits: (s, over) => `${s.scene} has ${over ? "more ways out than" : "nearly as many ways out as"} the game can hold.`,
  doors: (s, over) => `${s.scene} has ${over ? "more doors than" : "nearly as many doors as"} the game can hold.`,
  items: (s, over, d) => {
    const m = /needs (\d+) of (\d+)/.exec(d.message);
    return over ? "Your project has more items than the game has room for." : m && m[1] === m[2] ?
      `Your project has ${m[1]} items: that's all the game has room for.` :
      "Your project has nearly as many items as the game has room for.";
  },
  flags_kept: (s, over) => `Your project ${over ? "remembers more things than" : "remembers nearly as many things as"} ` +
    "the game can keep.",
  flags_cycle: (s, over) => METER.flags_kept(s, over),
  messages: (s, over) => `Your project has ${over ? "more words than" : "nearly as many words as"} the game can hold.`,
  widest_line: () => "A line of words is nearly too wide for its box.",
  scenes_count: (s, over) => `Your project has ${over ? "more dungeons than" : "nearly as many dungeons as"} the game ` +
    "can hold.",
};

// Each code's sentence: (d, s (its subject), p (the project)) => words
const TABLE = {
  // Rooms, and the ways between them
  "room-touch": (d) => `${twoRooms(d.message)} touch, but there's no door between them. Add a door there, or move ` +
    "one of them a step away.",
  "room-overlap": (d) => `${twoRooms(d.message)} overlap. Move one of them on the map.`,
  "door-apart": (d, s) => `${cap(s.what)} joins rooms that don't touch. Move the rooms together on the map, or take ` +
    "the door away.",
  "door-floors": (d, s) => `The floor isn't the same height on both sides of ${s.what}. Make the floors meet there.`,
  "door-floor": (d, s) => /slope|stairs|pit/.test(d.message) ?
    `${cap(s.what)} needs flat floor on both sides, not a slope or a pit.` : /water|exit/.test(d.message) ?
    `${cap(s.what)} needs dry floor on both sides.` : `${cap(s.what)} needs floor on both sides.`,
  "door-tall": (d, s) => `The ceiling is too low for ${s.what}. Make the room taller.`,
  "door-cliff": (d, s) => `A door in ${s.room} opens onto a drop or a slope. Give it flat floor in front.`,
  "door.at": (d, s) => /too near the end/.test(d.message) ? `${cap(s.what)} is too near a corner. Slide it along ` +
    "the wall." : `${cap(s.what)} isn't on the wall the two rooms share. Slide it back onto it.`,
  "door.lock": (d, s) => /only a shutter/.test(d.message) ? `Only bars open on a switch or when a room is cleared: ` +
    `make ${s.what} bars.` : /boss door/.test(d.message) ? `${cap(s.what)} needs the boss key to open.` :
    `${cap(s.what)} has a lock it can't have. Connect it again.`,
  "door.rooms": (d, s) => /itself/.test(d.message) ? `A door joins a room to itself. Take it away.` :
    `${cap(s.what)} needs a room on each side.`,
  "room-unknown": (d) => `A door leads to a room that's gone (${quoted(d.message).slice(-1)[0] || "a room"}). Take ` +
    "it away, or draw it again on the map.",
  "room-twice": (d, s) => `Two rooms in ${s.scene} have the same name. Give one another name.`,
  "rooms-count": (d, s) => `${s.what} needs at least one room, and at most 32.`,
  "too-many-rooms": (d, s) => `${s.what} has more rooms than the game takes.`,
  "too-many-doors": (d, s) => `${s.what} has more doors than the game takes.`,
  "too-many-exits": (d, s) => `${s.what} has more ways out than the game takes.`,
  "headroom": (d, s) => `A floor in ${s.room} is too close to the ceiling. Make the room taller, or that floor lower.`,
  "too-steep": (d, s) => `A slope or stairs in ${s.room} is too steep to walk up. Make it longer.`,
  "water-no-way-out": (d, s) => `The water in ${s.room} has no way out: Link couldn't climb out. Put a floor beside ` +
    "it, near the water's top.",
  "water-under": (d, s) => `The water in ${s.room} is under its floor. Raise the water.`,
  "legend-missing": (d, s) => `Part of ${s.room}'s floor is painted with a ground that's gone. Paint it again.`,
  "cells-width": (d, s) => `${s.room}'s floor plan has rows of different lengths. Paint its edge again.`,
  "brush-form": (d, s) => `A ground in ${s.room} isn't one the game can make. Paint it again.`,
  "room.box": (d, s) => /wide and deep/.test(d.message) ? `${s.room} is too small or too big: make it at least a ` +
    "little wider and deeper, and no bigger than the game takes." : `${s.room}'s size can't be read. Size it again.`,
  "room.cells": (d, s) => /no cells/.test(d.message) ? `${s.room} has no floor at all. Paint some floor.` :
    /at most/.test(d.message) ? `${s.room} is bigger than the game takes. Make it smaller.` :
    `${s.room}'s floor plan can't be read. Paint it again.`,
  "room.height": (d, s) => {
    const m = /from (-?\d+) to (-?\d+)/.exec(d.message);
    return `${s.room}'s height (up to its ceiling) is ${m ? `${m[1]} to ${m[2]}` : "out of the game's reach"}. ` +
      "Set it again in the Room button's box.";
  },
  "room-form": (d, s) => `${cap(s.what)} can't be read. Draw it again, or take it away.`,

  // Parts put in a room, and scenery
  "cell-no-floor": (d, s) => `${cap(s.what)} is on a spot with no floor (a pit, a wall or outside the room). Move it ` +
    "onto the floor.",
  "wall-none": (d, s) => `${cap(s.what)} hangs on a wall, and there's none behind it. Turn it, or move it beside a wall.`,
  "wall-cell": (d, s) => `${cap(s.what)} hangs on a wall. Put it on a square beside one.`,
  "path-form": (d, s) => `${cap(s.what)} has a path that goes nowhere. Give it a stop to go to.`,
  "moves-flag": (d, s) => `${cap(s.what)} is set to move, and nothing sets it off. Connect it to a switch.`,
  "moves-still": (d, s) => `${cap(s.what)} is set to start moving, and it has no way of moving. Choose one.`,
  "moves-path": (d, s) => `${cap(s.what)} goes along a path: as it's set off it only starts, or goes away.`,
  "model-needed": (d, s) => `${cap(s.what)} needs a model of the game's to do that. Choose what it looks like.`,
  "switch-hold": (d, s) => `${cap(s.what)} can't pop back up: only a switch on the floor can. Choose how it works again.`,
  "switch-big": (d, s) => `${cap(s.what)} can't be big: only a switch on the floor can.`,
  "pos-outside": (d, s) => s.kind === "spawn" ? `${cap(s.what)} is outside the room's floor, or too near a wall. ` +
    "Move it in." : `${cap(s.what)} is outside the room's floor. Move it in.`,
  "piece-floor": (d, s) => `${cap(s.what)} needs flat, dry floor under it. Move it.`,
  "piece-in-way": (d, s) => `${cap(s.what)} stands in a doorway. Move it away from the door.`,
  "piece-outside": (d, s) => `${cap(s.what)} reaches past the room's floor. Move it in, or make it smaller.`,
  "piece-key": (d, s) => `${cap(s.what)} has a setting it can't have. Set it again.`,
  "spawn-on-exit": (d, s) => `${cap(s.what)} stands on a way out. Move it.`,
  "spawns-count": (d, s) => /0 spawns|1 to/.test(d.message) ? `${s.what} needs a start point: where Link comes in.` :
    `${s.what} has more start points than the game takes.`,
  "entrance-spawn": (d, s) => s.kind === "start" ? "Where Link starts is gone. Choose it again in your project's " +
    "settings." : `${cap(s.what)} leads to a start point that's gone. Choose it again.`,
  begin: () => "How your game begins isn't one of the ways it can. Choose it again in your project's settings.",
  "begin-scene": () => "Your game begins in your dungeon, and there's no room in it yet. Add one.",
  clock: () => "How time goes isn't one of the ways it can. Choose it again in your project's settings.",
  "scene-unknown": (d, s) => s.kind === "start" ? "Link starts in a dungeon that's gone. Choose where he starts in " +
    "your project's settings." : `${cap(s.what)} leads to a dungeon that's gone. Choose it again.`,
  "gi-unknown": (d, s) => `${cap(s.what)} holds something it can't. Choose what it holds again.`,
  "chest-flag": (d, s) => `${s.scene} has more chests than the game can remember. Take one away.`,
  "switch-flag": (d, s) => `${cap(s.what)} has lost its connection. Connect it again.`,
  "collectible-flag": (d, s) => `${cap(s.what)} can't be remembered: ${s.scene} has too many parts that are. ` +
    "Take one away.",
  "flag-unknown": (d, s) => `${cap(s.what)} is connected to something that's gone. Connect it again.`,
  "flag-range": (d, s) => `${cap(s.what)} has a connection the game can't keep. Connect it again.`,
  "flag-form": (d, s) => `${cap(s.what)} has a connection that can't be read. Connect it again.`,
  "flag-twice": () => "Two connections have the same name. Rename one in advanced mode.",
  "too-many-flags": () => "Your project remembers more things than the game can keep. Take some connections away.",
  "dungeon-only": (d, s) => `${cap(s.part || s.what)} goes only in a dungeon, and ${s.scene} isn't one.`,
  "maker-scene-only": (d, s) => `${cap(s.part || s.what)} goes only in your own dungeons.`,
  "clear-no-enemy": (d, s) => `${s.room}'s bars open when its enemies are beaten, but it has none. Add an enemy, or ` +
    "open them another way.",
  "enemy.enemy": (d, s) => `${cap(s.what)} isn't an enemy the game can put here. Choose another.`,
  "person.look": (d, s) => `${cap(s.part || s.what)}'s look isn't one the game has. Choose another look.`,
  "kind-unknown": (d, s) => `${cap(s.what)} isn't a part the game can make. Take it away.`,
  "put-form": (d, s) => `${cap(s.what)} can't be read. Take it away and put it again.`,
  "pos-form": (d, s) => `${cap(s.what)} has no spot. Move it onto the floor.`,
  "event.inside": (d, s) => `The area of ${s.what} can't be read. Draw it again.`,

  // People, conversations, words
  "talk-unknown": (d, s) => `${cap(s.part || s.what)}'s conversation is gone. Write a new one.`,
  "talk-bad": (d, s) => `${cap(s.part || s.what)}'s conversation has a problem of its own: see its other hint.`,
  "talk-long": (d, s) => `${cap(s.what)} is too long for the game. Make it shorter.`,
  "talk-node": (d, s) => `A line of ${s.what} can't be read. Write it again.`,
  "node-unknown": (d, s) => `${cap(s.what)} goes on to a line that's gone.`,
  "ask-choices": (d, s) => `A question in ${s.what} needs its answers on its last lines.`,
  "message-unknown": (d, s) => `${cap(s.what)} says words that are gone. Write them again.`,
  "shop-items": (d, s) => `${cap(s.part || s.what)}'s shop needs at least one thing to sell, and not too many.`,
  "shop-text": (d, s) => `${cap(s.part || s.what)}'s shop needs words with three answers: buy, something else, ` +
    "no thanks.",
  "shop-none": (d, s) => `${cap(s.what)} sends Link to a shop there isn't.`,
  "item-unknown": (d, s) => `${cap(s.what)} gives or needs an item that's gone. Choose it again.`,
  "text-width": (d) => {
    const m = /the line "([^"]*)"/.exec(d.message);
    const w = m ? m[1].replace(/\{[^}]*\}/g, "") : "";
    return w ? `The line "${w.length > 46 ? w.slice(0, 44) + "..." : w}" is too wide for its box. Break it into ` +
      "two lines." : "A line of words is too wide for its box. Break it into two lines.";
  },
  "text-lines": (d, s) => `${cap(s.what)} has too many lines for one box. Start a new box.`,
  "text-letter": (d, s) => `${cap(s.what)} has a letter the game can't show. Keep to plain letters.`,
  "text-long": (d, s) => `${cap(s.what)} is too long for the game. Make it shorter.`,
  "text-choices": (d, s) => `The answers of ${s.what} go on its last lines.`,
  "text-mark": (d, s) => `${cap(s.what)} has a mark the game can't read. Write it again.`,
  "message-twice": () => "Two words have the same name. Rename one in advanced mode.",
  "too-many-messages": () => "Your project has more words than the game can hold.",

  // The boss and its attacks; items
  "fighter-unknown": (d, s) => `${cap(s.part || s.what)} is made as a creature the maker hasn't got. Choose its body again.`,
  "creature-unknown": (d, s) => `${cap(s.part || s.what)} is one of your creatures that's gone. Choose another.`,
  "creature-bodiless": (d, s) => `${cap(s.part || s.what)} has no body yet: choose one.`,
  "never-down": (d, s) => `${cap(s.part || s.what)} is only hurt once it's knocked down, but nothing knocks it down. ` +
    "Choose what does.",
  "summon-deep": (d, s) => `${cap(s.part || s.what)} calls creatures that call creatures that call creatures: have the ` +
    "last ones call nobody.",
  "card-anim": (d, s) => `${cap(s.part || s.what)} has a move its new body doesn't know, so it does its usual one.`,
  "card-unknown": (d, s) => `${cap(s.part || "the boss")} in ${s.room} uses an attack that's gone. Choose its attacks ` +
    "again.",
  "card-bad": (d, s) => `An attack of ${s.part || "the boss"} in ${s.room} has a problem of its own: see its hint.`,
  "deck-weights": (d, s) => `${cap(s.part || "the boss")} in ${s.room} has too many attacks in one stage. Make some ` +
    "rarer.",
  "title-box": (d, s) => `${cap(s.part || "the boss")}'s name card must use the title box.`,
  // (the game's own fights)
  "fight-alone": (d, s) => `${s.room} has two bosses, and one of the game's own has its room to itself. Put one of ` +
    "them in another room.",
  "fight-own": (d, s) => `${cap(s.what)} fights as in the game, and has a setting only a boss of your own takes. ` +
    "Choose its fight again.",
  "fight-places": (d, s) => `${s.scene} has two big bosses, and a dungeon has room for one of the game's own big ` +
    "fights. Put one of them in another dungeon.",
  "fight-floor": (d, s) => `${cap(s.what)} has no floor to stand on there. Move it onto the floor.`,
  "fight-room": (d, s) => `${cap(s.what)} needs room for its stands round it. Move it to the middle of a wider room, ` +
    "or give it stands and put them where you like.",
  "fight-needs": (d, s) => `${cap(s.part || s.what)} can't be beaten without ${
    (/without (.+?), and nothing/.exec(d.message) || [])[1] || "something Link hasn't got"}, and nothing here gives ` +
    "Link that. Let him begin with it, or put it in a chest.",
  "fight-sky": (d, s) => `${cap(s.part || s.what)} fights in a sandstorm under the open sky. ${s.scene} has none: bring ` +
    "in its own room, and it has both.",
  "fight-low": (d, s) => `The ceiling of ${s.room} is low for ${s.part || "its boss"}: the fight may go through it. ` +
    "Make the room taller.",
  "fight-narrow": (d, s) => `${s.room} is small for ${s.part || "its boss"}'s fight. A bigger room suits it.`,
  "fight-shape": (d, s) => `${cap(s.part || s.what)}'s fight is made for a room of its own: ${
    (/its own shape: (.+?)\. This one/.exec(d.message) || [])[1] || "this one is another shape"}. Bring that room in.`,

  "fight-pool": (d, s) => `${cap(s.part || "Morpha")} lives in the water of its pool, and ${s.room} has none. Give it a ` +
    "pool, or bring in its own room.",

  // Ocarina of Time's creatures
  "no-water": (d, s) => `${cap(s.what)} lives in water, and there's none there. Put it on a pool.`,
  "no-hands": (d, s) => `${cap(s.what)} stays in the ground until one of its hands has hold of Link. Put a few of its ` +
    "hands round it.",
  "no-path": (d, s) => `${cap(s.what)} doesn't go along a path. Choose its kind again.`,
  "too-many-paths": (d, s) => `${cap(s.what)} can't follow its path: too many other things in ${s.scene} go along one. ` +
    "Take some of theirs away.",

  // What Link begins with
  "link-form": () => "What Link begins with can't be read. Choose it again.",
  "link-unknown": (d) => `Link begins with something there isn't${quoted(d.message).length ? ` (${
    quoted(d.message).slice(-1)[0]})` : ""}. Choose again what he begins with.`,
  "link-number": (d) => `${cap(String(d.message).split(":")[0].replace(/^.*?\b(how many|Link's)/, "$1"))} isn't a ` +
    "number it can be. Choose it again.",
  "link-magic": (d) => `Link has no magic, and here he may find what uses it: ${
    (/come to have (.+?), and he has/.exec(d.message) || [])[1] || "something"}. Let him begin with a magic meter.`,
  "link-bow": () => "Link begins with fire, ice or light arrows and no bow. Give him the bow too.",
  "link-bottles": () => "Link begins with more bottles than he can carry. Take one away.",
  "link-buttons": () => "One of Link's C buttons has something he doesn't begin with. Choose his buttons again.",
  "too-many-items": (d) => {
    const n = number(d.message, /has (\d+) items/), most = number(d.message, /room for (\d+)/);
    return n && most ? `Your project has ${n} items: the game has room for ${most}. Take one away.` :
      "Your project has more items than the game has room for.";
  },
  "item-twice": () => "Two items have the same name. Rename one.",
  "icon-unknown": (d, s) => `${cap(s.what)}'s picture isn't one the game has. Choose or paint another.`,
  "item": (d, s) => /characters at most|pixels wide/.test(d.message) ? `${cap(s.what)}'s name is too long. Make it ` +
    "shorter." : /plain letters/.test(d.message) ? `${cap(s.what)}'s name has a letter the game can't show.` :
    `${cap(s.what)} has a setting it can't have. Set it again.`,

  // The game's own places, the project
  "game-scene-unknown": (d, s) => `${cap(s.what)} is in a place of the game's that isn't there. Choose it again.`,
  "game-room-unknown": (d, s) => `${cap(s.what)} is in a room of the game's that isn't there. Choose it again.`,
  "too-many-places": () => "Too many doors and changes in one place of Termina. Take one away.",
  "oot-none": () => "Some of what you used is from Ocarina of Time. Choose your copy of that game too, and it goes into " +
    "your dungeon.",
  "oot-many": (d) => (/song/.test(d.message) ? "Your project uses more of Ocarina of Time's songs than it can hold. " +
    "Use some of them again instead." : /creatures/.test(d.message) ? "Your project uses more of Ocarina of Time's " +
    "creatures than it can hold. Use some of them again instead." : "Your project uses more of Ocarina of Time's models " +
    "than it can hold: 48 different ones. Use some of them again instead."),
  "too-many-scenes": () => "Your project has more dungeons than the game can hold.",
  "unknown-key": (d, s) => `${cap(s.what)} has a setting the editor doesn't know: it's left out of your game.`,
  "runtime-old": (d, s) => `${cap(s.what)} needs a newer MadMoonMaker than this one.`,
};

// makerkit's own message with its ids, pointers and places taken out: for a code the table lacks
export function cleanMessage(msg) {
  let t = String(msg || "");
  // its place first: "scene 'keep', room 'entry', its put 0: ..." (up to the first ": " after it)
  t = t.replace(/^(?:scene|message|talk|item|place|flag|card|the project's|the meter|internal)\b[^:]*?:\s+/, "");
  t = t.replace(/\b(?:GI|ACTOR|OBJECT|ITEM|SCENE|ENTR|NA_BGM|EN|MOD|MODPLACE)_[A-Z0-9_]+\b/g, "")
    .replace(/\{[^{}]*\}/g, "")
    .replace(/(?:^|\s)\/[\w~-]+(?:\/[\w~-]+)+/g, " ")
    .replace(/\s*\([^()]*(?:\d|_|\.py|\[|")[^()]*\)/g, "")
    .replace(/\b(?:put|spawn|door|node|phase|card|cell|row) \d+\b/g, (w) => w.split(" ")[0])
    .replace(/'([^']+)'/g, (_, w) => pretty(w))
    .replace(/\b[a-z]+_[a-z_]+\b/g, (w) => w.replace(/_/g, " "))
    .replace(/\s+([,.:;])/g, "$1").replace(/[,:;]\s*$/, "").replace(/\s{2,}/g, " ").trim();
  if (!t) return "Something here needs a fix.";
  t = cap(t);
  return /[.!?]$/.test(t) ? t : t + ".";
}

// Where a hint's click goes: the part's room (the room view chooses the part), the map for a door or the dungeon,
// the project's settings for its start, what Link begins with for that, or the nearest thing of its own (advanced's goTo)
export function hintGo(path, p) {
  path = path || "";
  let m;
  if (/^\/link(\/|$)/.test(path)) return { dialog: "link" };
  if (/^\/(start|name|about|begin|clock)(\/|$)/.test(path) || path === "") return { settings: true };
  if ((m = /^(\/scenes\/\d+\/rooms\/\d+)(\/|$)/.exec(path))) return { ptr: m[1], focus: path };
  if ((m = /^\/scenes\/(\d+)\/spawns\/(\d+)/.exec(path))) {
    const sp = obj(get(p, `/scenes/${m[1]}/spawns/${m[2]}`));
    const rooms = arr(get(p, `/scenes/${m[1]}/rooms`));
    const ri = typeof sp.room === "string" ? rooms.findIndex((r) => r && r.name === sp.room) :
      typeof sp.room === "number" ? sp.room : 0;
    if (ri >= 0 && rooms[ri]) return { ptr: `/scenes/${m[1]}/rooms/${ri}`, focus: path };
    return { ptr: `/scenes/${m[1]}`, focus: path };
  }
  if ((m = /^(\/scenes\/\d+)(\/|$)/.exec(path))) return { ptr: m[1], focus: path };
  let at = path;
  while (at !== "" && !nodeAt(at, p)) at = at.slice(0, at.lastIndexOf("/"));
  return at === "" ? { settings: true } : { ptr: at, focus: path };
}

export function plainHint(d, p) {
  const s = subjectOf(d.path || "", p);
  const code = d.code || "";
  let text = null;
  try {
    if (code.startsWith("meter.")) {
      const f = METER[code.slice(6)];
      text = f ? f({ ...s, room: s.room || s.what, scene: s.scene || "Your dungeon" }, d.level === "error", d) : null;
    } else if (TABLE[code]) text = TABLE[code](d, s, p);
    else if (TABLE[code.split(".")[0]] && code.includes(".")) text = null;  // (a topic's other keys: the fallback)
  } catch (e) {
    text = null;
  }
  if (!text) {
    const clean = cleanMessage(d.message);
    text = s.kind === "project" || s.kind === "items" ? clean : `${cap(s.what)}: ${clean[0].toLowerCase()}${clean.slice(1)}`;
  }
  return { text, level: d.level === "error" ? "error" : "warning", code, path: d.path,
           go: code === "oot-none" ? { dialog: "rom" } : hintGo(d.path, p) };
}

export function goHint(h) {
  sfx("pick");
  if (h.go.settings) openDialog("settings", { focus: h.path });
  else if (h.go.dialog) openDialog(h.go.dialog);
  else navigate(h.go.ptr, { focus: h.go.focus });
}

// A hint as a button that goes where it's about: its picture, its words, and Show me (onGo first: a list or a view
// put away). The hints light's list, Build's and Play's things to fix
export function HintButton({ h, onGo, cls = "ez-hint" }) {
  return html`<button type="button" class=${cls + " " + h.level} data-code=${h.code} data-path=${h.path}
    onClick=${() => {
      if (onGo) onGo();
      goHint(h);
    }}><${Art} name=${h.level === "error" ? "ui:hint-error" : "ui:hint-warn"} size=${22} /><span>${h.text}</span>
    <span class="ez-hint-go" aria-hidden="true">Show me</span></button>`;
}

// The hints of the check that's shown: errors first (Ocarina of Time's missing copy said once, not for each of its models)
export function hintsOf(result, p) {
  const all = arr(result && result.diagnostics).filter((d, i, l) => d.code !== "oot-none" ||
    l.findIndex((e) => e.code === "oot-none") === i);
  const out = all.map((d) => plainHint(d, p));
  return out.filter((h) => h.level === "error").concat(out.filter((h) => h.level !== "error"));
}

// The top bar's light: "All good", or "2 hints" (amber for warnings, red with an error); a click lists them
export function HintsLight() {
  const kit = useKit();
  const c = useCheck();
  const [open, setOpen] = useState(false);
  const box = useRef(null);
  const before = useRef(0);
  const r = c.result;
  const hints = r ? hintsOf(r, store.project) : [];
  const errors = hints.filter((h) => h.level === "error").length;
  useEffect(() => {  // (a new hint after a change: a little sound)
    if (r && hints.length > before.current && c.count > 1) sfx("hint");
    before.current = hints.length;
  }, [r]);
  useEffect(() => {
    if (!open) return undefined;
    const away = (e) => box.current && !box.current.contains(e.target) && setOpen(false);
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", away);
    document.addEventListener("keydown", esc);
    return () => {
      document.removeEventListener("pointerdown", away);
      document.removeEventListener("keydown", esc);
    };
  }, [open]);
  let state, label, tip;
  if (kit.state === "loading") [state, label, tip] = ["wait", "Getting ready", "MadMoonMaker is starting up."];
  else if (kit.state === "failed") [state, label, tip] = ["error", "Not ready", "MadMoonMaker couldn't start: " + kit.error];
  else if (!r) [state, label, tip] = ["wait", "Checking", "Looking over your dungeon..."];
  else if (r.internal) [state, label, tip] = ["error", "Stuck", "The check stopped: " + cleanMessage(r.error)];
  else if (!hints.length) [state, label, tip] = ["good", "All good", "Nothing to fix: your game can be built."];
  else {
    state = errors ? "error" : "warn";
    label = plural(hints.length, "hint");
    tip = errors ? `${plural(errors, "thing")} to fix before your game can be built. Click to see.` :
      "Things worth a look: your game can still be built. Click to see.";
  }
  const busy = c.running || c.waiting;
  return html`<div class="ez-hints" ref=${box}>
    <button type="button" id="ez-hints" class=${`ez-light ${state}${busy ? " busy" : ""}`} data-state=${state}
      data-count=${hints.length} aria-expanded=${open} aria-haspopup="dialog"
      onClick=${() => hints.length && setOpen(!open)} ...${tipProps(tip)}>
      <span class="ez-lamp" aria-hidden="true"></span><span class="ez-light-label">${label}</span></button>
    ${open && hints.length ? html`<div class="ez-pop ez-hint-list" role="dialog" aria-label="hints">
      <header><b>${errors ? `${plural(errors, "thing")} to fix` : "Worth a look"}</b>
        <span>${errors ? `Your game can be built once ${errors === 1 ? "it's" : "they're"} fixed.` :
          "Your game can still be built."}</span></header>
      <ul>${hints.map((h, i) => html`<li key=${i}><${HintButton} h=${h} onGo=${() => setOpen(false)} /></li>`)}</ul>
    </div>` : null}
  </div>`;
}

