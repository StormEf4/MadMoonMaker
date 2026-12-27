// An enemy put in a room made another, or another kind of its own (the bubble's choices, and the inspector's): what's
// only the old one's is left out, what the new one can't do without is put in. enemyAs(room, t, enemy, variant) answers
// the thing to put in its place, or the words that say why it can't be.
import { pathFor } from "../rooms/paths.js";
import { isGrid, isHung, nearestWall, standsAt } from "../rooms/spots.js";
import { ENEMIES, ON_WALL, goesAlong } from "./enemies.js";

export function enemyAs(room, t, enemy, variant = undefined) {
  const { variant: was, ...next } = { ...t, enemy };
  if (variant !== undefined && variant !== ENEMIES[enemy].variants[0][0]) next.variant = variant;
  if (ENEMIES[enemy].wall && !isHung(next)) {
    const at = isGrid(room) && next.cell && standsAt(room, next), wall = at && nearestWall(room, next.cell, [at.x, at.z]);
    if (!wall) return "It clings to a wall: put it beside one first";
    Object.assign(next, { on: "wall", yaw: wall[2], raise: ON_WALL });
  } else if (!ENEMIES[enemy].wall && ENEMIES[t.enemy] && ENEMIES[t.enemy].wall) {
    delete next.on;
    delete next.raise;
  }
  if (!goesAlong(next)) delete next.path;
  else if (!next.path) {  // (with nowhere to go it goes to and fro, the way it looks: parts/puzzles.py's flight)
    const path = pathFor(room, next);
    if (path) next.path = path;
  }
  return next;
}
