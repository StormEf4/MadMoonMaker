// The parts' views and inspectors: one import line each, of its src/<part>/index.js, which registers them
// (views.js: registerView, registerInspector). Round 1's parts write components the shell doesn't host yet; round 2
// adds their lines here, for example:
//
//   import "./rooms/index.js";
import "./rooms/index.js";
import "./models/index.js";
import "./props/index.js";
import "./map/index.js";
import "./people/index.js";
import "./boss/index.js";
import "./wires/index.js";
import "./cutscenes/index.js";
