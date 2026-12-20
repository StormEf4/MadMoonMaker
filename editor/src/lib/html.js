// Preact through htm: the editor's components are written as html`<div class=${c}>...</div>`, with no build step.
// Every module of the editor imports Preact and its hooks from here, never from vendor/ itself.
import { h, render, Fragment, createContext, toChildArray, cloneElement } from "../../vendor/preact.mjs";
import htm from "../../vendor/htm.mjs";

export const html = htm.bind(h);
export { h, render, Fragment, createContext, toChildArray, cloneElement };
export * from "../../vendor/hooks.mjs";
