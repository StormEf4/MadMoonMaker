// The room view's own 16-unit line icons (the tools), drawn as ui/'s are: the text's colour, ui/theme.css's .icon
import { html } from "../lib/html.js";

const PATHS = {
  select: "M4 2.5v10.2l2.8-2.7 1.9 4.2 1.9-.9-1.9-4.1h3.8z",
  paint: "M13.4 2.6 7.6 8.9M9.3 10.4 5.8 6.9M7.4 9.1c-1.9-1-3.9.2-4 2.2l-.9 2.2 2.4-.5c2.1-.3 3.3-2 2.5-3.9z",
  rect: "M2.5 3.5h11v9h-11z",
  fill: "M6.8 2.4 12.6 8.2 8 12.8 2.2 7zM2.2 7h10.4M13.2 10.3c.7 1.1 1.3 2 1.3 2.7a1.3 1.3 0 0 1-2.6 0c0-.7.6-1.6 1.3-2.7z",
  pick: "M10.6 2.3a1.6 1.6 0 0 1 2.3 0l.8.8a1.6 1.6 0 0 1 0 2.3l-1.9 1.9-3.1-3.1zM9.3 5.6l-6 6-.6 2.1 2.1-.6 6-6",
  spawn: "M8 14.2s4.3-4.1 4.3-7.6a4.3 4.3 0 0 0-8.6 0c0 3.5 4.3 7.6 4.3 7.6zM8 4.8v3.4M6.4 6.6 8 8.2l1.6-1.6",
  minus: "M3.5 8h9",
  fit: "M2.5 6V2.5H6M10 2.5h3.5V6M13.5 10v3.5H10M6 13.5H2.5V10M5.5 5.5h5v5h-5z",
};

export function RIcon({ name, size = 16 }) {
  return html`<svg class="icon" width=${size} height=${size} viewBox="0 0 16 16" aria-hidden="true"><path
    d=${PATHS[name] || PATHS.rect} /></svg>`;
}
