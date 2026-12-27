// The game's own things in words (EASY.md: plain, short, nothing of the machine): what each is called, what it does, where
// the palette keeps it, what its choices are called, and what happens to it in a sentence. What there is, and what each
// has, is the format's (table.js): one with no words here is shown by its own name.
import { choiceOf } from "./table.js";

// The palette's groups, by category, in the order they're shown: [a group's id, its heading]. "" is the category's own
// parts, with no heading
export const GROUPS = {
  things: [["", ""], ["break", "To break open"], ["treasure", "Treasure"]],
  scenery: [["", ""], ["town", "Round a town"], ["air", "Light, weather and sound"]],
  nature: [["plants", "Plants"], ["animals", "Animals"]],
  enemies: [["mm", "Majora's Mask's"], ["oot", "Ocarina of Time's"]],
  traps: [["roll", "They roll and slide"], ["fire", "Fire and ice"], ["air", "Wind, water and falling rocks"]],
  platforms: [["ride", "Link rides them"], ["water", "On the water"], ["reach", "To climb and reach"]],
  puzzles: [["", ""], ["work", "The game's own switches and blocks"], ["way", "In Link's way, until he clears it"]],
  boss: [["boss", "Majora's Mask's big bosses, fought as in the game"], ["small", "Its small bosses, the same"],
         ["oot", "Ocarina of Time's bosses, fought as in that game"], ["own", "Bosses of your own, to change as you like"]],
};

// name: [what it's called, what it does, its category, its group]
const WORDS = {
  deku_lift: ["Deku lift", "A block from the Woodfall Temple that carries Link along its path", "platforms", "ride"],
  wooden_lift: ["Wooden lift", "Carries Link along its path, from the start or once something sets it off", "platforms", "ride"],
  flower_lift: ["Flower lift", "A moving platform with a Deku Flower on it: a Deku Scrub can launch from it", "platforms", "ride"],
  bean_lift: ["Bean plant", "A Magic Bean's leaf: Link rides it as it flies along its path", "platforms", "ride"],
  falling_lift: ["Falling platform", "It shakes, then drops, once Link stands on it", "platforms", "ride"],
  pirate_lift: ["Rising grate", "It goes up while Link stands on it and comes down as he steps off", "platforms", "ride"],
  tower_block: ["Stone Tower block", "A huge block that slides along its path once something sets it off, and back again",
                "platforms", "ride"],
  spinning_flowers: ["Turning arm", "A long arm that turns round and round, with a Deku Flower at each end or with spikes",
                     "platforms", "ride"],
  lens_platform: ["Hidden platform", "Only the Lens of Truth shows it, but Link can always stand on it", "platforms", "ride"],
  water_lily: ["Lily pad", "It floats, and sinks under Link unless he's a Deku Scrub", "platforms", "water"],
  boat: ["Boat", "It sails along its path with Link aboard", "platforms", "water"],
  ice_floe: ["Ice floe", "Floating ice to stand on. Give it a path and it drifts along it", "platforms", "water"],
  water_jet: ["Water jet", "A jet of water strong enough to stand on", "platforms", "water"],
  ladder: ["Ladder", "Link climbs it. It can appear once something sets it off", "platforms", "reach"],
  hookshot_post: ["Hookshot post", "The Hookshot takes hold of it. It can rise out of the floor", "platforms", "reach"],
  hookshot_target: ["Hookshot target", "It hangs on a wall: the Hookshot pulls Link up to it", "platforms", "reach"],
  tree_stump: ["Hookshot stump", "A tree stump the Hookshot takes hold of", "platforms", "reach"],
  deku_flower: ["Deku Flower", "A Deku Scrub dives into it and launches high into the air", "platforms", "reach"],

  boulder: ["Rolling boulder", "It rolls along its path and flattens Link: stone, wood or a snowball", "traps", "roll"],
  spiked_log: ["Spiked log", "A log of spikes that rolls to and fro, or turns where it lies", "traps", "roll"],
  spiked_post: ["Spiked post", "An upright log of spikes that turns, and can slide to and fro", "traps", "roll"],
  blade_trap: ["Blade trap", "A block of blades that slides along its path and back", "traps", "roll"],
  mine: ["Rolling mine", "A spiked bomb that rolls along its path and blows up when it's touched", "traps", "roll"],
  hanging_mine: ["Hanging mine", "A spiked bomb on a chain from the ceiling", "traps", "roll"],
  sea_mine: ["Sea mine", "A spiked bomb floating on its chain under the water", "traps", "roll"],
  flying_pot: ["Flying pot", "A pot that jumps up and flies at Link", "traps", "roll"],
  flame_jet: ["Flame jet", "Fire leaps out of the floor as Link comes near", "traps", "fire"],
  fire_ring: ["Ring of fire", "A wall of flames all the way round. Something can put it out", "traps", "fire"],
  fire_eye: ["Fire eye", "An eye on the wall that opens and breathes fire at Link", "traps", "fire"],
  icicle: ["Icicle", "It hangs from the ceiling and falls as Link comes under it", "traps", "fire"],
  ice_spike: ["Ice spike", "A spike of ice standing on the floor: Link can break it", "traps", "fire"],
  great_icicle: ["Great icicle", "A huge icicle on the ceiling: an arrow cracks it, another brings it down", "traps",
                  "fire"],
  wind: ["Wind", "It blows Link the way it's turned, in gusts or all the time", "traps", "air"],
  falling_rocks: ["Falling rocks", "Burning rocks drop from the ceiling round here", "traps", "air"],
  vortex: ["Whirlpool", "Under the water, it pulls Link in", "traps", "air"],
  bumper: ["Bumper", "It throws back whoever runs into it", "traps", "air"],

  barrel: ["Barrel", "Link rolls into it, or bombs it, and it breaks. It can hold something", "things", "break"],
  flowerpot: ["Flowerpot", "Link lifts it or breaks it. It can hold something", "things", "break"],
  beehive: ["Beehive", "It hangs from the ceiling: shot down, it gives what's in it or lets out its bees", "things", "break"],
  rock: ["Rock", "Link lifts it and throws it, or bombs it. There may be something under it", "things", "break"],
  rock_ring: ["Ring of rocks", "Eight rocks in a ring", "things", "break"],
  snowball: ["Snowball", "Link lifts it or breaks it. It can hold something", "things", "break"],
  great_snowball: ["Great snowball", "Too big to lift: a Goron's blow, a bomb or a Fire Arrow breaks it", "things", "break"],
  bomb_flower: ["Bomb Flower", "A bomb Link can pick, and it grows back", "things", "break"],
  rupees: ["Rupees", "A few Rupees together: in a ring, in a row, or one over the other", "things", "treasure"],

  sun_switch: ["Sun switch", "Light shining on it sets it off: a Light Arrow, or the Mirror Shield's", "puzzles", "work"],
  goron_switch: ["Goron switch", "A Goron's pound drives it into the floor", "puzzles", "work"],
  stone_switch: ["Stone switch", "It's pressed only while something heavy stands on it", "puzzles", "work"],
  armos_statue: ["Armos statue", "Link pushes it along the way it's turned, till it's where it belongs", "puzzles", "work"],
  stone_block: ["Pushed stone", "A stone Link pushes along the way it's turned, till it's where it belongs", "puzzles", "work"],
  ice_slider: ["Sliding block", "Pushed on ice, it slides till something stops it", "puzzles", "work"],
  wooden_panel: ["Wooden panel", "Boards across a way: Link breaks them by rolling into them", "puzzles", "way"],
  brown_boulder: ["Brown boulder", "A bomb blows it up. A Goron's blow breaks a round one too", "puzzles", "way"],
  bronze_boulder: ["Bronze boulder", "Two blows from a Goron break it, or a Powder Keg", "puzzles", "way"],
  silver_boulder: ["Silver boulder", "Only a Goron is strong enough to lift it", "puzzles", "way"],
  great_boulder: ["Great boulder", "It fills a whole way: only a Powder Keg breaks it", "puzzles", "way"],
  ice_block: ["Block of ice", "A Fire Arrow melts it", "puzzles", "way"],
  sun_block: ["Sun block", "It melts away in bright light: a Light Arrow, or the Mirror Shield's", "puzzles", "way"],
  web: ["Spider's web", "A Fire Arrow or a burning stick burns it away", "puzzles", "way"],
  web_tent: ["Web tent", "A web over whatever is under it, till a Fire Arrow or a burning stick burns it away", "puzzles",
             "way"],
  ivy: ["Ivy", "A curtain of ivy in the way: Link cuts it down with his sword", "puzzles", "way"],

  bush: ["Bush", "Link cuts it or lifts it", "nature", "plants"],
  bushes: ["Bushes", "A patch of bushes, or a ring of them", "nature", "plants"],
  grass: ["Grass", "A tuft of grass to cut", "nature", "plants"],
  tree: ["Tree", "Firs, a broad leafy one, or a tall one from a town", "nature", "plants"],
  shrub: ["Shrub", "A thick bush too big to cut", "nature", "plants"],
  great_tree: ["Great tree", "An old, broad tree", "nature", "plants"],
  palm: ["Palm tree", "With Deku Nuts in it, if you like: they drop as Link rolls into it", "nature", "plants"],
  snowy_tree: ["Snowy fir", "A fir under snow", "nature", "plants"],
  flowers: ["Flowers", "A few flowers", "nature", "plants"],
  cucco: ["Cucco", "Leave it in peace", "nature", "animals"],
  chicks: ["Cucco chick", "It follows whoever plays it a march", "nature", "animals"],
  dog: ["Dog", "It trots along its path, and minds what mask Link wears", "nature", "animals"],
  cow: ["Cow", "It gives milk for Epona's Song", "nature", "animals"],
  fish: ["Fish", "Link can catch one in a bottle", "nature", "animals"],
  bugs: ["Bugs", "Link can catch one in a bottle", "nature", "animals"],
  butterflies: ["Butterflies", "They flutter about", "nature", "animals"],
  gulls: ["Gulls", "They circle in the air", "nature", "animals"],

  flag: ["Flag", "It flies on its pole", "scenery", "town"],
  milk_can: ["Milk can", "A ranch's milk can", "scenery", "town"],
  postbox: ["Postbox", "Where Link posts a letter", "scenery", "town"],
  wall_clock: ["Clock", "It hangs on a wall and tells the time", "scenery", "town"],
  gravestone: ["Grave", "A gravestone, one of three kinds", "scenery", "town"],
  gong: ["Gong", "It hangs on a wall and rings when it's struck", "scenery", "town"],
  straw_cow: ["Toy cow", "A small toy cow that nods", "scenery", "town"],
  glow: ["Flame", "A flame that burns in any of nine colours", "scenery", "air"],
  smoke: ["Smoke", "Smoke that rises for ever", "scenery", "air"],
  weather: ["Snowfall", "Snow in the air all round, or bubbles", "scenery", "air"],
  sparkles: ["Drifting lights", "Small lights that drift in the air", "scenery", "air"],
  dripping_water: ["Dripping water", "Drops that fall from the ceiling", "scenery", "air"],
  spring: ["Spring", "Clear or hot spring water, for a bottle", "scenery", "air"],
  sound: ["Sound", "The sound of a place, heard as Link comes near", "scenery", "air"],
};
export const propLabel = (name) => (WORDS[name] || [String(name || "thing").replace(/_/g, " ")])[0];
export const propAbout = (name) => (WORDS[name] || ["", ""])[1];
export const propNames = () => Object.keys(WORDS);  // (in the palette's order: every one the format has, tests/props.js)
export const propPlace = (name) => ({ category: WORDS[name][2], group: WORDS[name][3] });
const NAMES = /^(Armos|Bomb Flower|Cucco|Deku|Goron|Hookshot|Rupees|Stone Tower)/;  // (keep their capitals in a sentence)
export const propNoun = (v) => {
  const label = propLabel(v && v.prop);
  return NAMES.test(label) ? label : label.charAt(0).toLowerCase() + label.slice(1);
};

// One of them put, in a sentence ("a rolling boulder", "bushes")
const NO_ONE = /s$|^(grass|smoke|ivy|wind|fish|snowfall|dripping water)$/;
export const propA = (name) => {
  const noun = propNoun({ prop: name });
  return NO_ONE.test(noun) ? noun : (/^[aeiou]/i.test(noun) ? "an " : "a ") + noun;
};

// What the choices are called, each [its word, a line about it]
const VARIANTS = {
  flower_lift: { wood: ["Mossy"], painted: ["Grassy"] },
  spinning_flowers: { flowers: ["Flowers"], gold: ["A gold one"], spikes: ["Spikes", "It hurts Link"] },
  water_jet: { steady: ["Steady"], bobs: ["Up and down"] },
  hookshot_post: { still: ["It stands"], rises: ["It rises", "It comes up out of the floor once something sets it off"] },
  deku_flower: { pink: ["Pink"], gold: ["Gold", "It launches him higher"] },
  boulder: { stone: ["Stone"], wood: ["Wood"], snow: ["Snow"] },
  blade_trap: { always: ["All the time"], springs: ["At Link", "It waits until he's in its way, then springs"] },
  fire_eye: { one: ["One flame"], three: ["Three"] },
  icicle: { falls: ["Once"], grows_again: ["Again and again", "Another grows in its place"] },
  wind: { gust: ["In gusts"], gale: ["All the time"] },
  beehive: { drops: ["Treasure", "It gives what's in it"], bees: ["Bees", "They fly at Link"] },
  rock: { plain: ["Nothing"], bugs: ["Bugs"], drops: ["A surprise", "A Rupee, a heart, an arrow..."] },
  brown_boulder: { rounded: ["Round"], flat: ["Flat"] },
  great_boulder: { tall: ["Tall"], wide: ["Wide"] },
  web: { wall: ["Upright", "Across a way, or on a wall"], floor: ["Flat", "Over a hole in the floor"] },
  web_tent: { wide: ["Wide"], narrow: ["Narrow"] },
  sun_switch: { stays: ["For good"], flips: ["On and off"] },
  stone_block: { carved: ["Carved"], faces: ["With a face"] },
  bushes: { patch: ["A patch"], ring: ["A ring"] },
  grass: { tall: ["Tall"], regrows: ["Grows back"] },
  tree: { small: ["Small fir"], medium: ["Fir"], large: ["Tall fir"], leafy: ["Leafy"], village: ["From a town"] },
  shrub: { small: ["Small"], large: ["Large"], dark: ["Dark"], dark_large: ["Large, dark"] },
  great_tree: { large: ["Large"], small: ["Small"] },
  palm: { plain: ["Plain"], nuts: ["With nuts"] },
  dog: { runs: ["Runs"], walks: ["Walks"] },
  fish: { few: ["A few"], many: ["Many"] },
  gulls: { few: ["Five"], many: ["Nine"] },
  rupees: { ring: ["A ring", "Six green ones and a red one in the middle"], row: ["A row", "Five green ones"],
            column: ["A column", "Five blue ones, one over the other"] },
  wall_clock: { small: ["Small"], large: ["Large"] },
  gravestone: { plain: ["With a skull"], carved: ["Carved"], round: ["Low"] },
  glow: { orange: ["Orange"], gold: ["Gold"], yellow: ["Yellow"], lime: ["Lime"], green: ["Green"], cyan: ["Sky blue"],
          blue: ["Blue"], violet: ["Violet"], pink: ["Pink"] },
  weather: { snow: ["Snow"], light_snow: ["Light snow"], bubbles: ["Bubbles"] },
  sound: { waterfall: ["Waterfall"], great_waterfall: ["Great waterfall"], river: ["River"], waves: ["Waves"],
           small_waves: ["Small waves"], fountain: ["Fountain"], drain: ["Drain"], bubbles: ["Bubbles"],
           boiling: ["Boiling water"], lava: ["Lava"], fire: ["Fire"], crowd: ["Crowd"], cows: ["Cows"] },
  spring: { cold: ["Clear"], hot: ["Hot"] },
};
const plain = (id) => String(id).charAt(0).toUpperCase() + String(id).slice(1).replace(/_/g, " ");
// A choice of a prop's in words: {label, tip}
export function choiceWords(name, key, id) {
  const [label, tip] = (key === "variant" && (VARIANTS[name] || {})[id]) || [plain(id)];
  return { label, tip };
}
// What the choice of its kind is about (over its pictures)
const ASKS = { rock: "Under it", beehive: "What comes out", blade_trap: "It moves", icicle: "It falls", wind: "It blows",
  sun_switch: "It's set off", hookshot_post: "What it does", grass: "Once it's cut", dog: "How it goes", water_jet: "The water",
  fire_eye: "What it breathes", glow: "Its colour", fish: "How many", gulls: "How many", rupees: "How they lie",
  great_tree: "How big", shrub: "How big", wall_clock: "How big", web: "How it hangs" };
export const askOf = (name) => ASKS[name] || "Which one";

// What sets its flag, as the end of a sentence ("the spider's web is burned away")
const DONE = { falling_lift: "drops", great_icicle: "comes down on a block of ice", wooden_panel: "is broken", ice_block: "is melted",
  silver_boulder: "is lifted away", brown_boulder: "is blown up", bronze_boulder: "is broken", great_boulder: "is blown up",
  sun_block: "is melted away", web: "is burned away", web_tent: "is burned away", ivy: "is cut down",
  sun_switch: "is lit up", goron_switch: "is pounded down", stone_switch: "is pressed", armos_statue: "is pushed home",
  stone_block: "is pushed home", rupees: "are all taken" };
export const doneWords = (v) => DONE[v && v.prop] || "is broken";
export const doneIt = (v) => (NO_ONE.test(propNoun(v)) && v.prop !== "ivy" ? "they " : "it ") + doneWords(v);

// What it does as what it waits on happens ("the wind dies down"), by the flag it has
const HAPPEN = { appears_on: "appears", gone_on: "goes out", stops_on: "dies down", moves_on: "starts to move" };
const HAPPEN_OWN = { hookshot_post: "rises out of the floor", tower_block: "slides along its path" };
export const happensWords = (v, key) => (key === "moves_on" && HAPPEN_OWN[v.prop]) || HAPPEN[key];
// What it's like before that, for its bubble
const WAITS = {
  appears_on: { start: "From the start", when: "Appears when...", ask: "It's there" },
  gone_on: { start: "Burns for ever", when: "Goes out when...", ask: "The fire" },
  stops_on: { start: "Blows for ever", when: "Dies down when...", ask: "The wind" },
  moves_on: { start: "From the start", when: "Once it's set off...", ask: "It starts" },
};
const WAITS_OWN = { hookshot_post: { start: "It stands", when: "Rises when...", ask: "What it does" } };
export const waitsWords = (v, key) => WAITS_OWN[v.prop] || WAITS[key];

// A thing put, in a few words with what it is of its choices ("Rolling boulder (snow)")
export function propTitle(v) {
  const kind = choiceOf(v, "variant");
  const first = choiceOf({ prop: v && v.prop }, "variant");
  return propLabel(v && v.prop) + (kind && kind !== first ? ` (${choiceWords(v.prop, "variant", kind).label.toLowerCase()})` : "");
}
