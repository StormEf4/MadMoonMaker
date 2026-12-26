// The schema forms (DESIGN.md, "The contract": forms/). SchemaForm({schema, ptr}) builds the form of the value at
// ptr from maker/schema/'s files: `schema` a node of them ({$ref: "room.schema.json#/$defs/room"}, or schemaAt's
// answer for a pointer of the project). A part uses the same fields in its own views: Field, the pickers, the inputs.
import { html } from "../lib/html.js";
import { useProject } from "../store.js";
import { Field } from "./fields.js";
import { ROOT, schemaAt } from "./schema.js";

export function SchemaForm({ schema, ptr, file = ROOT, label = "" }) {
  // (the schema of a pointer follows the project's values: a thing's kind, a message's words or box)
  const at = useProject((p) => (schema ? null : schemaAt(ptr, p)));
  const sref = schema ? (schema.s ? schema : { s: schema, file }) : at;
  return html`<div class="form">${sref ? html`<${Field} sref=${sref} ptr=${ptr} label=${label} root />` :
    html`<${Field} sref=${null} ptr=${ptr} label=${label || "this"} root />`}</div>`;
}

export { Field, KeyEdit, summary } from "./fields.js";
export { Datalists, PICKERS, fresh } from "./pickers.js";
export { Check, Combo, FormContext, NumberInput, Row, Select, TextInput, words } from "./inputs.js";
export { defaultFor, deref, loadSchemas, objectShape, schemaAt, settle, ROOT } from "./schema.js";
