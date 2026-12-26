// What the connect lane's overlays share in a room: the Connect gesture going on ({si, ri, cause}: the plan shows what
// the cause can change, a click on one connects them) and what's chosen that isn't a part (a room's "all beaten", a
// connection's knob).
import { useEffect, useState } from "../lib/html.js";

let state = { connecting: null, focus: null };
const subs = new Set();

export const wires = {
  get: () => state,
  set(changes) {
    state = { ...state, ...changes };
    for (const f of [...subs]) f(state);
  },
};

export function useWires() {
  const [s, set] = useState(state);
  useEffect(() => {
    set(state);
    subs.add(set);
    return () => subs.delete(set);
  }, []);
  return s;
}
