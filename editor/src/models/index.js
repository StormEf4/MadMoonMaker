// The models part (README.md, "The game's models"): every model of the game's to choose by its look, in simple mode's
// palette (Models) and wherever a thing or a person can be one, and drawn as itself in the 3D view and on the plan. The
// looks are read from the maker's own ROM in the browser (shelf.js), never kept.
import { registerCategory, registerParts } from "../rooms/palette.js";
import { fitsThing, putThing } from "../rooms/easy-parts.js";
import { setBodies } from "../rooms/room3d.js";
import { onRom } from "../app/rom.js";
import { fittingSize, modelArt, modelOf, readable, usualSolid } from "./catalog.js";
import { ModelsPanel, modelsFound, searchModels } from "./picker.js";
import { bodyOf } from "./shelf.js";
import { standOfMark } from "./stand.js";
import "./art.js";
import "./pictures.js";

if (typeof document !== "undefined" && !document.querySelector("link[data-part=models]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./models.css", import.meta.url).href;
  link.dataset.part = "models";
  document.head.appendChild(link);
}

registerCategory({ id: "models", label: "Models", order: 35, panel: ModelsPanel, found: modelsFound, find: searchModels,
                   tip: "Everything in the game to put in your rooms: people, animals, furniture, trees, whole houses" });

registerParts("model:", (id) => {
  const m = modelOf(id.slice(6));
  if (!m) return null;
  const extra = { model: m.id };
  const solid = usualSolid(m), scale = fittingSize(m);
  if (solid !== "none") extra.solid = solid;
  if (scale !== 1) extra.scale = scale;
  return { id, category: "models", label: m.name, art: modelArt(m.id), tip: "", fits: fitsThing,
           place: putThing("model", m.name, extra) };
});

setBodies({ of: standOfMark, make: bodyOf, ready: (stand) => stand.parts.every((p) => readable(p.id)), onReady: onRom });
