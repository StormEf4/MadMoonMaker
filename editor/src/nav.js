// Where the maker is (DESIGN.md, "The contract": nav.js). The route is the pointer the middle view shows, kept as the
// address's hash (#/scenes/0/rooms/2), and `focus` a field in it to go to and mark (a problem's place). The
// selection is the one thing the inspector shows.
//
//   navigate(ptr, {focus, replace}), useRoute() (the pointer shown), useRouteState() ({ptr, focus, seq}),
//   currentRoute(), onRoute(fn); select(ptr), useSelection() (the pointer chosen, or null), currentSelection()
import { useLayoutEffect, useReducer } from "./lib/html.js";

const routeListeners = new Set();
const selectListeners = new Set();

const fromHash = () => {
  try {
    return decodeURI(location.hash.slice(1));
  } catch (e) {
    return "";
  }
};
const toHash = (ptr) => "#" + encodeURI(ptr);

let route = { ptr: fromHash(), focus: null, seq: 0 };
let selection = null;

function emitRoute() {
  for (const fn of [...routeListeners]) fn(route);
}

export function navigate(ptr, { focus = null, replace = false } = {}) {
  route = { ptr, focus, seq: route.seq + 1 };
  if (location.hash !== toHash(ptr) && !(ptr === "" && !location.hash)) {
    history[replace ? "replaceState" : "pushState"](null, "", ptr === "" ? location.pathname + location.search :
      toHash(ptr));
  }
  if (selection !== null && !selection.startsWith(ptr + "/")) select(null);
  emitRoute();
}

window.addEventListener("popstate", () => {
  route = { ptr: fromHash(), focus: null, seq: route.seq + 1 };
  emitRoute();
});

export const currentRoute = () => route;

// The route: {ptr, focus, seq} (seq counts the navigations, so going to the same place again marks its field again)
export function useRouteState() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    routeListeners.add(force);
    return () => routeListeners.delete(force);
  }, []);
  return route;
}

// The pointer shown
export const useRoute = () => useRouteState().ptr;

export function onRoute(fn) {
  routeListeners.add(fn);
  return () => routeListeners.delete(fn);
}

export function select(ptr) {
  if (ptr === selection) return;
  selection = ptr;
  for (const fn of [...selectListeners]) fn(selection);
}

export const currentSelection = () => selection;

export function useSelection() {
  const [, force] = useReducer((n) => n + 1, 0);
  useLayoutEffect(() => {
    selectListeners.add(force);
    return () => selectListeners.delete(force);
  }, []);
  return selection;
}
