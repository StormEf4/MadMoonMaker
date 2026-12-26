// The opening: each time the editor opens, before its screen, it asks for the maker's copies of the games (HANDOFF.md,
// "The owner's decisions": always asked for, and everything the editor shows comes from them). The ones this browser has
// from before are in place already, so one press (Enter) goes on; another is chosen with a slot's button (copies.js), or
// both games' files are dropped anywhere on the window, each going where its header says it belongs. Skip goes on without
// them for this visit: only then does the editor show its own drawings, in its own look (what's kept stays kept, and
// "Your copies of the games" in the menu brings it back). ?opening=0 in the address leaves it out (the tests' own).
import { html, useEffect, useRef, useState } from "../lib/html.js";
import { Art } from "../ui/art.js";
import { sfx } from "../ui/sfx.js";
import { Copies } from "./copies.js";
import { chooseRom, isHere, skipRoms, useRom } from "./rom.js";

export const opening = { on: new URLSearchParams(location.search).get("opening") !== "0" };

export function Opening({ onDone }) {
  const can = isHere(useRom());
  const picker = useRef(null);
  const go = useRef(null);
  const [over, setOver] = useState(false);
  const take = async (files) => {
    for (const f of files) await chooseRom(f, { say: false });
  };
  const start = () => {
    if (!can) return;
    sfx("open");
    onDone();
  };
  const skip = async () => {
    await skipRoms();
    onDone();
  };
  useEffect(() => {  // (Enter goes on, once there's a copy to go on with)
    if (can && go.current) go.current.focus({ preventScroll: true });
  }, [can]);
  useEffect(() => {
    const drag = (e) => {
      e.preventDefault();
      setOver(e.type === "dragover");
    };
    const drop = (e) => {
      drag(e);
      take([...e.dataTransfer.files]);
    };
    const all = [["dragover", drag], ["dragleave", drag], ["drop", drop]];
    for (const [k, fn] of all) window.addEventListener(k, fn);
    return () => {
      for (const [k, fn] of all) window.removeEventListener(k, fn);
    };
  }, []);
  return html`<main class=${"op" + (over ? " over" : "")} id="opening" data-ready=${can ? "true" : undefined}>
    <span class="op-sky" aria-hidden="true"><${Art} name="moon:night" size=${190} class="op-moon" /><span
      class="op-hills"></span></span>
    <h1 class="op-title">MadMoonMaker</h1>
    <section class="ez-dialog op-panel" aria-labelledby="op-ask">
      <header class="ez-dialog-head"><h2 id="op-ask">Your copies of the games</h2></header>
      <div class="ez-dialog-body">
        <p class="ez-lead">Everything in the maker comes from your own games: the rooms, the creatures, the people, the
          pictures and the sounds.${can ? "" : " Choose your files to begin."}</p>
        <${Copies} onPick=${() => picker.current.click()} />
        <div class="op-foot">
          <button type="button" class="ez-btn ez-primary op-go" id="op-start" ref=${go} disabled=${!can}
            onClick=${start}>${can ? "Start making" : "Choose Majora's Mask to start"}</button>
          <button type="button" class="ez-link" id="op-skip" onClick=${skip}>Skip: use simple drawings instead</button>
        </div>
        <p class="op-small">Your files never leave this computer. This browser keeps them, so next time one press is
          enough. You can drop both here at once.</p>
      </div>
    </section>
    <input type="file" id="op-file" ref=${picker} hidden multiple accept=".z64,.n64,.v64,.rom,.bin" onChange=${(e) => {
      const files = [...e.currentTarget.files];
      e.currentTarget.value = "";
      take(files);
    }} />
  </main>`;
}
