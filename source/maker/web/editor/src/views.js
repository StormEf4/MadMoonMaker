// The registries (DESIGN.md, "The contract": views.js). A part registers its views and inspectors in its own
// src/<part>/index.js, imported by one line of src/parts.js.
//
//   registerView({id, match, priority, component}): the middle view for a pointer. match(ptr) answers its params (an
//     object) or null; of those that match, the highest priority wins. component gets {ptr, params}.
//   registerInspector({id, match, priority, component}): the inspector for the thing chosen in a view.
//     match(ptr, value) answers its params or null; component gets {ptr, value, params}.
//
// The shell's own, the schema form, match every pointer at priority 0 (src/app/formview.js).

const views = [];
const inspectors = [];

function add(list, entry) {
  if (!entry || !entry.id || typeof entry.match !== "function" || !entry.component) {
    throw new Error("a view or inspector needs an id, a match function and a component");
  }
  const i = list.findIndex((e) => e.id === entry.id);
  if (i !== -1) list.splice(i, 1);
  list.push({ priority: 0, ...entry });
  list.sort((a, b) => b.priority - a.priority);  // (a stable sort: the first registered wins a tie)
}

function find(list, ...args) {
  for (const entry of list) {
    let params = null;
    try {
      params = entry.match(...args);
    } catch (e) {
      console.error(`the ${entry.id} view's match failed:`, e);
    }
    if (params) return { entry, params };
  }
  return null;
}

export const registerView = (entry) => add(views, entry);
export const registerInspector = (entry) => add(inspectors, entry);
export const viewFor = (ptr) => find(views, ptr);
export const inspectorFor = (ptr, value) => find(inspectors, ptr, value);
export const registered = () => ({ views: views.map((v) => v.id), inspectors: inspectors.map((v) => v.id) });
