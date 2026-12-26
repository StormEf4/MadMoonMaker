// Which of a game's own menu pictures stands for what in the editor: {the editor's name for it: [Majora's Mask's,
// Ocarina of Time's]}, each a picture's name in numbers.js, or [its name, {tint, low, turn, over, part, row, col, oot}] for
// one the game colours, that points another way, has another laid on it, fills a part of its square, or is several in a
// row; `oot` is the picture of Ocarina of Time's shown instead when there's a copy of that too, and `mm` says it's
// Majora's Mask's whichever game's look it is. A name with none keeps its drawing. Things, people and creatures aren't
// here: those are the models themselves (models/icons.js).
const A = [100, 200, 255], B = [100, 255, 120], C = [255, 240, 0], RED = [255, 70, 50], OA = [90, 90, 255],
  OB = [0, 200, 80],
  OC = [255, 200, 40];
const both = (name, more) => [more ? [name, more] : name, more ? [name, more] : name];
const item = (mm, oot) => [mm && mm + "_icon", oot && "ItemIcon" + oot];
const theirs = (mm, oot) => [[mm, { oot }], oot];
const GREY = [150, 150, 150];
// A few pictures in a row (or one over another): the game's own C button arrows for how a thing moves
const row = (...of) => both("", { row: of }), col = (...of) => both("", { col: of });
const UP = ["ocarina_c_up", { tint: C }], DOWN = ["ocarina_c_down", { tint: C }],
  LEFT = ["ocarina_c_left", { tint: C }],
  RIGHT = ["ocarina_c_right", { tint: C }], FOE = ["map_boss_icon", { tint: [255, 90, 60] }], NOTE = [150, 255, 100];
const count = (n, one) => row(...Array(n).fill(one));
const HEARTS = { tint: RED, low: [50, 40, 60] };

export const ICONS = {
  // The top bar and the menus
  "ui:menu": item("bombers_notebook", "Prescription"),
  "ui:undo": [["ocarina_c_left", { tint: C }], ["ocarina_c_left", { tint: OC }]],
  "ui:redo": [["ocarina_c_right", { tint: C }], ["ocarina_c_right", { tint: OC }]],
  "ui:map": ["dungeon_map_icon", "QuestIconDungeonMap"],
  "ui:back": [["ocarina_c_left", { tint: B }], ["ocarina_c_left", { tint: OB }]],
  "ui:sound-on": item("ocarina_of_time", "OcarinaOfTime"),
  "ui:sound-off": [["fairy_ocarina_icon", { tint: [110, 110, 110] }], ["ItemIconOcarinaFairy", { tint: [110, 110, 110] }]],
  "ui:help": item("mask_of_truth", "MaskTruth"),
  "ui:build": item("gilded_sword", "Hammer"),
  "ui:new": item("moons_tear", "ArrowLight"),
  "ui:open": item("letter_to_kafei", "ZeldasLetter"),
  "ui:save": ["owl_save_icon", "ItemIconPrescription"],
  "ui:save-as": item("letter_to_mama", "BottleRutosLetter"),
  "ui:examples": item("picto_box", "ClaimCheck"),
  "ui:settings": item("pendant_of_memories", "OcarinaFairy"),
  "ui:advanced": item("razor_sword", "SwordMaster"),
  "ui:simple": item("kokiri_sword", "SwordKokiri"),
  "ui:theme": [["three_day_clock_sun_hour", { tint: [255, 255, 155] }], "QuestIconMedallionLight"],
  "ui:look": item("keaton_mask", "MaskKeaton"),
  "ui:disc": item("ocarina_of_time", "OcarinaOfTime"),
  "ui:copy": item("ocarina_of_time", "OcarinaOfTime"),
  "ui:room-add": ["small_key_icon", "QuestIconSmallKey"],
  "ui:pencil": item("deku_stick", "DekuStick"),
  "ui:close": [["button_background", { tint: B, over: "b_button_symbol" }], ["button_background", { tint: OB, over: "BBtnSymbol" }]],
  "ui:check": [["button_background", { tint: A, over: "a_button_symbol" }], ["button_background", { tint: OA, over: "ABtnSymbol" }]],
  "ui:chevron": both("message_continue_triangle", { tint: "ink" }),
  "ui:game-file": item("room_key", "ClaimCheck"),
  "ui:play-copy": item("mirror_shield", "ShieldMirror"),
  "ui:start": ["link_human_face_icon", "ItemIconTunicKokiri"],
  "ui:clock-runs": both("timer_clock_icon"), "ui:clock-still": both("timer_clock_icon", { tint: [120, 130, 150] }),
  "ui:tour": item("tingle_map", "ZeldasLetter"),
  "ui:point": both("message_arrow", { tint: "ink" }),
  "ui:show-me": item("lens_of_truth", "LensOfTruth"),
  "ui:kind-dungeon": ["boss_key_icon", "QuestIconDungeonBossKey"],
  "ui:kind-house": item("room_key", "Chicken"),
  "ui:kind-town": item("couples_mask", "MaskKeaton"),
  "ui:kind-field": item("magic_beans", "MagicBean"),
  "ui:hint-ok": both("heart_full", HEARTS),
  "ui:hint-warn": both("heart_half", HEARTS),
  "ui:hint-error": both("heart_empty", HEARTS),

  // Help and the tour
  "help:put": item("empty_bottle", "BottleEmpty"), "help:raise": item("hookshot", "Hookshot"),
  "help:connect": item("bow", "Bow"), "help:room": ["dungeon_map_icon", "QuestIconDungeonMap"],
  "help:build": item("gilded_sword", "Hammer"),
  "tour:start": item("tingle_map", "ZeldasLetter"), "tour:room": ["dungeon_map_icon", "QuestIconDungeonMap"],
  "tour:chest": ["boss_key_icon", "QuestIconDungeonBossKey"], "tour:lock": ["small_key_icon", "QuestIconSmallKey"],
  "tour:enemy": item("kokiri_sword", "SwordKokiri"), "tour:done": item("moons_tear", "NayrusLove"),

  // The games' dungeons: what's won in each, or what it's known by (Ocarina of Time's own, once there's a copy of that)
  "temple:woodfall": ["odolwas_remains_icon", "QuestIconMedallionForest"],
  "temple:snowhead": ["gohts_remains_icon", "QuestIconMedallionLight"],
  "temple:greatbay": ["gyorgs_remains_icon", "QuestIconMedallionWater"],
  "temple:stonetower": ["twinmolds_remains_icon", "QuestIconMedallionSpirit"],
  "temple:dekutree": theirs("deku_mask_icon", "QuestIconKokiriEmerald"),
  "temple:dodongos": theirs("goron_mask_icon", "QuestIconGoronRuby"),
  "temple:jabujabu": theirs("zora_mask_icon", "QuestIconZoraSapphire"),
  "temple:forest": theirs("bow_icon", "QuestIconMedallionForest"),
  "temple:fire": theirs("fire_arrow_icon", "QuestIconMedallionFire"),
  "temple:water": theirs("hookshot_icon", "QuestIconMedallionWater"),
  "temple:shadow": theirs("lens_of_truth_icon", "QuestIconMedallionShadow"),
  "temple:spirit": theirs("mirror_shield_icon", "QuestIconMedallionSpirit"),
  "temple:ganons": theirs("light_arrow_icon", "QuestIconMedallionLight"),
  "temple:opening": ["deku_mask_icon", "ItemIconMaskSkull"],
  "temple:dekupalace": item("magic_beans", "MagicBean"),
  "temple:dekushrine": item("mask_of_scents", "DekuNut"),
  "temple:swampspiders": ["gold_skulltula_icon", "QuestIconGoldSkulltula"],
  "temple:pirates": item("hookshot", "Hookshot"),
  "temple:oceanspiders": item("adults_wallet", "GiantsWallet"),
  "temple:graveyard": item("captains_hat", "MaskSpooky"),
  "temple:well": item("gibdo_mask", "BottleEmpty"),
  "temple:ikanacastle": item("mirror_shield", "ShieldMirror"),
  "temple:secretshrine": ["piece_of_heart_icon", "QuestIconHeartPiece"],
  "temple:sakons": item("pendant_of_memories", "ClaimCheck"),
  "temple:moon": item("fierce_deity_mask", "MaskTruth"),
  "temple:royaltomb": theirs("letter_to_kafei_icon", "ItemIconZeldasLetter"),
  "temple:bottomwell": theirs("lens_of_truth_icon", "ItemIconLensOfTruth"),
  "temple:dampesgrave": theirs("bottled_poe_icon", "ItemIconHookshot"),
  "temple:icecavern": theirs("ice_arrow_icon", "ItemIconBottleBlueFire"),
  "temple:hideout": theirs("room_key_icon", "QuestIconGerudosCard"),
  "temple:gerudotraining": theirs("quiver_30_icon", "ItemIconArrowIce"),
  "temple:escape": theirs("great_fairys_sword_icon", "ItemIconSwordMaster"),

  // The palette's own
  "tool:eraser": item("bomb", "Bomb"),
  "tool:choose": both("message_arrow", { tint: C, turn: -135 }),
  "cat:ground": both("ground_floor", { slab: true }),

  // Items without a model of their own
  heart: ["heart_container_icon", "QuestIconHeartContainer"],
  "heart-piece": ["piece_of_heart_icon", "QuestIconHeartPiece"],
  bombs: item("bomb", "Bomb"), nuts: item("deku_nut", "DekuNut"), stick: item("deku_stick", "DekuStick"),
  beans: item("magic_beans", "MagicBean"), keg: item("powder_keg", "BombBag40"),
  key: ["small_key_icon", "QuestIconSmallKey"],
  "boss-key": ["boss_key_icon", "QuestIconDungeonBossKey"], sword: item("kokiri_sword", "SwordKokiri"),
  shield: item("heros_shield", "ShieldHylian"), bag: item("bomb_bag_20", "BombBag20"),
  book: item("bombers_notebook", "Prescription"), hook: item("hookshot", "Hookshot"),
  lens: item("lens_of_truth", "LensOfTruth"),
  box: item("picto_box", "ClaimCheck"), tear: item("moons_tear", "ArrowIce"),
  "item:new": item("moons_tear", "ArrowLight"), "item:sold": item("adults_wallet", "AdultsWallet"),
  "item:given": item("land_deed", "ZeldasLetter"), "item:used-up": item("empty_bottle", "BottleEmpty"),
  heal: item("red_potion", "BottlePotionRed"), shot: item("bow", "Bow"), fire: item("fire_arrow", "ArrowFire"),
  swing: item("razor_sword", "SwordMaster"), throw: item("bomb", "Boomerang"), smash: item("powder_keg", "Hammer"),
  guard: item("heros_shield", "ShieldHylian"), return: item("pendant_of_memories", "FaroresWind"),
  flag: ["dungeon_map_skull", "map_boss_icon"],
  "power:run": item("bunny_hood", "MaskBunnyHood"), "power:jump": item("couples_mask", "BootsKokiri"),
  "power:hover": item("deku_mask", "BootsHover"), "power:glide": item("great_fairy_mask", "ScaleGolden"),
  "power:safe_fall": item("chateau_romani", "BootsHover"),

  // Playing
  "play:play": [["ocarina_c_right", { tint: A }], ["ocarina_c_right", { tint: OA }]],
  "play:room": ["dungeon_map_icon", "QuestIconDungeonMap"],
  "play:start": ["link_human_face_icon", "ItemIconTunicKokiri"],
  "play:restart": item("pendant_of_memories", "FaroresWind"),
  "play:back": [["ocarina_c_left", { tint: B }], ["ocarina_c_left", { tint: OB }]],
  "play:stopped": item("stone_mask", "SoldOut"),

  // Cutscenes
  "ct:film": item("picto_box", "ClaimCheck"), "ct:camera": item("picto_box", "LensOfTruth"),
  "ct:words": item("letter_to_kafei", "ZeldasLetter"), "ct:actor": item("keaton_mask", "MaskKeaton"),
  "ct:screen": item("mirror_shield", "ShieldMirror"), "ct:sound": item("ocarina_of_time", "OcarinaOfTime"),
  "ct:link": ["link_human_face_icon", "ItemIconTunicKokiri"], "ct:person": item("couples_mask", "MaskGerudo"),
  "ct:music": [["song_note_icon", { tint: [150, 255, 100] }], ["SongNote", { tint: [150, 255, 100] }]],
  "ct:sfx": item("bomb", "Bomb"), "ct:speaks": item("letter_to_mama", "BottleRutosLetter"),
  "ct:puppet": item("captains_hat", "MaskSkull"), "ct:flash": item("light_arrow", "ArrowLight"),
  "ct:quake": item("powder_keg", "Hammer"), "ct:spot": item("lens_of_truth", "LensOfTruth"),
  "ct:door": ["small_key_icon", "QuestIconSmallKey"], "ct:enter": ["boss_key_icon", "QuestIconDungeonBossKey"],
  "ct:snap": item("picto_box", "ClaimCheck"), "ct:moves": item("kamaro_mask", "MaskSpooky"),
  "ct:pose": item("fierce_deity_mask", "MaskGoron"), "ct:surprise": item("all_night_mask", "MaskSpooky"),

  // Bosses, fighters and what their fights refuse
  boss: item("odolwas_remains", "MaskSkull"), charge: item("goron_mask", "MaskGoron"),
  slam: item("powder_keg", "Hammer"),
  volley: item("bow", "Slingshot"), summon: item("captains_hat", "MaskSkull"), grab: item("hookshot", "GoronsBracelet"),
  swipe: item("razor_sword", "SwordBiggoron"), spin: item("great_fairys_sword", "Boomerang"),
  beam: item("light_arrow", "ArrowLight"), breath: item("fire_arrow", "DinsFire"), rain: item("ice_arrow", "ArrowIce"),
  burrow: item("bombchu", "Bombchu"), orbs: item("bottled_fairy", "BottleFairy"),
  vanish: item("stone_mask", "NayrusLove"),
  rest: item("all_night_mask", "OddPotion"), attack: item("gilded_sword", "SwordMaster"),
  "refuse:heal": item("red_potion", "BottlePotionRed"), "refuse:magic": ["big_magic_jar_icon", "QuestIconMagicJarBig"],
  "refuse:masks": item("mask_of_truth", "MaskTruth"), "refuse:explosives": item("bomb", "Bomb"),
  "music:fight": item("fierce_deity_mask", "SwordMaster"), "music:big": item("odolwas_remains", "SwordBiggoron"),
  "music:room": item("ocarina_of_time", "OcarinaOfTime"),
  "music:other": [["song_note_icon", { tint: C }], ["SongNote", { tint: OC }]],
  "boss:easy": item("kokiri_sword", "SwordKokiri"), "boss:normal": item("razor_sword", "SwordMaster"),
  "boss:hard": item("gilded_sword", "SwordBiggoron"), "boss:angry": item("fire_arrow", "ArrowFire"),
  "armour:none": item("bunny_hood", "TunicKokiri"), "armour:front": item("heros_shield", "ShieldHylian"),
  "armour:opening": item("mirror_shield", "ShieldMirror"), "armour:down": item("goron_mask", "TunicGoron"),

  // What people say and do
  "talk:gives": item("land_deed", "ZeldasLetter"), "talk:takes": item("adults_wallet", "GiantsWallet"),
  "talk:asks": item("mask_of_truth", "MaskTruth"), "talk:heals": item("bottled_fairy", "BottleFairy"),
  "talk:remembers": item("bombers_notebook", "Prescription"),
  "talk:shop": [["rupee_counter_icon", { tint: [200, 255, 100] }],
    ["rupee_counter_icon", { tint: [200, 255, 100] }]],

  // Items and what they do, by the drawings' names
  "gi:arrow-fire": item("fire_arrow", "ArrowFire"), "gi:arrow-ice": item("ice_arrow", "ArrowIce"),
  "gi:arrow-light": item("light_arrow", "ArrowLight"), "gi:arrows": item("quiver_30", "Quiver30"),
  "gi:bag": item("bomb_bag_20", "BombBag20"), "gi:beans": item("magic_beans", "MagicBean"),
  "gi:boss-key": ["boss_key_icon", "QuestIconDungeonBossKey"], "gi:bottle": item("empty_bottle", "BottleEmpty"),
  "gi:box": item("picto_box", "ClaimCheck"), "gi:heart-container": ["heart_container_icon", "QuestIconHeartContainer"],
  "gi:heart-piece": ["piece_of_heart_icon", "QuestIconHeartPiece"], "gi:hook": item("hookshot", "Hookshot"),
  "gi:keg": item("powder_keg", "BombBag40"), "gi:lens": item("lens_of_truth", "LensOfTruth"),
  "gi:magic": ["big_magic_jar_icon", "QuestIconMagicJarBig"], "gi:milk": item("bottled_full_milk", "BottleMilkFull"),
  "gi:nuts": item("deku_nut", "DekuNut"), "gi:potion-red": item("red_potion", "BottlePotionRed"),
  "gi:potion-blue": item("blue_potion", "BottlePotionBlue"),
  "gi:potion-green": item("green_potion", "BottlePotionGreen"),
  "gi:stick": item("deku_stick", "DekuStick"), "gi:tear": item("moons_tear", "ArrowIce"),
  "gi:thing": item("moons_tear", "ArrowLight"),
  "gi:book": item("bombers_notebook", "Prescription"),
  "item:nothing": item("empty_bottle", "BottleEmpty"), "item:item": item("moons_tear", "ArrowLight"),
  "use:fire": item("fire_arrow", "DinsFire"), "use:flag": item("ocarina_of_time", "OcarinaOfTime"),
  "use:guard": item("mirror_shield", "NayrusLove"), "use:none": item("stone_mask", "SoldOut"),
  "use:return": item("pendant_of_memories", "FaroresWind"), "use:shot": item("slingshot", "Slingshot"),
  "use:smash": [["powder_keg_icon", { oot: "ItemIconHammer" }], "ItemIconHammer"],
  "use:swing": item("great_fairys_sword", "SwordBiggoron"),
  "use:throw": [["blast_mask_icon", { oot: "ItemIconBoomerang" }], "ItemIconBoomerang"],

  // The palette's kinds and a map's
  "cat:creatures": item("odolwas_remains", "MaskSkull"), room: ["dungeon_map_icon", "QuestIconDungeonMap"],
  area: ["compass_icon", "QuestIconDungeonCompass"], "area:foes": both("map_boss_icon", { tint: [255, 90, 60] }),
  "kind:dungeon": ["boss_key_icon", "QuestIconDungeonBossKey"], "kind:indoors": item("room_key", "Chicken"),
  "kind:normal": [["three_day_clock_sun_hour", { tint: [255, 255, 155] }], "QuestIconMedallionLight"],
  "door:hall": both("message_arrow", { tint: C, turn: -90 }),
  "door:opening": both("message_arrow", { tint: A, turn: -90 }),
  "door:passage": both("message_arrow", { tint: B, turn: -90 }),
  "lock:none": both("button_background", { tint: B }), "lock:cleared": item("kokiri_sword", "SwordKokiri"),
  music: [["song_note_icon", { tint: NOTE }], ["SongNote", { tint: NOTE }]],
  rule: item("bombers_notebook", "Prescription"),
  thing: item("moons_tear", "NayrusLove"),

  // Each kind of model, until it's drawn or while there's no copy of its game
  "stand:people": item("couples_mask", "MaskKeaton"), "stand:link": ["link_human_face_icon", "ItemIconTunicKokiri"],
  "stand:enemies": both("map_boss_icon", { tint: [200, 200, 190] }),
  "stand:bosses": both("map_boss_icon", { tint: [255, 90, 60] }),
  "stand:animals": item("romani_mask", "Chicken"), "stand:items": item("moons_tear", "ArrowLight"),
  "stand:masks": item("keaton_mask", "MaskKeaton"), "stand:props": item("powder_keg", "BombBag20"),
  "stand:plants": item("magic_beans", "MagicBean"), "stand:doors": ["small_key_icon", "QuestIconSmallKey"],
  "stand:machines": ["compass_icon", "QuestIconDungeonCompass"], "stand:buildings": item("room_key", "ClaimCheck"),
  "stand:effects": item("bottled_fairy", "BottleFairy"),

  // Connections, and how a thing moves
  "wire:link": item("hookshot", "Hookshot"), "wire:cause": ["boss_key_icon", "QuestIconDungeonBossKey"],
  "wire:effect": item("moons_tear", "ArrowLight"),
  "motion:still": both("button_background", { tint: GREY }), "motion:bob": col(UP, DOWN), "motion:lift": both(...UP),
  "motion:slide": row(LEFT, RIGHT), "motion:spin": [["timer_clock_icon", {}], ["timer_clock_icon", {}]],
  "motion:rock": row(LEFT, DOWN, RIGHT), "motion:float": item("bottled_fairy", "BottleFairy"),
  "motion:circle": [["magic_arrow_equip_effect", { tint: C }], ["MagicArrowEquipEffect", { tint: OC }]],
  "motion:face": item("lens_of_truth", "LensOfTruth"), "motion:path": row(FOE, RIGHT, FOE),
  "path:back": row(LEFT, RIGHT),
  "path:round": [["magic_arrow_equip_effect", { tint: C }], ["MagicArrowEquipEffect", { tint: OC }]],
  "gate:up": both(...UP), "gate:down": both(...DOWN), "gate:aside": both(...LEFT),
  "gate:away": item("stone_mask", "MaskSpooky"),
  "move:chase": row(FOE, RIGHT), "move:flee": row(LEFT, FOE), "move:keep": row(LEFT, FOE, RIGHT),
  "move:stay": both(...FOE),
  "move:hops": col(UP, FOE), "move:circle": item("mask_of_truth", "Boomerang"),
  "idle:stand": both(...FOE), "idle:wander": row(LEFT, FOE, RIGHT), "idle:buried": col(FOE, DOWN),
  "idle:patrol": row(FOE, RIGHT, FOE),
  "solid:box": both("ground_floor", { slab: true }), "solid:none": item("stone_mask", "MaskSpooky"),
  "solid:round": item("powder_keg", "GoronsBracelet"),
  "touch:hurt": both("heart_half", HEARTS), "hit:break": item("bomb", "Bomb"),
  "tough:weak": count(1, ["heart_full", HEARTS]), "tough:normal": count(2, ["heart_full", HEARTS]),
  "tough:tough": count(3, ["heart_full", HEARTS]), "tough:mighty": count(4, ["heart_full", HEARTS]),
  "size:small": both("map_boss_icon", { tint: C, part: 0.4 }),
  "size:normal": both("map_boss_icon", { tint: C, part: 0.6 }),
  "size:big": both("map_boss_icon", { tint: C, part: 0.8 }), "size:huge": both("map_boss_icon", { tint: C }),
  "wait:short": both("timer_clock_icon", { part: 0.6 }), "wait:long": both("timer_clock_icon"),
  "boss:flame": item("fire_arrow", "DinsFire"), "boss:custom": item("fierce_deity_mask", "MaskGerudo"),

  // Words, and the boxes they're in
  "talk:says": item("letter_to_kafei", "ZeldasLetter"), "talk:only-if": item("mask_of_truth", "MaskTruth"),
  "talk:forgets": item("stone_mask", "MaskSpooky"), "talk:end": both("message_end_square", { tint: [50, 130, 255] }),
  "text:name": ["link_human_face_icon", "ItemIconTunicKokiri"],
  "text:newbox": both("message_continue_triangle", { tint: [50, 130, 255] }),
  "box:plain": item("letter_to_kafei", "ZeldasLetter"), "box:tatl": item("bottled_fairy", "BottleFairy"),
  "box:sign": both("message_sign_background", { tint: [150, 100, 60] }),
  "box:top": col(UP, ["button_background", { tint: GREY }]),
  "box:bottom": col(["button_background", { tint: GREY }], DOWN), "box:title": item("mask_of_truth", "MaskTruth"),

  // Playing, and the cutscenes' cards
  "play:keys": both("button_background", { tint: A, over: { mm: "a_button_symbol", oot: "ABtnSymbol" } }),
  "play:pad": row(LEFT, UP, RIGHT),
  "ct:act": item("kamaro_mask", "MaskKeaton"), "ct:arrival": ["boss_key_icon", "QuestIconDungeonBossKey"],
  "ct:black": item("stone_mask", "MaskSpooky"), "ct:blank": item("empty_bottle", "BottleEmpty"),
  "ct:face": item("keaton_mask", "MaskKeaton"),
  "ct:face-to": row(LEFT, ["link_human_face_icon", { oot: "ItemIconMaskKeaton" }]),
  "ct:fade_in": [["three_day_clock_sun_hour", { tint: [255, 255, 155] }], "QuestIconMedallionLight"],
  "ct:fade_out": [["three_day_clock_moon_hour", { tint: [155, 205, 255] }], "QuestIconMedallionShadow"],
  "ct:follow": item("mask_of_scents", "LensOfTruth"), "ct:look": item("lens_of_truth", "LensOfTruth"),
  "ct:move": both(...RIGHT),
  "ct:orbit": [["magic_arrow_equip_effect", { tint: C }], ["MagicArrowEquipEffect", { tint: OC }]],
  "ct:place": both("message_arrow", { tint: C }), "ct:reveal": item("great_fairy_mask", "NayrusLove"),
  "ct:shake": item("powder_keg", "Hammer"),
  "ct:silence": [["song_note_icon", { tint: GREY }], ["SongNote", { tint: GREY }]],
  "ct:still": item("picto_box", "ClaimCheck"), "ct:talk": item("letter_to_kafei", "ZeldasLetter"),
  "ct:turn": row(LEFT, RIGHT), "ct:two": item("couples_mask", "MaskGerudo"),
  "ct:walk": item("bunny_hood", "BootsKokiri"),
};

// The attacks' and the items' uses, by the names their pages give them
const CARDS = "charge slam volley summon grab swipe spin beam breath rain burrow orbs vanish rest".split(" ");
for (const k of CARDS) ICONS["attack:" + k] = ICONS[k];
for (const k of CARDS.slice(0, 5)) ICONS["glyph:" + k] = ICONS[k];
for (const k of "none flag shot fire swing throw smash guard return".split(" ")) ICONS["glyph:" + k] = ICONS["use:" + k];
Object.assign(ICONS, { "glyph:heal": both("heart_full", HEARTS), "glyph:magic": ICONS["refuse:magic"],
  "glyph:rupees": ICONS["talk:shop"], "glyph:mask": item("keaton_mask", "MaskKeaton") });

// What Link can begin with (app/link.js), each as Majora's Mask's own menu has it: the maker's name for it, and the
// picture's after a colon where it isn't the same
const HAS = "ocarina:ocarina_of_time bow fire_arrow ice_arrow light_arrow bombs:bomb bombchus:bombchu sticks:deku_stick " +
  "nuts:deku_nut beans:magic_beans keg:powder_keg pictograph:picto_box lens:lens_of_truth hookshot " +
  "great_fairy_sword:great_fairys_sword deku_mask goron_mask zora_mask fierce_deity_mask giants_mask bunny_hood " +
  "stone_mask blast_mask great_fairys_mask:great_fairy_mask captains_hat garos_mask:garo_mask gibdo_mask mask_of_truth " +
  "mask_of_scents don_geros_mask:don_gero_mask bremen_mask keaton_mask romanis_mask:romani_mask " +
  "circus_leaders_mask:circus_leader_mask postmans_hat couples_mask kafeis_mask kamaros_mask:kamaro_mask all_night_mask " +
  "kokiri:kokiri_sword razor:razor_sword gilded:gilded_sword hero:heros_shield mirror:mirror_shield empty:empty_bottle " +
  "red_potion green_potion blue_potion fairy:bottled_fairy milk:bottled_full_milk chateau:chateau_romani spring_water " +
  "hot_spring_water fish:bottled_fish bugs:bottled_bug poe:bottled_poe big_poe:bottled_big_poe " +
  "mushroom:bottled_mushroom deku_princess:bottled_deku_princess";
for (const it of HAS.split(" ")) {
  const [name, picture = name] = it.split(":");
  ICONS["has:" + name] = both(picture + "_icon", { mm: true });
}

// The small line icons' (ui/index.js Icon), the same way: a glyph of a game's, or one of its pictures
export const GLYPHS = {
  undo: ICONS["ui:undo"], redo: ICONS["ui:redo"], play: ICONS["play:play"], build: ICONS["ui:build"],
  save: ICONS["ui:save"],
  open: ICONS["ui:open"], chip: ICONS["ui:disc"], trash: ICONS["tool:eraser"], link: item("hookshot", "Hookshot"),
  inspect: ICONS["ui:show-me"], copy: item("mirror_shield", "ShieldMirror"), sun: ICONS["ui:theme"],
  moon: [["three_day_clock_moon_hour", { tint: [155, 205, 255] }], "QuestIconMedallionShadow"],
  flag: ICONS["ui:start"], ok: ICONS["ui:hint-ok"], warn: ICONS["ui:hint-warn"], error: ICONS["ui:hint-error"],
  down: both("message_continue_triangle", { tint: "ink" }), caret: both("message_continue_triangle", { tint: "ink" }),
  up: both("message_continue_triangle", { tint: "ink", turn: 180 }),
  right: both("message_continue_triangle", { tint: "ink", turn: -90 }),
};
