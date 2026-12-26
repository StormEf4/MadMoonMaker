// The boss, items and text part (DESIGN.md, Round 2; README.md, "The boss, items and text"): the boss's inspector and
// its view, a card's view and the cards side by side, an item's view, the text (every message, and a message's own
// view) and the flags. What it doesn't show has the shell's form, one click away at the foot of each view.
import { get } from "../lib/pointer.js";
import { store } from "../store.js";
import { registerInspector, registerView } from "../views.js";
import { BossInspector, BossView } from "./boss.js";
import { CardView, CardsView } from "./cards.js";
import { ItemView } from "./items.js";
import { MessageView, TextList } from "./text.js";
import { FlagsView } from "./flags.js";

for (const file of ["boss.css", "fights.css"]) {
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = new URL("./" + file, import.meta.url).href;
  document.head.appendChild(css);
}

const isObj = (v) => !!v && typeof v === "object" && !Array.isArray(v);
const isBoss = (v) => isObj(v) && v.kind === "boss";
const THING = /\/(?:put|add)\/\d+$/;
const at = (re) => (ptr) => (re.test(ptr) ? {} : null);

registerInspector({ id: "boss", priority: 10, component: BossInspector,
                    match: (ptr, value) => (THING.test(ptr) && isBoss(value) ? {} : null) });
registerView({ id: "boss", priority: 10, component: BossView,
               match: (ptr) => (THING.test(ptr) && isBoss(get(store.project, ptr)) ? {} : null) });
registerView({ id: "card", priority: 10, component: CardView,
               match: (ptr) => (/^\/cards\/[^/]+$/.test(ptr) && isObj(get(store.project, ptr)) ? {} : null) });
registerView({ id: "cards", priority: 10, component: CardsView, match: at(/^\/cards$/) });
registerView({ id: "item", priority: 10, component: ItemView,
               match: (ptr) => (/^\/items\/\d+$/.test(ptr) && isObj(get(store.project, ptr)) ? {} : null) });
registerView({ id: "text", priority: 10, component: TextList, match: at(/^\/text$/) });
registerView({ id: "message", priority: 10, component: MessageView, match: at(/^\/text\/[^/]+$/) });
registerView({ id: "flags", priority: 10, component: FlagsView, match: at(/^\/flags$/) });
import "./creature.js";
import "./easy.js";
import "../items/easy.js";
import "../text/easy.js";
