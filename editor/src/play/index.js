// Test-play (README.md, "Test-play"; maker/FINISH.md, part 2): Play beside Build in both modes' top bars, and the play
// view over the editor. The view is drawn in a root of its own on the page (#pv-root), so it's over either mode's
// screen and stays as the mode changes; its look is play.css, on ui/theme.css's variables (light and dark).
//
//   openPlay("room" | "start")   the room on screen, or the project's start: checked, built as a test build, played
//   closePlay()                  back to editing: the game stops, nothing of it kept
//   EasyPlayButton, PlayMenu     simple mode's top bar button, advanced mode's menu
//   ControlsDialog               the keys and the game pad, changed (pad.js), from either mode's menu
import { html, render } from "../lib/html.js";
import "./art.js";
import { Dialog } from "../easy/dialog.js";
import { ControlsPanel } from "./pad.js";
import { PlayLayer } from "./view.js";

export { closePlay, openPlay, play, roomAt, usePlay } from "./state.js";
export { EasyPlayButton, PlayMenu } from "./buttons.js";

export const ControlsDialog = ({ onClose }) => html`<${Dialog} id="pc-dialog" title="Controls" wide onClose=${onClose}>
  <${ControlsPanel} />
<//>`;

for (const file of ["./play.css", "./controls.css"]) {
  const css = document.createElement("link");
  css.rel = "stylesheet";
  css.href = new URL(file, import.meta.url).href;
  document.head.appendChild(css);
}

const root = document.createElement("div");
root.id = "pv-root";
document.body.appendChild(root);
render(html`<${PlayLayer} />`, root);
