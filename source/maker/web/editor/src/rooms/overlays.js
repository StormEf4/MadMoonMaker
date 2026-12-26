// Room overlays (EASY.md, "Shared pieces"): what other parts draw over a room's plan, such as the bubble of a chosen
// thing and the lines between what's connected. The room view mounts every registered overlay inside the plan's box,
// over its canvas, in order:
//
//   registerRoomOverlay({ id: "bubbles", order: 10, component: Bubbles });
//
// Its component gets {ptr, si, ri, room, planRef, selected, select, mode, holding} (holding: simple mode's maker has a
// part or a tool in hand, so a chosen part's card stays away). planRef.current is the room's Plan (once made), or
// while simple mode's big view is the 3D one, that view answering as the plan does (build3d.js's Stage3D):
// plan.toScreen(x, z) and plan.toWorld(sx, sy) map the game's x and z to the box's pixels and back, and
// plan.scale is pixels a unit. plan.watch(fn) calls fn(plan) after each draw of the plan (a pan, a zoom, a change),
// and answers the call that stops it; plan.addLayer({id, draw(ctx, plan)}) draws on the plan's own canvas after its
// things (each draw), and answers the call that takes the layer away. An overlay's elements take no pointer events
// but its own buttons' (CSS: pointer-events: none on its box, auto on what it means to be clicked).
const overlays = [];

export function registerRoomOverlay(entry) {
  if (!entry || !entry.id || !entry.component) throw new Error("registerRoomOverlay: an id and a component");
  const i = overlays.findIndex((o) => o.id === entry.id);
  if (i !== -1) overlays.splice(i, 1);
  overlays.push({ order: 0, ...entry });
  overlays.sort((a, b) => a.order - b.order);
}

export const roomOverlays = () => overlays.slice();
