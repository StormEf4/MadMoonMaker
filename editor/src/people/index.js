// The puzzles' and people's part (DESIGN.md, Round 2, "puzzles and people"): each kind of thing put in a room gets an
// inspector that says what it does in words (things.js, event.js, person.js); a person chosen in the tree opens in the
// middle as the same editor, wide; a talk (one of the project's, or a person's own) opens as a tree read from the top
// (talk.js). Things of kind "boss", and the project's own items put in a room (kind "item"), are other parts': they keep
// the shell's form.
import { html } from "../lib/html.js";
import { registerInspector, registerView } from "../views.js";
import { store } from "../store.js";
import { THING } from "./common.js";
import { ActorInsp, BlockInsp, ChestInsp, CrateInsp, EnemyInsp, PickupInsp, PotInsp, SignInsp, SwitchInsp, ThingInsp,
         TorchInsp } from "./things.js";
import { PropInsp } from "../props/inspector.js";
import { EventInsp } from "./event.js";
import { PersonEditor } from "./person.js";
import { OWN_TALK, TALK_VIEW, TalkView } from "./talk.js";

if (typeof document !== "undefined" && !document.querySelector("link[data-part=people]")) {
  const link = document.createElement("link");
  link.rel = "stylesheet";
  link.href = new URL("./people.css", import.meta.url).href;
  link.dataset.part = "people";
  document.head.appendChild(link);
}

const KINDS = {
  chest: ChestInsp, pot: PotInsp, crate: CrateInsp, torch: TorchInsp, block: BlockInsp, switch: SwitchInsp,
  enemy: EnemyInsp, pickup: PickupInsp, event: EventInsp, sign: SignInsp, thing: ThingInsp, actor: ActorInsp,
  person: PersonEditor, prop: PropInsp,
};

for (const [kind, Insp] of Object.entries(KINDS)) {
  registerInspector({
    id: "people." + kind,
    priority: 10,
    match: (ptr, value) => (THING.test(ptr) && value && typeof value === "object" && value.kind === kind ? { kind } : null),
    component: ({ ptr }) => html`<${Insp} ptr=${ptr} />`,
  });
}

// A person chosen in the tree (its People): the person's editor, wide
registerView({
  id: "people.person",
  priority: 10,
  match: (ptr) => {
    if (!THING.test(ptr)) return null;
    const v = store.get(ptr);
    return v && typeof v === "object" && v.kind === "person" ? {} : null;
  },
  component: ({ ptr }) => html`<${PersonEditor} ptr=${ptr} wide=${true} />`,
});

// A talk: one of the project's (/talks/NAME), or a person's or a sign's own
registerView({
  id: "people.talk",
  priority: 10,
  match: (ptr) => ((TALK_VIEW.test(ptr) || OWN_TALK.test(ptr)) && Array.isArray(store.get(ptr)) ? {} : null),
  component: ({ ptr }) => html`<${TalkView} ptr=${ptr} />`,
});
import "./easy.js";
