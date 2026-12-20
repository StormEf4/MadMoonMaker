// The app's name and version (maker/web/version.json, the one place they're kept: maker/FINISH.md, "The names"), read
// once from the site's folder, beside the editor's (../version.json, as the samples are read), and the maker's manual
// (../manual/, the site's: maker/web/make-site.py). Help's footer shows them.
//
//   useAbout()   {name, version} once read, null before (or where the folder has no version.json)
//   MANUAL       the manual's address, from the editor's page
import { useEffect, useState } from "../lib/html.js";

export const MANUAL = "../manual/";

let about = null;
let asked = null;

function loadAbout() {
  if (!asked) {
    asked = fetch(new URL("../version.json", document.baseURI))
      .then((r) => (r.ok ? r.json() : null))
      .then((v) => (about = v && typeof v.name === "string" && typeof v.version === "string" ? v : null),
            () => null);
  }
  return asked;
}

export function useAbout() {
  const [v, setV] = useState(about);
  useEffect(() => {
    let live = true;
    loadAbout().then((x) => live && setV(x));
    return () => {
      live = false;
    };
  }, []);
  return v;
}
