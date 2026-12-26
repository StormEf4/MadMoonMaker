// One part of something drawn as the games' models (stand.js, props/looks.js): which model, how it looks there and where
// it stands in it, and how its node is set by that.
//
//   at(id, look)                        a model as it is
//   one(id, look, where, size, turn)    where it stands (the world's units), how it's turned there (degrees, the game's
//     order: about z, x, then y) and how big, times its own size (one number, or [wide, tall, deep]). A look here may say
//     what only the game's actor gives a model: "wears" {a segment: a texture's address}, "prim" and "env" (its two
//     colours), "flat" (a picture, unlit), "cloud" (seen through, unlit), "flow" (how far each of its textures moves a
//     frame)
export const at = (id, look) => ({ id, look });
export const one = (id, look = null, where = null, size = 1, turn = null) => ({ id, look, at: where, size, turn });

// How a part's node stands among its fellows
export function placed(node, p, scale) {
  if (Array.isArray(p.size)) node.scale.set(...p.size).multiplyScalar(scale);
  else node.scale.setScalar(scale * (p.size || 1));
  if (p.at) node.position.set(...p.at);
  if (p.turn) node.rotation.set(...p.turn.map((a) => a * Math.PI / 180), "YXZ");
  return node;
}

// The game's flame (gEffFire1DL) in its two colours, turned to the eye, its second texture flowing up it
export const fire = (prim, env, where, size) => ({ ...one("gameplay_keep/gEffFire1DL", { prim: [...prim, 255],
  env: [...env, 255], flow: [[0, 0], [0, 20]] }, where, size), faces: true });
// A Rupee as it lies for Link (En_Item00), by its colour's texture: green, blue, red, purple, gold
export const rupee = (texture, size, [x, y, z] = [0, 0, 0]) => one("gameplay_keep/gRupeeDL",
  { wears: { 8: 0x04061FC0 + texture * 32 } }, [x, y + 750 * size, z], size / 0.1);
