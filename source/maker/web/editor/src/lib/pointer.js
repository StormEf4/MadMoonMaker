// JSON Pointers (RFC 6901): every place in the project is one, the same paths makerkit's diagnostics carry
// (DESIGN.md, "Where things are"). "" is the whole project; "/scenes/0/rooms/2" a room.

export const esc = (key) => String(key).replace(/~/g, "~0").replace(/\//g, "~1");
export const unesc = (key) => key.replace(/~1/g, "/").replace(/~0/g, "~");

export function parse(ptr) {
  if (!ptr) return [];
  if (ptr[0] !== "/") throw new Error(`"${ptr}" isn't a JSON Pointer`);
  return ptr.slice(1).split("/").map(unesc);
}

export const join = (ptr, ...keys) => ptr + keys.map((k) => "/" + esc(k)).join("");
export const parent = (ptr) => ptr.slice(0, Math.max(0, ptr.lastIndexOf("/")));
export const last = (ptr) => unesc(ptr.slice(ptr.lastIndexOf("/") + 1));
// Whether ptr is prefix itself or under it
export const under = (ptr, prefix) => prefix === "" || ptr === prefix || ptr.startsWith(prefix + "/");

const own = (o, k) => Object.prototype.hasOwnProperty.call(o, k);

export function get(root, ptr) {
  let v = root;
  for (const k of parse(ptr)) {
    if (v === null || typeof v !== "object") return undefined;
    if (Array.isArray(v)) v = /^\d+$/.test(k) ? v[+k] : undefined;
    else v = own(v, k) ? v[k] : undefined;
  }
  return v;
}

export const has = (root, ptr) => {
  if (ptr === "") return root !== undefined;
  const p = get(root, parent(ptr));
  const k = last(ptr);
  if (Array.isArray(p)) return /^\d+$/.test(k) && +k < p.length;
  return p !== null && typeof p === "object" && own(p, k);
};

// The immutable changes: each copies the objects on its path and nothing else, so a part compares by identity
function along(node, keys, i, fn) {
  if (i === keys.length) return fn(node);
  const k = keys[i];
  if (Array.isArray(node)) {
    if (!/^\d+$/.test(k) || +k >= node.length) throw new Error(`no item ${k} of a list of ${node.length}`);
    const copy = node.slice();
    copy[+k] = along(node[+k], keys, i + 1, fn);
    return copy;
  }
  if (node !== null && typeof node === "object") {
    if (i + 1 < keys.length && !own(node, k)) throw new Error(`no "${k}" here`);
    return { ...node, [k]: along(node[k], keys, i + 1, fn) };  // (a key kept in its place; a new one at the end)
  }
  throw new Error(`"${keys.slice(0, i).join("/")}" isn't a list or a group of fields`);
}

export const setIn = (root, ptr, value) => (ptr === "" ? value : along(root, parse(ptr), 0, () => value));

function inParent(root, ptr, fn) {
  if (ptr === "") throw new Error("the whole project has no place in a list");
  const keys = parse(ptr);
  const k = keys.pop();
  return along(root, keys, 0, (p) => fn(p, k));
}

// Into a list at the pointer's index ("-": its end), or a new key of a group
export const insertIn = (root, ptr, value) => inParent(root, ptr, (p, k) => {
  if (Array.isArray(p)) {
    const i = k === "-" ? p.length : +k;
    if (!(i >= 0 && i <= p.length)) throw new Error(`no place ${k} in a list of ${p.length}`);
    return [...p.slice(0, i), value, ...p.slice(i)];
  }
  return { ...p, [k]: value };
});

export const removeIn = (root, ptr) => inParent(root, ptr, (p, k) => {
  if (Array.isArray(p)) return p.filter((_, i) => i !== +k);
  const copy = { ...p };
  delete copy[k];
  return copy;
});

// A key of a group renamed where it is (the group's order kept)
export const renameIn = (root, ptr, key) => inParent(root, ptr, (p, k) => {
  if (Array.isArray(p) || own(p, key)) throw new Error(`"${key}" is taken`);
  return Object.fromEntries(Object.entries(p).map(([a, v]) => [a === k ? key : a, v]));
});

// Deep equality with the keys' order (a project saved and opened again is the same, key for key)
export function same(a, b) {
  if (a === b) return true;
  if (typeof a !== "object" || typeof b !== "object" || a === null || b === null) return false;
  if (Array.isArray(a) !== Array.isArray(b)) return false;
  const ka = Object.keys(a), kb = Object.keys(b);
  return ka.length === kb.length && ka.every((k, i) => k === kb[i] && same(a[k], b[k]));
}
