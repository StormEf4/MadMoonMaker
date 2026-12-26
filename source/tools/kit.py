#!/usr/bin/env python3
"""
The mod's own commands for working on it: the scaffolding that writes a new thing's boilerplate, every line in every
list it needs, so nothing is forgotten and nothing is written by hand (docs/how-it-works.md, "The scaffolding:
tools/kit.py"). Each command writes only the mod's own files, except the two lines that are still in the patch (an
actor's line in the actor table, a song's in the sequence table): those it edits in the decomp and saves into the patch
at once, as save-patch does. Every command but save-patch refuses to run while the decomp's vanilla files aren't exactly
what the patch has (edits not saved yet, or a patch newer than the decomp: run scripts/setup.sh), and each prints what
it did and what's left to do by hand. Then run scripts/check.sh.

  save-patch   saves the edits made to the decomp's vanilla files into the patch, patches/0001-mod-hooks.patch
               (what `git -C decomp diff > patches/0001-mod-hooks.patch` does). Do it before anything runs
               scripts/setup.sh: setup resets the vanilla files whenever the patch changes, and refuses to while
               they have edits the patch doesn't have.
  slots        the actor table's free slots: unset in the game, and not taken by the mod.
  new-actor Name --kind prop|itemaction|npc|enemy|boss|room_boss|event|solid|minigame [--traits T,...] [--slot 0xNN]
               [--model m | --object m | --skeleton m | --body OBJECT_X:gXSkel:gXAnim[:gXAnim2] [--scale S] | --plain]
               [--quest NAME] [--schedule] [--shop] [--about "..."]
               an actor in the first free slot: its actor table line (saved into the patch), its overlay from
               tools/templates/ (boss.c.in for a boss in the open, boss_room.c.in for one fought in a room of a
               dungeon or a building, event.c.in for a puzzle or an event on the kit's general names, mod_event.h,
               solid.c.in for a solid piece with a behaviour of its own, mod_solid.h, enemy.c.in for an enemy on the
               kit's general names for fighting and its overlay kit, mod_enemy.h, npc.c.in for a person on the
               kit's conversations, mod_talk.h, minigame.c.in for a minigame's host, blade_fx.c.in for a blade's
               effects' actor, actor.c.in for a prop or an item action), its actor
               traits row (0 with no traits; a boss is GATHER_IMMUNE and NO_STOMP unless told otherwise, a solid piece
               NO_LIFT, a minigame's host NOT_PERSON, a blade's effects' actor HOOK_PASSES, GATHER_IMMUNE and
               NO_LIFT), its
               size budget, its input owner (a boss in the open, for its challenge), a boss's encounter (off) and save
               lines in the boss kit's tables (z_mod_boss_spawn.c), an event's place flag (a cycle row of the
               save-flag registry, mod_flags.h written again), a solid piece's shape (a stand-in in
               tools/gen_solid_pieces.py's SHAPES, its file written and its check_generated line in scripts/check.sh),
               a person's texts (new-text's: a greeting with three choices, its gift's and the rest, Tatl's hint on it),
               its gift's place flag (a cycle row) and its model's generator (tools/gen_<name>_model.py from
               tools/templates/person.py.in, its file written and its check_generated line), for a minigame its line
               in src/mod_games.def (its best score's slot) and its three texts (minigame.c.in: a person who offers a
               run to a mark against the HUD's timer when Link talks to it, its offer a yes-or-no question on ModTalk,
               on the kit's ModGame, mod_game.h; --quest NAME: the quest it begins and finishes), for a blade's
               effects' actor (--kind blade_fx --blade LINE [--flat]) the line's fx column (fxFlat with --flat:
               refused on a line that never FLATTENS, or a column already set), and spec/mod_overlays.inc
               written again.
               A person's variants (npc.c.in's blocks): --schedule, hours
               (src/mod_schedule.h: a table read from the clock, the morning at home, the afternoon walking a path of
               its own, the evening at its end, away after midnight); --shop, a shopkeeper (src/mod_shop.h: its stock
               sold across its counter, a shopkeeper's texts instead of a person's, and what it sells once ever a keep
               place flag, MOD_PLACE_FLAG_<NAME>_SOLD).
               A character starts on the skeleton kit: a prop, an item action, a person, an enemy, a boss or a room
               boss gets a stand-in rig of its own, tools/models/<name>_body.py from tools/templates/rig.py.in (a
               wooden puppet at its kind's size, RIG_KINDS), imported into its overlay (its two check_generated
               lines) and animated, unless --skeleton or --body names one; --plain starts it without a skeleton.
               --skeleton m (a kind whose template has @if skeleton blocks) animates the skeleton tools/models/m.py
               on the skeleton kit (src/kit/mod_anim.inc.c): its joint tables in its struct, its first animation
               looping and its second played every few seconds (a prop's) or in an attack (an enemy's bite, a
               boss's swipe), its head turned toward Link; an actor's own skeleton's files are written into its
               overlay.
               --body OBJECT_X:gXSkel:gXAnim[:gXAnim2] animates a skeleton of the game's own the same way, named by
               symbol (a self-contained Flex one: refused otherwise; tools/kit.py object OBJECT_X shows them), its
               profile's object OBJECT_X, drawn after its vanilla actor's setup display list, at --scale (0.01).
  new-foreign oot_<what> --from oot --kind object|data --object OBJECT_X [--reads SEG=OBJECT_Y] [--draw S,...]
               [--model tools/gen_<what>_model.py] [--about "..."]
  new-foreign oot_<what> --from oot --kind scene --scene SCENE_X --rooms N,... [--title "..."] [--text-from 0xNNNN
               [--text-to 0xNNNN]] [--about "..."]
               a piece of another game (docs/how-it-works.md, "Pieces of other games: the fill"): its line in
               src/mod_foreign.def (the next id: its record and mark in the ROM's fill table), its description from
               tools/templates/foreign.py.in (tools/fills/<name>.py: the object it's made from, its roots to fill in),
               and its hole: an object of the mod's own (its src/mod_objects.def line, its file written by
               tools/foreign.py hole, uncompressed in spec/mod_objects.inc, a starting size budget) or a data file
               (spec/mod_foreign.inc). Then tools/foreign.py write with your ROM makes its program and header.
               --model: the mod's own data beside an object's hole (an aura, a burst), its modelkit generator from
               tools/templates/foreign_model.py.in writing <segment>_model.c and .h (check.sh's lines), linked after
               the hole in its object (the description's MODEL; tools/check_foreign.py).
               --kind scene: a scene of the mod's own made of the other game's scene (docs/adding-things.md, "A scene
               of another game's"): its line in src/mod_scenes.def (mod_<what>, SCENE_DRAW_CFG_MAT_ANIM), a
               MOD_FOREIGN_SCENE line for its scene file and one for each room of --rooms, their one description
               (tools/fills/<name>.py, an oot.ScenePiece) and the scene's (tools/scenes/mod_<what>.py, a ForeignScene
               from tools/templates/foreign_scene.py.in: with your ROM, the other game's spawns, halls and exits
               written in as a start), its title; with your ROM, tools/foreign.py write and its files.
  new-module name [--about "..."]
               a code-segment module, src/code/z_mod_<name>.c and src/mod_<name>.h, with its spec/mod_code.inc line
               and its row in the lifecycle dispatcher (sModules, z_mod_hooks.c).
  new-item NAME --fight allowed|limited|refused [--can F,...] [--forms all|human,deku,...] [--module m] [--title "..."]
               a pouch item, ITEM_MOD_<NAME>: its line in src/mod_items.def (the next place, so the next id), its pouch
               flag in a free bit of the save-flag registry, its icon and name (a stand-in in tools/item_<name>.py, a
               line in gen_item_textures.py's ITEMS), its C button's handler in its module (made if it's new).
               [--text-from 0xNNNN [--text-to 0xNNNN]]: its "got it" box in a part's band, as new-text --from/--to.
               Its tick box in the item pool (src/mod_pool.def, the patcher's page): an entry of its own, or with
               --pool-with ITEM_MOD_X that item's (one thing to the player). tools/kit.py list pool.
  new-blade NAME [--two-handed] [--src MOD_SRC_X] [--fight allowed|limited|refused] [--can F,...] [--title "..."]
               [--about "..."]
               a blade Link can swing on B, MOD_BLADE_<NAME>: its line at the end of src/mod_blades.def (its place is
               its id and its bit of modSave.bladeOwned and bladeFlat; owned by its bit, offered in the blade slot,
               its numbers the game's, no look yet; its fight rule and MOD_CAN_* flags its ability line's), its icon
               and name (a stand-in in tools/blade_<name>.py from tools/templates/blade.py.in, a line in
               gen_item_textures.py's BLADES). Given with ModBlade_Give.
  new-ability power|item|mask NAME --fight allowed|limited|refused [--can F,...] [--about "..."]
               a line in the ability registry (z_mod_ability.c); a power is also a new ModPower (mod_ability.h).
  new-text DEFINE "box" ["box"...] --header src/mod_x.h [--tatl] [--wrap [N]] [--choices C1 C2 [C3] | --event |
               --tatl-hint] [--from 0xNNNN [--to 0xNNNN]] [--about "..."]
               a message in the next free id of 0x3E00-0x3EFF (assets/text/mod_message_data.h) and its define. In a
               box, \\n (a backslash and an n) starts a line; each argument is a box. --wrap breaks lines at the box's
               width (the font's own widths: tools/textkit.py; 201 px in the plain box, 194 in Tatl's), or at N px,
               and boxes at four lines; without it, a line wider than its box is refused.
               --choices: a question, its two or three choices the last box's last lines (TWO_CHOICE or
               THREE_CHOICE, in green), the question in the lines left (a conversation's ASK line, mod_talk.h).
               --event: the box ends waiting for its actor (EVENT). --tatl-hint: Tatl's C-up hint on an actor
               (ModTatl_SetHint), the define MOD_<FEATURE>_HINT_<NAME> = the next hint id from 0x65, its message
               0x1900 plus it, Tatl's box. --from 0xNNNN [--to 0xNNNN]: the first free id at or above it (a part's
               band, so parts written at once never take one id), refused past --to.
  new-quest NAME --steps "..." ["..."...] [--step-names A,B,...] [--title "..."] [--cycle] [--from 0xNNNN [--to
               0xNNNN]] [--about "..."]
               a quest of the quest log, MOD_QUEST_<NAME>: its line in src/mod_quests.def (the next place, so the next
               nibble of the save) and its steps' messages, in a row of free ids (its title in red over each step, the
               step broken at the box's width in px; their defines MOD_QUEST_TEXT_<NAME>_<n> in src/mod_quest.h). Kept through
               the Song of Time, or with --cycle begun again each cycle. Moved on with ModQuest_Advance (mod_quest.h).
               --step-names: its steps' names, MOD_QUEST_<NAME>_STEP_<A> 1... beside its texts (the code and tables
               name a step, never its number); --from/--to: its texts in a part's band, as new-text's.
  new-devtool NAME [--title "..."] [--on] [--from 0xNNNN [--to 0xNNNN]] [--about "..."]
               a tool of the developer kit, MOD_DEV_<NAME>: its line at the end of src/mod_dev.def (its place is its
               bit in what the flash keeps for every file), its name on the title screen's Options page (--title: the
               file select font's letters, digits, space, - . :, at most 13), on in a new flash with --on, and its two
               boxes in the Developer Kit's menu (new-text --choices: while it's off and while it's on,
               MOD_DEV_TEXT_<NAME>_OFF and _ON in src/mod_dev.h; --from/--to: in a part's band, as new-text's). What
               it does asks ModDev_On(MOD_DEV_<NAME>).
  new-body NAME --piece PIECE --wear-body MODWEAR_BODY_X [--kind limbs|own] [--skeleton-form FORM] [--size N/D]
               [--taller N] [--tunic R,G,B] [--home SCENE_X|anywhere] [--rules gModBodyRules<Name>|none]
               [--actor ACTOR_X|none] [--voice NA_SE_X|0] [--about "..."]
               a body drawn on Link's human form (the body kit, src/mod_body.h): its line at the end of
               src/mod_bodies.def (its id MODBODY_<NAME>, its place after MODBODY_LINK) from
               tools/templates/body_line.def.in, its look's wear line (MOD_WEAR_BODY_<NAME>: MODWEAR_STORY |
               MODWEAR_BODY, no places) at the end of src/mod_wears.def, and its places function in
               src/code/z_mod_body.c (tools/templates/body_places.c.in: ModForeign_Has asked first, then its piece
               header's SKEL, EYES and MOUTHS), declared in src/mod_body.h; checked by tools/check_bodies.py before
               anything is written. Its piece is an object packed for segment 0x0E (its description's out_seg; a limbs
               body's skeleton limbs=21, flex=18). An own body's draw is its actor's (--actor), and --voice its voice
               block. Made his with ModBody_Become, asked with ModBody_Is.
  new-seq name --restore|--no-restore [--title "..."]
               a song: its composer from tools/templates/theme.py.in (tools/gen_<name>_theme.py, a stand-in tune), the
               .seq it writes, its check_generated line in scripts/check.sh, its spec/mod_sequences.inc line and its
               DEFINE_SEQUENCE line (NA_BGM_<NAME>, SEQ_FLAG_RESTORE or not) at the end of src/mod_sequence_table.h
               (the mod's songs, which the game's sequence table includes after its own).
  new-sfx name --bank player|item|environment|enemy|system|voice [--importance 0xNN] [--about "..."]
               a sound effect of the mod's own, NA_SE_MOD_<NAME>: its line in src/mod_sfx.def (its bank's next id
               after the game's) and its sound from tools/templates/sfx.py.in (tools/sfx/<name>.py, two stand-in notes
               on the bank's font), written into sequence 0 by tools/gen_sfx.py. Played as any of the game's.
  new-sfx-block name --bank voice --like NA_SE_X [--count 32] [--map tools/sfx/<name>.py] [--about "..."]
               a block of sound effects mirroring the game's from --like on, in order (a body's voice: one offset,
               the body line's voice column, turns each of Player's voice calls into the block's): its lines
               NA_SE_MOD_<NAME>, _01 on, in src/mod_sfx.def, each with its game line's importance and flags; its map
               tools/sfx/<name>.py (SLOTS: each slot's sound or None, silent; SOUNDS: each sound's builder), a stand-in
               written from tools/templates/sfx_block.py.in without --map. A sound's first slot is its line
               (DEFINE_MOD_SFX), each later one DEFINE_MOD_SFX_AS it, a silent one DEFINE_MOD_SFX_AS MOD_SFX_SILENT.
  new-instrument name [--wav FILE | --synth bell|pluck|tone|noise | --foreign LOW,NORMAL,HIGH --ranges LO,HI]
       [--base-note C4] [--rate N] [--about "..."]
               an instrument of the mod's own soundfont, SF41_<NAME>: its description from
               tools/templates/instrument.py.in (tools/instruments/<name>.py: your recording, copied into
               assets/audio/samples/Mod/, or a stand-in sound seqkit writes), and the font, its samples' bank, their
               places in the ROM layout and sequence 0's include of it written by tools/gen_soundfont.py. A voice is a
               sound effect on it; a song names the font (seqkit's fonts). --foreign: another game's three samples
               (sample lines of src/mod_foreign.def), key-ranged, each a placeholder of zeros the patcher fills.
  new-place add|skip|replace|door|exit|transition|drop SCENE_X [--room N] [--actor ACTOR_X] [--new-actor ACTOR_Y]
               [--params P] [--pos x,y,z] [--rot x,y,z] [--new-pos x,y,z] [--exit N | --new] [--to SCENE,spawn]
               [--way-back]
               [--arrive x,y,z [--arrive-room N] [--arrive-yaw D]] [--any-layer] [--off-ground] [--object OBJECT_X]
               [--flags NOT_ENEMY,ALL_ROOMS,LEAVE_OUT] [--half-days day|night|BITS] [--about "..."]
               [--entry ROOM:INDEX[@LAYER]] [--door INDEX[@LAYER]] [--on-floor] [--near-spawn N | --near x,z]
               [--item ITEM_MOD_X [--text MOD_X_TEXT_GOT] [--quest NAME:n] [--need-quest NAME:n]]
               a line of the scene additions table (sPlaceLines, src/code/z_mod_place.c) from
               tools/templates/place_line.c.in: an actor added to a room, an entry of its own left out or replaced, a
               door out of the scene (its own exit, the next free from 0x40; --way-back, on by itself into a scene of
               the mod's that leads back, takes Link back out through it), an exit sent elsewhere, a door between
               rooms changed, a new exit (--new: 0x12, a threshold's, MOD_SOLID_THRESHOLD; with --way-back, on by
               itself into a scene of the mod's that leads back, Link comes back to --pos). Its object is its actor's
               profile's (--object for an actor whose profile names
               GAMEPLAY_KEEP but that picks its object by its params: warned of); the line is checked as
               tools/check_places.py checks the table before it's written. Its condition is the scene alone
               (--any-layer: on every layer of it): add the rest by hand. Read from your ROM (decomp/extracted):
               --entry (skip, replace) and --door (transition) fill the actor, its place and its room from the
               room's or scene's list as tools/kit.py room numbers it; --on-floor (add, door) puts --pos x,?,z on the
               floor there, refusing water, an exit, a void or no floor; --near-spawn N or --near x,z (door) finds
               its place and facing as the trial's door is found. --arrive (exit) lands Link at a spot of the
               scene it leads into, facing --arrive-yaw, in --arrive-room (MODPLACE_ARRIVE: the game's respawn data,
               and a void-out or game over there brings him back to it), checked against your ROM. drop (--entry
               the enemy, --new-actor ACTOR_EN_MOD_PICKUP): that enemy (the one whose home is the entry's place)
               beaten drops --item where it fell, until Link has it (MODCOND_NOT_ITEM), from --need-quest's step (a
               MOD_FLAG_QUEST need); the pickup's row is written too (its sRows, EN_MOD_PICKUP_<ITEM> in its header,
               the line's params, and the header of --text, its "got it" box), and taking it moves --quest on.
  new-solid NAME --does still|move|turn|rise|floor_switch|heavy_switch|crystal|fall [--shape Shape] [--speed S]
               [--travel x,y,z] [--about "..."]
               a solid piece, MOD_SOLID_<NAME>: its line in src/mod_solids.def (run by the kit's overlay,
               ovl_Obj_Mod_Solid), a stand-in shape in tools/gen_solid_pieces.py if its shape is new (a stone block:
               make it what it is), and the overlay's solid_pieces.inc.c written again. Place it with new-place add
               SCENE_X --actor ACTOR_OBJ_MOD_SOLID and its params MODSOLID_PARAMS(MOD_SOLID_<NAME>, flag, variant).
  new-scene name [--title "..."] [--rooms N] [--dungeon] [--outdoor] [--region R] [--about "..."]
               a scene of the mod's own, mod_<name>: its line in src/mod_scenes.def (the next scene id from 0x71 and
               entrance scene from 0x6E, SCENE_MOD_<NAME> and ENTR_SCENE_MOD_<NAME>), its description from
               tools/templates/scene.py.in (tools/scenes/mod_<name>.py: N stand-in stone halls in a row, the first with
               a passage out, the way back, doors between them; --dungeon: a dungeon's rooms, GAMEPLAY_DANGEON_KEEP and
               shutters; --outdoor: no ceilings, the game's sky and its light through the day; --region: the world
               map's region, CLOCK_TOWN...), its files written by tools/gen_scenes.py (src/scenes/mod_<name>/, the
               entrances, regions and spec/mod_scenes.inc again) with their check_generated lines in scripts/check.sh,
               and with --title its title card's message (new-text, src/mod_scene_titles.h). Link gets in through a
               door: new-place door ... --to MOD_<NAME>,0.
  scene-files mod_<name>
               a scene's files written again from its description, with a check_generated line for each room (taken
               out for a room it no longer has, and its file with it), and its line's draw config as its animated
               materials want it: after anything in its description changes.
  new-model name --from assets/models/<name>/<file> [--object | --solid | --room] [--actor Prefix_Name]
               [--about "..."]   |   new-model name --rig [--object] [--actor Prefix_Name] [--about "..."]   |
               new-model name --object --modelkit [--about "..."]
               a model made in Blender (an OBJ with its MTL, a .gltf or a .glb, in assets/models/: the user's own,
               never the ROM's), imported: its description tools/models/<name>.py from tools/templates/model.py.in
               (its scale, axes, each material's texture format, alpha and surface, its collision, where it goes),
               tried first (the importer's refusals stop it), and where it goes: an actor's own model (the default:
               written into its overlay with --actor, or by new-actor ... --model <name> later), an object of the
               mod's own (--object: OBJECT_MOD_<NAME>, its line in src/mod_objects.def, its file and header in
               src/objects/object_mod_<name>/, spec/mod_objects.inc again), a solid piece's shape (--solid: a line in
               tools/gen_solid_pieces.py's SHAPES) or a scene's room (--room: modelkit.imported_room in its scene's
               description), each generated file with its check_generated line in scripts/check.sh.
               (new-actor ... --model <name> makes an actor drawing an actor's own model, --object <name> one drawing
               an object of the mod's own, its profile naming it.) A glTF with an armature its mesh is bound to is a
               skeleton and its animations in the game's own formats (6.7, tools/animkit.py: its description's
               skeleton=Skin(...), each of the file's animations looping until it says otherwise), an actor's own (its
               .inc.c and its <name>_model.h: its limbs' numbers) or an object's; --rig writes a skeleton built in
               Python instead (tools/templates/rig.py.in: a stand-in wooden puppet, its limbs and keyed animations).
               (new-actor ... --skeleton <name> makes an actor that animates it, on the skeleton kit.) --object
               --modelkit writes an object of the mod's own built in Python on tools/modelkit.py instead: its
               generator tools/gen_<name>_model.py from tools/templates/object_model.py.in (a stand-in shape, tried
               first), its object's line, its file and header written by it (--object and --header <name>, each with
               its check_generated line), the ROM layout and a starting size budget.
  new-song NAME --notes <v><v --does note|warp|module [--to SCENE,spawn] [--module m]
               --fight allowed|limited|refused [--can F,...] [--known | --untaught] [--title "..."]
               [--teacher Prefix_Name] [--about "..."] [--instrument NAME]
               an ocarina song of the mod's own, MOD_SONG_<NAME>: its line at the end of src/mod_songs.def (its
               place is its id, from 0x40: what lastPlayedSong holds when it's played), checked as
               tools/check_songs.py checks them (never a song of the game's or another's of its instrument, inside
               or out); --instrument deku_trumpet (an OCARINA_INSTRUMENT_*) for a song heard only in that
               instrument's free play, which an actor opens (ModSong_OpenFreePlay: a horn), never on the ocarina; its
               learned flag, a keep row of the save-flag registry's PLACES (none with --known); its teaching text
               (MOD_SONG_TEXT_<NAME>, its notes in the buttons' glyphs; none with --untaught, a song Link knows from
               his own story, learned with ModSong_Recall, its notes never in a text or the README: check_songs.py);
               a module song's onSong in its module (made if
               it's new); and with --teacher a person who teaches it (new-actor's lines, its files from
               tools/templates/song_teacher.c.in: talked to, it plays the melody and sets the flag).
  new-game-song NAME --song SONG --scene SCENE_X|any --does note|warp|module|refuse [--when Fn] [--to SCENE,spawn]
               [--module m] [--say "..." [--tatl] [--text-from 0xNNNN [--text-to 0xNNNN]]]
               --fight allowed|limited|refused [--about "..."]
               a song of the game's taken in one place, MOD_GAME_SONG_<NAME>: its line at the end of
               src/mod_game_songs.def (the first that holds wins, the game's own where none does), checked as
               tools/check_songs.py checks them (a free-play song, a real scene, query, text, warp or module, never a
               line hidden by one above); a refusal's box with --say (MOD_GAME_SONG_TEXT_<NAME>, new-text's; Tatl's
               with --tatl, in a part's band with --text-from/--text-to), a module line's onSong in its module (made if
               it's new), --when's header (the src/mod_*.h declaring it) included by z_mod_song.c. Its line in the
               ability registry is its fight column's.
  new-voice NAME --for ACTOR_X [--when Fn] [--then-theirs] [--say "..."] [--about "..."]
               a game person's talk of the mod's, MODVOICE_<NAME> (src/mod_voice.h): its line at the end of
               src/mod_voices.def (asked as Link takes the person's offer, after the squash's and the reactions'
               rows) and its table in ovl_En_Voice/voices.inc.c from tools/templates/voice_table.c.in (a box said
               once a cycle, then the end, or with --then-theirs his own talk), its text (MOD_VOICE_TEXT_<NAME>_1,
               new-text's) and its place flag (a cycle row), checked as tools/check_voices.py checks them.
  game-text ID|GI_NAME
               a message of the game's, read from your own extracted ROM: its box type, icon, boxes and lines a box,
               its choice, its last code and the next message its header names (numbers only, never a word); a GI_
               name is the text Player shows for it (z_player.c's get-item table). How many boxes a route's step reads
               through, for the play test.
  new-game-text NAME --actor ACTOR_X --id 0xNNNN [--count N] [--about "..."]
               the game's own lines by name, MOD_GAME_TEXT_<NAME> (src/mod_game_text.h): its line at the end of
               src/mod_game_texts.def, `count` of a game person's own messages from `id` (refused unless the actor is
               the game's and its own source names the id; with your extracted ROM, each message is checked to be one
               box run ending there: no next message in its header, no choice, each one's shape printed, numbers only).
               A remake shows one with a talk's MODTALK_TEXT_PICKED line after ModTalk_Pick (src/mod_talk.h); never a
               game message by number.
  font [N]
               the game's soundfonts, read from your own extracted ROM (decomp/extracted): without N one row a font
               (its instruments, drums, effects, sample bank and cache policy); with N each instrument's program,
               define (SF<N>_INST_k, what a song or sequence 0 names), envelope and samples by note (rate, length,
               looped or one-shot), each drum's notes, sample and pan, each effect's number and sample, and for fonts
               0 and 1 the lines of sequence 0 that use each instrument. Numbers and the decomp's names only, printed.
  room SCENE_X [room] [--at x,z|x,y,z [--radius R]] [--surfaces] [--header] [--boss-room] [--flags] | room --all
               what a scene's rooms have, read from your own extracted ROM (decomp/extracted): its collision's box and
               water boxes, its spawns, its doors
               between rooms, its paths (a person's MODPATH_SCENE(n)), each room's objects and actors by layer (index,
               ACTOR_ name, place, rotation, params, half-days) and the exits its floors and actors name, with where
               they lead, then the flags its actors name (switch, chest, collectible: who, by room, and the free
               ones by range; --flags prints only that). Numbers only, printed:
               never copied into the repo but as a place line's fields. --all checks that no actor of any scene names
               an exit from 0x40 (where the place lines' doors have theirs). --at x,z: the ground there, each floor
               top first as the boss kit reads it (land, shallow, deep, void; hurts, ice, sinks, steep, exit; safe),
               its material, its exit, the water and the ceiling over it; with a y, the floor found from y + 80, the
               walls within --radius and a --pos ready for new-place. --surfaces: the scene's distinct surfaces
               (floor, wall, ceiling; type, property, material, hookshot...) with their polygons, each named by the
               surface preset that matches it (modelkit.SURFACES). --header (or --settings): the scene's settings
               by layer (sub-keep, sky, light settings, music and ambience, its actor cutscenes, which an actor's cs
               column names) and each room's (type, time speed, echo, wind, shape): look at a game scene of the kind
               you're making before choosing a new room's. With a room, --boss-room: whether a boss's fight can be
               sealed there (ModRoom_Seal): its ways out by the kit's kinds and sides, their count, its type, the
               scene's exit surface types, and each reason it can't.
  survey SCENE_X [--radius R ...] [--least N] [--near-spawn N] [--room N] [--top N] [--map]
               where a boss arena fits in any scene, read from your own extracted ROM (tools/survey_scenes.py): for
               each radius the best centres (flat, dry, no walls or exits, on ground the boss kit takes; their spread,
               roughness, floor types, the nearest spawn with its distance, rise and room, the actors inside), the
               roomiest points with their clear radius, the clear radius at the kit's own spots there (list spots),
               and a row for the best (its three defines and sArenaSpots' line). Numbers only; --map draws a coarse
               map into out/, git-ignored.
  oot scene SCENE_X | room SCENE_X N | object OBJECT_X | collision SCENE_X | collision OBJECT_X OFF |
      skel OBJECT_X OFF [--limb lod|standard] | dl FILE OFF... [--draw 8,9] [--reads 4=OBJECT_X] [--pack] | piece NAME
               [--rom PATH]
               Ocarina of Time, read from your own ROM (US 1.0: --rom, else MOD_OOT_ROM, else one in rom/) with the
               readers (tools/romio/oot.py): a scene's header, rooms, spawns, doors, light settings and collision
               (each surface type's fields, its floors that carry Link into an exit, and whether every value means the
               same in Majora's Mask); a room's shape, objects, actors and its lists walked (triangles, vertices,
               textures, pointer words, calls into the segments its draw sets); an object's file; a skeleton's limbs
               and their lists; display lists in a FILE (OBJECT_X, SCENE_X, SCENE_X:N for a room, file:N), with --pack
               packed into one piece as the fill's program would make it and walked again; a piece of the quest's
               (its description, tools/fills/NAME.py) packed: its size, program, segment references and roots. Names,
               counts, offsets and hashes only.
  oot render PIECE ROOT OUT.png [--yaw D] [--pitch D] [--on LIMB --skel SKEL] [--pose wait|zero] [--env R,G,B]
               A piece drawn for the eye check, local only (never in CI): a skeleton root posed (Link's standing
               frame, or every rotation zero), a list root alone, or a skeleton with limb LIMB's list swapped for ROOT
               (a body's list map), textured and shaded, written to OUT.png outside the repo (refused inside it; never
               committed).
  sm64 geo [MODEL] [--lod high|medium|low] [--case FUNCTION[:PARAM]=N ...] [--wings] | dl ADDRESS... [--model N] |
       anims [N...] | sounds [BANK...] | render OUT.png [--anim ID|NAME --frame F[,F...]] [--yaw D] [--pitch D]
       [--case FUNCTION=N] [--swell PART=S] [--piece] [--lod high|medium] [--rom PATH]
               Super Mario 64, read from your own ROM (US: --rom, else MOD_SM64_ROM, else one in rom/) with the readers
               (tools/romio/sm64.py): geo, the level scripts walked from the entry and a model's load (MODEL_MARIO, 1,
               by default: its geo layout and the segments it's in, with their ROM ranges and sha1s), its geo layout's
               commands and functions, and its body at a level of detail (each switch's case, which --case changes):
               the animated parts with their parents, each one's lists and triangles, drawn in the game's order with
               one Fast3D state (lights, materials, triangles drawn lit before a light); dl, lists in the model's
               segments walked one after another; anims, Mario's animation table (each animation's place, size, frames,
               flags and moving channels); sounds, the sound banks and their sample files, and with BANK each
               instrument's sample and where its frames, book, loop and loop state are in the ROM; render, Mario
               drawn for the eye check, local only (never in CI): his bind pose or an animation's frames side by side,
               each part posed as the body's draw poses it, lit by his own lights, written to OUT.png outside the repo
               (refused inside it; never committed), with --piece from the filled pieces (sm64_mario's converted lists
               and joints, sm64_mario_anims' rows; with --lod medium his far body, sm64_mario_far's lists under the near head)
               and the count of pixels that differ from the reader's (0). Names,
               counts, offsets and hashes only.
  object OBJECT_X [NAME] [--anim A] [--scale S] [--scene SCENE_X]
               one of the game's objects, read from its asset XML (decomp/assets/xml/objects) and your own extracted
               ROM (tools/objkit.py): its size; each skeleton (Flex or Normal, its limbs against its LimbMax, its
               display lists, the segments its vanilla actor must set before drawing it, and its standing height in
               --anim's frame 0, or its bind pose, in model units and at --scale); each animation's frames; with a
               DList's NAME its bounds; the actors whose profile names it and how many rooms' object lists hold it;
               with --scene its size against that scene's object space. For a model's scale ("yours is N units tall,
               OBJECT_X's skeleton stands M") and a remake's or a character's assets. Numbers only, printed: never copied
               into the repo but as a line's fields.
  room --find ACTOR_X|OBJECT_X [...] | room SCENE_X --into
               --find: every placement of an actor over the game's scenes (scene, room, layer, place, rotation,
               params, half-days, whether its profile's object is in the room's list), a count per scene and its
               commonest params (working values to start from), or the rooms whose object lists hold an object.
               --into: for each of a scene's spawns, the scenes, layers and exits leading there (only the exits a
               floor or an actor names: an exit list has no length).
  list items|abilities|flags|text|owners|modules|traits|songs|music|places|solids|scenes|objects|skeletons|
       ocarina|quests|games|sfx|instruments|devtools|spots|blades|wears|game-texts|bodies|all
               what's in one of the mod's lists, read from the list itself: the pouch's items and the next id, the
               ability registry, the save-flag registry with its free bits, its place flags and modSave, the messages
               with their defines and the free ids, the input owners by priority, the dispatcher's modules and their
               points, the actor traits and who has each, the mod's songs with the free sequence slots, the music
               arbiter's owners by priority, the scene additions table's lines, the solid pieces with their
               shapes' polygons, the mod's own scenes, its ocarina songs with their notes, flags and what they do,
               the quest log's quests and the minigames with their slots in the save, its sound effects with each
               bank's room, its soundfont's instruments, and the developer kit's tools. (The free actor slots are
               `slots`.) `list objects`: the
               mod's own objects with their ids, and the imported models (tools/models/) with where each goes.
               `list skeletons`: the models with a skeleton, each built: its limbs, its head, its animations (frames,
               looping or once) and the C names an actor uses. `list spots`: the boss kit's arena spots
               (sArenaSpots) with their scene, room, place and radius. `list game-texts`: the game's own lines by
               name (src/mod_game_texts.def), their actors and ids. `list bodies`: the bodies drawn on Link
               (src/mod_bodies.def): each one's id, kind, piece, size, home, wear body and rules.
               docs/adding-things.md points here rather than copying any of them.
  trial [--summary FILE]
               (the trial build: the CI build's trial_scene, MOD_TRIAL=1 scripts/build.sh) writes a trial into THIS
               checkout with the commands above, as a user runs them: an event, an enemy (the template's), the
               template's scene, a dungeon of four rooms (tools/trial/mod_trial_dungeon.py: a hall, a door, a shutter,
               a puzzle with the event, a fight with the enemy, a
               pool), an outdoor field (tools/trial/mod_trial_field.py: the sky, a day's light, animated materials, a
               region, a minigame's runner with a quest), its imported models and its skeletons (a flower with an
               armature, an object of the mod's own, and a puppet built in Python, each animated by a prop:
               tools/trial/trial_skeletons.py), a person in the hall (new-actor --kind npc as it comes, placed by
               new-place), a shopkeeper with hours behind a counter of two stone blocks in the hall (new-actor --kind
               npc --schedule --shop, one of the mod's items added to its stock), a door into the dungeon in South Clock Town (its spot read from your extracted ROM; a
               stand-in without it), an ocarina song (new-song: a warp to South Clock Town, its teacher placed in the
               field), its sounds (a bell of the mod's own soundfont, the event's chime a voice on it, a sound in the
               enemy bank), and with --summary what it has and where its door is. Only for a checkout that's built
               and thrown
               away: scripts/check.sh runs it into a copy and checks what it wrote.
  templates DIR
               (for scripts/check.sh) writes every template filled in with a stand-in name and actor id into DIR, and
               a file using every general name of src/mod_event.h once (and one of src/mod_enemy.h's), and a scene
               from tools/templates/scene.py.in with the game's scene tables holding it (in DIR/scene_tables), and
               prints the C files, so check.sh compiles them with GCC and IDO and the templates and names can't rot.

Usage: tools/kit.py <command> [--decomp DIR] ...   (default: ./decomp)
"""

import argparse
import ast
import json
import os
import re
import subprocess
import struct
import sys
import tempfile
import textwrap
from pathlib import Path

MOD = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(MOD / "tools"))
import textkit  # noqa: E402  (the text box's measure: new-text's and new-quest's lines)

# The rest of kit.py is in kit_parts/, cut by feature: each part is this file's own code, moved there as it was and in
# its order, and run here, in this order, in this module's namespace, so its names are kit.py's globals as they were (a
# part is not a module of its own: it sees the names of the parts before it, and a function looks a name up as it runs).
_PARTS = ("common.py", "new_actor.py", "module_item.py", "text_quests.py", "sound.py", "places.py", "room.py",
          "solids_scenes.py", "lists.py", "blade.py", "devtools_survey.py", "models.py", "songs.py", "voices.py",
          "templates.py", "trial.py", "oot.py", "sm64.py", "fill.py", "body.py", "manual.py")
_doc = __doc__  # (A part's own docstring would be this module's: put back after)
for _part in _PARTS:
    _path = MOD / "tools/kit_parts" / _part
    exec(compile(_path.read_bytes(), str(_path), "exec"), globals())
__doc__ = _doc
del _doc, _part, _path


# ---------------------------------------------------------------------------------------------------------------------


def save_patch(args):
    print(write_patch(args.decomp))


# Options whose value is x,y,z (or a number) and so can start with a minus
COORD_OPTIONS = ("--pos", "--rot", "--new-pos", "--at", "--arrive", "--arrive-room", "--arrive-yaw")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--decomp", type=Path, default=MOD / "decomp")
    commands = parser.add_subparsers(dest="command", required=True)

    p = commands.add_parser("save-patch", parents=[common], help="save the decomp's vanilla edits into the patch")
    p.set_defaults(run=save_patch)

    p = commands.add_parser("slots", parents=[common], help="the actor table's free slots")
    p.set_defaults(run=slots)

    p = commands.add_parser("new-actor", parents=[common], help="a new actor, in the first free slot")
    p.add_argument("name", help="Prefix_Name, like the game's (En_Foo, Boss_Foo)")
    p.add_argument("--kind", required=True, choices=KINDS)
    p.add_argument("--traits", help="its actor traits, comma-separated (GATHER_IMMUNE, NO_LIFT...; none for 0)")
    p.add_argument("--slot", help="a free slot (0xNN) instead of the first")
    p.add_argument("--quest", help="a minigame: the quest it belongs to (NAME of MOD_QUEST_NAME, src/mod_quests.def)")
    p.add_argument("--about", help="what it is, in a few words")
    drawn = p.add_mutually_exclusive_group()
    drawn.add_argument("--model", help="it draws the imported model tools/models/<model>.py (tools/kit.py new-model)")
    drawn.add_argument("--object", help="it draws the object of the mod's own OBJECT_MOD_<OBJECT> (new-model --object)")
    drawn.add_argument("--skeleton", help="it animates the skeleton tools/models/<model>.py (an actor's own, or an "
                       "object of the mod's: new-model of a file with an armature, or --rig)")
    drawn.add_argument("--body", metavar="OBJECT_X:gXSkel:gXAnim[:gXAnim2]", help="it animates a skeleton of the "
                       "game's own, named by symbol (a self-contained Flex one: tools/kit.py object OBJECT_X shows "
                       "them), its object the profile's")
    drawn.add_argument("--plain", action="store_true", help="a character without a skeleton (a prop, item action, "
                       "person, enemy or boss starts on a rig of its own otherwise): the template's stand-in")
    drawn.add_argument("--foreign", metavar="PIECE", help="it draws a piece of another game's that's an object "
                       "(src/mod_foreign.def's PIECE, tools/kit.py new-foreign ... --kind object, its program written by "
                       "tools/foreign.py write): its profile names the piece's object, its Draw asks ModForeign_Has "
                       "first")
    p.add_argument("--stream", action="store_true", help="a prop or item action with --object, or --skeleton of an "
                   "object of the mod's: it stays GAMEPLAY_KEEP and streams its object into a buffer of its own while "
                   "it's drawn (the look kit's ModLook, src/mod_look.h) instead of naming it in its profile")
    p.add_argument("--root", help="--foreign: the display list of the piece it draws (a dl root of its header, "
                   "src/foreign/<piece>.h: FOREIGN_<PIECE>_<ROOT>); its first by default")
    p.add_argument("--scale", type=float, help="--body: its actor's scale (0.01 by default; tools/kit.py object "
                   "OBJECT_X gXSkel --anim gXAnim --scale S says how tall it stands; a --remake's is its vanilla "
                   "actor's)")
    p.add_argument("--remake", metavar="ACTOR_X", help="a person (--kind npc) remaking one of the game's: its body, "
                   "category, flags, cylinder, scale and traits read from the vanilla actor's file, put in its place "
                   "by a REPLACE line (new-place replace), where it stands in for it")
    # (The trial's own: a minigame's line in the slot kept for the trial build, tools/kit.py trial)
    p.add_argument("--trial-slot", action="store_true", help=argparse.SUPPRESS)
    p.add_argument("--solid", action="store_true", help="an event (--kind event) Link walks into: a seal with a shape "
                   "of its own in tools/gen_solid_pieces.py, its collision on while it stands, off when it gives way")
    p.add_argument("--keep", action="store_true", help="an event (--kind event) whose place flag is a keep row: what "
                   "it did outlives the Song of Time")
    p.add_argument("--schedule", action="store_true", help="a person (--kind npc) with hours: where it is through "
                   "the day, a table read from the clock (src/mod_schedule.h)")
    p.add_argument("--shop", action="store_true", help="a person (--kind npc) who keeps a shop: its stock sold across "
                   "its counter for rupees (src/mod_shop.h)")
    p.add_argument("--blade", metavar="LINE", help="a blade's effects' actor (--kind blade_fx): the line of src/mod_blades.def "
                   "it's the effects of (OWN, GREAT_FAIRY, or MOD_BLADE_<LINE>), its fx column written (fxFlat with "
                   "--flat)")
    p.add_argument("--flat", action="store_true", help="--blade: its effects while the line is flat (its fxFlat; "
                   "a line that FLATTENS)")
    p.set_defaults(run=new_actor)

    p = commands.add_parser("new-model", parents=[common], help="a model made in Blender, imported")
    p.add_argument("name", help="lower case: tools/models/<name>.py")
    p.add_argument("--from", dest="source", help="its file, in assets/models/<name>/ (.obj, .gltf, .glb); a glTF with an "
                   "armature its mesh is bound to is a skeleton and its animations")
    where = p.add_mutually_exclusive_group()
    where.add_argument("--object", action="store_true", help="an object of the mod's own (OBJECT_MOD_<NAME>, at "
                       "segment 6): a big model, or one several actors share")
    where.add_argument("--solid", action="store_true", help="a solid piece's shape (tools/gen_solid_pieces.py)")
    where.add_argument("--room", action="store_true", help="a room of a scene of the mod's own")
    p.add_argument("--rig", action="store_true", help="a skeleton built in Python (tools/templates/rig.py.in: a "
                   "stand-in puppet), no file: an actor's own (or --object)")
    p.add_argument("--modelkit", action="store_true", help="with --object: an object built in Python, its generator "
                   "tools/gen_<name>_model.py (tools/templates/object_model.py.in: a stand-in shape), no file")
    p.add_argument("--actor", help="an actor's own model (the default): the actor that draws it, if it exists already")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_model)

    p = commands.add_parser("new-foreign", parents=[common], help="a piece of another game, filled by the patcher "
                            "from the player's own ROM (src/mod_foreign.def)")
    p.add_argument("name", help="lower case, after its game: oot_<what>")
    p.add_argument("--from", dest="source", required=True, choices=("oot", "sm64"), help="its game")
    p.add_argument("--kind", required=True, choices=("object", "data", "scene", "voice"), help="its hole: an object "
                   "of the mod's own (OBJECT_MOD_<NAME>), a data file of its own, a scene of the mod's own (mod_<what>: "
                   "its scene file's piece and each room's, each hole last in its file), or a voice's samples (--from "
                   "sm64: each sample's frames and book, holes in the mod's sample bank and soundfont)")
    p.add_argument("--object", help="the other game's object it's made from (OBJECT_X: tools/kit.py oot object "
                   "OBJECT_X): an object's or a data piece's")
    p.add_argument("--scene", help="the other game's scene it's made from (SCENE_X: tools/kit.py oot scene SCENE_X): a "
                   "scene's")
    p.add_argument("--rooms", help="a scene's: the other game's rooms it keeps, in the mod's rooms' order (0,1)")
    p.add_argument("--title", help="a scene's: its title card's text (a new message, MOD_SCENE_TEXT_<NAME>_TITLE)")
    p.add_argument("--text-from", help="a scene's: its title's text id, the first free at or above it (new-text --from)")
    p.add_argument("--text-to", help="and at or below it (new-text --to)")
    p.add_argument("--reads", action="append", metavar="SEG=OBJECT_Y", help="another object its lists read through a "
                   "segment, packed in (4=OBJECT_GAMEPLAY_KEEP)")
    p.add_argument("--draw", help="the segments its drawing actor sets, comma-separated (8,9)")
    p.add_argument("--model", help="an object's: the modelkit generator of the mod's own data beside its hole "
                   "(tools/gen_<what>_model.py, started from tools/templates/foreign_model.py.in: an aura, a burst), "
                   "linked after the hole in its object")
    p.add_argument("--part-of", help="a data piece's or a voice's: the object piece it's part of (its target that "
                   "object's, so ModForeign_Usable of either asks of both: Mario's animations, his body's)")
    p.add_argument("--bank", type=int, help="a voice's: the sound bank its samples are in (Mario's voice: 8; tools/kit.py "
                   "sm64 sounds)")
    p.add_argument("--samples", help="a voice's: SHORT=SAMPLE,... each sample it keeps, by the bank's sample names "
                   "(hoo=jump_hoo,yah=yah; one of another bank SHORT=BANK:SAMPLE, waaa=10:waaaooow): a sample line "
                   "<name>_<short> and a book line <name>_<short>_book each")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_foreign)

    p = commands.add_parser("new-module", parents=[common], help="a new code-segment module")
    p.add_argument("name", help="lower case: src/code/z_mod_<name>.c")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_module)

    p = commands.add_parser("new-item", parents=[common], help="a new pouch item")
    p.add_argument("name", help="upper case: ITEM_MOD_<NAME>")
    p.add_argument("--fight", required=True, choices=("allowed", "limited", "refused"),
                   help="its fight rule: allowed, limited (a heal or refill, within the fight's budget) or refused")
    p.add_argument("--can", help="its ability flags, comma-separated (damage, summon, vehicle, holds_link...)")
    p.add_argument("--forms", default="all", help="all, or some of human,deku,goron,zora,fd")
    p.add_argument("--module", help="the module with its C button's handler (made if it's new; default: its name)")
    p.add_argument("--title", help="its pause menu name (texkit's capitals)")
    p.add_argument("--about", help="what it is, in a few words")
    p.add_argument("--text-from", dest="text_from", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="its \"got it\" box's text id: the first free at or above it (a part's band, as new-text --from)")
    p.add_argument("--text-to", dest="text_to", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="the band's last text id (as new-text --to)")
    p.add_argument("--pool-with", dest="pool_with", metavar="ITEM_MOD_X",
                   help="its tick box in the item pool is that item's (one thing to the player: what it becomes)")
    p.set_defaults(run=new_item)

    p = commands.add_parser("new-ability", parents=[common], help="a new line in the ability registry")
    p.add_argument("kind", choices=("power", "item", "mask"))
    p.add_argument("name", help="MOD_POWER_X, ITEM_X or PLAYER_MASK_X (the prefix optional)")
    p.add_argument("--fight", required=True, choices=("allowed", "limited", "refused"),
                   help="its fight rule: allowed, limited (a heal or refill, within the fight's budget) or refused")
    p.add_argument("--can", help="its ability flags, comma-separated")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_ability)

    p = commands.add_parser("new-text", parents=[common], help="a new message and its define")
    p.add_argument("define", help="MOD_<FEATURE>_TEXT_<NAME>")
    p.add_argument("boxes", nargs="+", help="its boxes; \\n starts a line")
    p.add_argument("--header", required=True, help="the header its define goes in (src/mod_<feature>.h)")
    p.add_argument("--tatl", action="store_true", help="Tatl's box")
    p.add_argument("--wrap", type=int, nargs="?", const=0,
                   help="break lines at the box's width (the font's own widths), or at this many px")
    ends = p.add_mutually_exclusive_group()
    ends.add_argument("--choices", nargs="+", metavar="CHOICE", help="a question: two or three choices, the last box's "
                      "last lines (TWO_CHOICE or THREE_CHOICE), answered with A (a conversation's ASK line)")
    ends.add_argument("--event", action="store_true", help="the box ends waiting for its actor (EVENT): the game doesn't "
                      "close it (a conversation's line before an EVENT line)")
    ends.add_argument("--tatl-hint", action="store_true", help="Tatl's C-up hint on an actor: the define is "
                      "MOD_<FEATURE>_HINT_<NAME>, the next hint id from 0x65, its message 0x1900 plus it")
    p.add_argument("--from", dest="text_from", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="the first free id at or above this one (a part's band, so parts written at once never take "
                   "the same id)")
    p.add_argument("--to", dest="text_to", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="the band's last id: refused when it's full")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_text)

    p = commands.add_parser("new-quest", parents=[common], help="a quest of the quest log, a line of "
                            "src/mod_quests.def")
    p.add_argument("name", help="upper case: MOD_QUEST_<NAME>")
    p.add_argument("--steps", nargs="+", required=True, help="each step's text, as the journal shows it (1 to 14)")
    p.add_argument("--step-names", metavar="A,B,...", help="each step's name, in order: MOD_QUEST_<NAME>_STEP_<A> 1, "
                   "_<B> 2... in src/mod_quest.h, what the code and the tables say instead of a step's number")
    p.add_argument("--from", dest="text_from", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="its texts' ids from the first run free at or above this one (a part's band)")
    p.add_argument("--to", dest="text_to", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="the band's last id: refused when it has no run left")
    p.add_argument("--title", help="its title, on the first line of each step's box")
    p.add_argument("--cycle", action="store_true", help="begun again each cycle (the Song of Time puts it back at 0); "
                   "kept by default")
    p.add_argument("--about", help="what it is, in a few words")
    # (The trial's own: its line in the slot kept for the trial build, tools/kit.py trial)
    p.add_argument("--trial-slot", action="store_true", help=argparse.SUPPRESS)
    p.set_defaults(run=new_quest)

    p = commands.add_parser("new-blade", parents=[common], help="a blade Link can swing on B, a line of "
                            "src/mod_blades.def")
    p.add_argument("name", help="upper case: MOD_BLADE_<NAME>")
    p.add_argument("--two-handed", action="store_true", help="B swings it with the Great Fairy's Sword's two-handed "
                   "moves (otherwise his own sword's one-handed)")
    p.add_argument("--src", default="MOD_SRC_SWORD", help="its hit source for the boss kit, a blade's "
                   "(MODBOSS_SRC_IS_BLADE; MOD_SRC_SWORD by default)")
    p.add_argument("--fight", default="allowed", choices=("allowed", "limited", "refused"),
                   help="its fight rule (its ability line's)")
    p.add_argument("--can", help="its ability flags, comma-separated (damage by default)")
    p.add_argument("--title", help="its name in the pause menu (at most 21 capitals, spaces, - : ')")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_blade)

    p = commands.add_parser("new-devtool", parents=[common], help="a tool of the developer kit, a line of "
                            "src/mod_dev.def")
    p.add_argument("name", help="upper case: MOD_DEV_<NAME>")
    p.add_argument("--title", help="its name on the title screen's Options page (at most 13 of the file select "
                   "font's letters, digits, space, - . :)")
    p.add_argument("--on", action="store_true", help="on in a flash that has never kept the tools")
    p.add_argument("--about", help="what it does, in a few words")
    p.add_argument("--from", dest="text_from", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="its two boxes' ids, the first free at or above this one (a part's band, as new-text's)")
    p.add_argument("--to", dest="text_to", type=lambda v: int(v, 0), metavar="0xNNNN",
                   help="the band's last id: refused when it's full")
    p.set_defaults(run=new_devtool)

    p = commands.add_parser("new-body", parents=[common], help="a body drawn on Link, a line of src/mod_bodies.def")
    p.add_argument("name", help="upper case: MODBODY_<NAME>")
    p.add_argument("--piece", required=True, help="its piece of another game (a src/mod_foreign.def line's name, an "
                   "object packed for segment 0x0E: out_seg=0x0E)")
    p.add_argument("--kind", default="limbs", choices=("limbs", "own"), help="limbs: a skeleton limb for limb like a "
                   "form's (21 limbs, flex 18), drawn by Player's own draw; own: its own draw (phase 8)")
    p.add_argument("--skeleton-form", default="fierce_deity", help="the form whose skeleton its own is limb for limb "
                   "(its legs and age row: fierce_deity, goron, zora, deku, human), or none for an own body")
    p.add_argument("--size", default="1/1", help="N/D: its age row's lengths, its skeleton form's times N/D")
    p.add_argument("--taller", type=int, default=0, help="how much taller than the human (44) he's seen (the camera)")
    p.add_argument("--tunic", default="30,105,27", help="R,G,B: its lists' environment colour (OoT's tunic)")
    p.add_argument("--home", default="anywhere", help="the only scene it's his in (SCENE_X), or anywhere")
    p.add_argument("--wear-body", required=True, help="the MODWEAR_BODY_* things are placed on while he's drawn as it "
                   "(one of mod_wear.h's past the forms', no other line's)")
    p.add_argument("--rules", default="none", help="its standing rules (a const ModBossBodyRules of "
                   "z_mod_boss_rules.c, gModBodyRules<Name>), or none")
    p.add_argument("--actor", default="none", help="an own body's drawing actor (ACTOR_X, tools/kit.py new-actor), "
                   "spawned by the kit's code while he's shown as it; none for a limbs body")
    p.add_argument("--voice", default="0", help="the first NA_SE_* of its 32-line voice block in the voice bank "
                   "(the age row's voiceSfxIdOffset), or 0 for the form's own voice")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_body)

    p = commands.add_parser("new-seq", parents=[common], help="a new song")
    p.add_argument("name", help="lower case: assets/audio/sequences/seq_<name>.seq, NA_BGM_<NAME>")
    restore = p.add_mutually_exclusive_group(required=True)
    restore.add_argument("--restore", dest="restore", action="store_true",
                         help="SEQ_FLAG_RESTORE: a boss theme that hands the music back (ModBoss_EndTheme)")
    restore.add_argument("--no-restore", dest="restore", action="store_false")
    p.add_argument("--title", help="what it is, in a few words")
    p.set_defaults(run=new_seq)

    add_sound_commands(commands, common)

    p = commands.add_parser("new-place", parents=[common], help="a line of the scene additions table")
    p.add_argument("kind", choices=PLACE_KINDS)
    p.add_argument("scene", help="SCENE_*")
    p.add_argument("--room", type=int, help="the room (-1: every room of the scene; a grotto's default)")
    p.add_argument("--actor", help="ACTOR_*: what's added, or the entry it matches (skip, replace, transition)")
    p.add_argument("--new-actor", help="replace: ACTOR_* put in instead")
    p.add_argument("--params", help="add, replace: its params; transition: the door's new low 10 bits")
    p.add_argument("--pos", help="x,y,z: where it goes, or the matched entry's place exactly (tools/kit.py room)")
    p.add_argument("--rot", help="x,y,z in degrees (a door: only y)")
    p.add_argument("--new-pos", help="replace: x,y,z where it goes instead (the matched place by default)")
    p.add_argument("--exit", help="exit: the scene's exit index (tools/kit.py room)")
    p.add_argument("--to", help="door, exit, grotto: where it leads, SCENE,spawn (an ENTR_SCENE_* name without the "
                   "prefix; a scene of the mod's spawn by its name, MOD_CAVERNS,CENTRE). grotto: the room's grotto holes "
                   "(every Door_Ana into the game's grottos) lead there instead, into a scene of the mod's that has the "
                   "way back, and Link comes back out of the hole he fell through")
    p.add_argument("--way-back", action="store_true", help="door: MODPLACE_WAY_BACK, the scene it leads into takes "
                   "Link back out through it (exit 0xFFFF; on by itself into a scene of the mod's that has one); exit "
                   "--new: back to --pos, beside the threshold")
    p.add_argument("--new", action="store_true", help="exit: a new exit, 0x12, the one a threshold's floor names "
                   "(MODPLACE_NEW_EXIT; an ADD of MOD_SOLID_THRESHOLD beside it, under the same condition)")
    p.add_argument("--arrive", help="exit: x,y,z where Link lands in the scene it leads into (MODPLACE_ARRIVE: the "
                   "game's respawn data, no spawn of the scene's; checked against your ROM: flat, dry floor, no wall "
                   "within 30)")
    p.add_argument("--arrive-room", type=int, default=0, help="exit, with --arrive: the room he lands in (0)")
    p.add_argument("--arrive-yaw", type=int, default=0, help="exit, with --arrive: which way he faces, degrees (0)")
    p.add_argument("--any-layer", action="store_true", help="its condition holds on every layer of the scene (its "
                   "cutscene and day layers too), not only the first: MODCOND_ANY_LAYER")
    p.add_argument("--variants", action="store_true", help="its condition holds in the scene's variants too (the "
                   "purified swamp, spring Snowhead's...): MODCOND_VARIANTS")
    p.add_argument("--off-ground", action="store_true", help="add, replace: it doesn't stand on the scene's floor (a "
                   "view, a flyer, something on a platform): MODPLACE_OFF_GROUND, so the ROM check doesn't ask")
    p.add_argument("--entry", help="skip, replace: ROOM:INDEX[@LAYER], the entry of the room's list (tools/kit.py "
                   "room): its actor, place and room read from your ROM")
    p.add_argument("--door", help="transition: INDEX[@LAYER], the door between rooms of the scene's list, read from "
                   "your ROM")
    p.add_argument("--on-floor", action="store_true", help="add, door: --pos x,?,z put on the floor there (a y: which "
                   "floor), read from your ROM; refuses water, an exit, a void or no floor")
    p.add_argument("--near-spawn", type=int, help="door: its place and facing on open, flat ground a few steps in "
                   "front of this spawn, read from your ROM (as the trial's door is found)")
    p.add_argument("--near", help="door: x,z, the same near a point, facing the scene's middle")
    p.add_argument("--object", help="add, replace: OBJECT_* for an actor whose profile names GAMEPLAY_KEEP but that "
                   "picks its object by its params (its source's Object_GetSlot)")
    p.add_argument("--flags", help="NOT_ENEMY (add: an enemy moved to ACTORCAT_MISC, out of the room's clear), "
                   "ALL_ROOMS (add: kept through the scene's rooms), LEAVE_OUT (transition: the door not spawned), "
                   "comma-separated")
    p.add_argument("--half-days", help="the half-days its condition holds: day, night, or HALFDAYBIT_* bits (an ADD's "
                   "are its actor's own: the dusk or dawn that ends them takes it away)")
    p.add_argument("--item", help="drop: ITEM_MOD_* lying where the enemy fell (the pickup's row: until Link has it)")
    p.add_argument("--text", help="drop: the item's \"got it\" box (new-item's MOD_<NAME>_TEXT_GOT)")
    p.add_argument("--quest", help="drop: NAME:step, the quest its taking moves on to that step")
    p.add_argument("--need-quest", help="drop: NAME:step, the quest's step from which the enemy drops it")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_place)

    p = commands.add_parser("new-solid", parents=[common], help="a solid piece, a line of src/mod_solids.def")
    p.add_argument("name", help="upper case: MOD_SOLID_<NAME>")
    p.add_argument("--does", required=True, choices=list(SOLID_DOES), help="what it does (mod_solid.h)")
    p.add_argument("--shape", help="its shape in tools/gen_solid_pieces.py (PascalCase; a stand-in if it's new; "
                   "default: its name)")
    p.add_argument("--speed", type=float, help="world units (degrees, turn) a frame")
    p.add_argument("--travel", help="x,y,z world units in its own frame: a move's far end, a rise's height, a fall's "
                   "drop, a switch's depth")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_solid)

    p = commands.add_parser("new-scene", parents=[common], help="a scene of the mod's own, a line of src/mod_scenes.def")
    p.add_argument("name", help="lower case: mod_<name> (its files, segments and SCENE_MOD_<NAME>)")
    p.add_argument("--title", help="its title card's text (a new message, MOD_SCENE_TEXT_<NAME>_TITLE)")
    p.add_argument("--rooms", type=int, default=1, help="how many rooms its description starts with, in a row (1)")
    p.add_argument("--dungeon", action="store_true", help="a dungeon's rooms (ROOM_TYPE_DUNGEON, the sub-keep "
                   "GAMEPLAY_DANGEON_KEEP, shutters between them)")
    p.add_argument("--outdoor", action="store_true", help="under the game's sky, its light the game's through the "
                   "day (no ceilings; the sub-keep GAMEPLAY_FIELD_KEEP)")
    p.add_argument("--region", help="the world map's region Link's face is shown in while he's inside (CLOCK_TOWN, "
                   "GREAT_BAY...: scenekit.REGIONS)")
    p.add_argument("--text-from", help="its title's text id: the first free at or above it (a part's band, as "
                   "new-text --from)")
    p.add_argument("--text-to", help="and at or below it (new-text --to)")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_scene)

    p = commands.add_parser("scene-files", parents=[common], help="a scene's files written again from its description")
    p.add_argument("name", help="mod_<name>")
    p.set_defaults(run=scene_files_command)

    p = commands.add_parser("new-song", parents=[common], help="an ocarina song of the mod's own, a line of "
                            "src/mod_songs.def")
    p.add_argument("name", help="upper case: MOD_SONG_<NAME>")
    p.add_argument("--notes", required=True, help="its buttons, 5 to 8: A v > < ^ (A, C-Down, C-Right, C-Left, C-Up), "
                   "or their names comma-separated (A,C-Up,C-Left)")
    p.add_argument("--does", required=True, choices=list(SONG_DOES), help="what playing it does, besides handing it "
                   "to whoever listens: nothing more (note), the game's warp fade to --to (warp), or its module's "
                   "onSong (module)")
    p.add_argument("--to", help="warp: where it leads, SCENE,spawn (an ENTR_SCENE_* name without the prefix)")
    p.add_argument("--module", help="module: the module with its onSong (made if it's new; default: its name)")
    p.add_argument("--fight", required=True, choices=("allowed", "limited", "refused"),
                   help="its fight rule (songs work in boss fights, the user's decision: allowed, unless it would "
                   "break one)")
    p.add_argument("--can", help="its ability flags, comma-separated (a warp is travel by itself)")
    p.add_argument("--known", action="store_true", help="Link knows it from the start (no learned flag)")
    p.add_argument("--untaught", action="store_true", help="Link knows it from his own story: no teaching text, "
                   "learned with ModSong_Recall from the actor whose story gives it, its notes never told "
                   "(tools/check_songs.py)")
    p.add_argument("--title", help="what it's called (its teaching text says it)")
    p.add_argument("--teacher", help="Prefix_Name: a person who teaches it, an actor from "
                   "tools/templates/song_teacher.c.in")
    p.add_argument("--about", help="what it is, in a few words")
    p.add_argument("--instrument", help="what it's played on: ocarina (Link's own, the default), or one of the game's "
                   "instruments (deku_trumpet: an OCARINA_INSTRUMENT_*), heard only in that instrument's free play "
                   "(ModSong_OpenFreePlay, from the actor that plays it)")
    p.set_defaults(run=new_song)

    p = commands.add_parser("new-game-song", parents=[common], help="a song of the game's taken in one place, a line "
                            "of src/mod_game_songs.def")
    p.add_argument("name", help="upper case: MOD_GAME_SONG_<NAME>")
    p.add_argument("--song", required=True, help="the game's song Link plays in free play (time, soaring, ...: an "
                   "OCARINA_SONG_* with or without the prefix)")
    p.add_argument("--scene", required=True, help="where: a SCENE_* (one of the mod's own's SCENE_MOD_*), or any")
    p.add_argument("--does", required=True, choices=list(GAME_SONG_DOES), help="what it does there instead of the "
                   "game's: handed to whoever listens (note), the game's warp fade to --to (warp), its module's "
                   "onSong (module), or the game's restricted-song box (refuse, --say's text in it)")
    p.add_argument("--when", help="a query of a module's that must hold too, s32 Fn(struct PlayState* play) (its "
                   "header included by z_mod_song.c)")
    p.add_argument("--to", help="warp: where it leads, SCENE,spawn (an ENTR_SCENE_* name without the prefix)")
    p.add_argument("--module", help="module: the module with its onSong (made if it's new; default: its name)")
    p.add_argument("--say", nargs="+", help="refuse: its box's text (a text of the mod's, wrapped to the box: "
                   "MOD_GAME_SONG_TEXT_<NAME>); none: the game's own")
    p.add_argument("--tatl", action="store_true", help="--say's box is Tatl's (her box type, wrapped to its width)")
    p.add_argument("--text-from", help="--say's text id: the first free at or above it (a part's band, as new-text "
                   "--from; --to is a warp's here)")
    p.add_argument("--text-to", help="and at or below it (new-text --to)")
    p.add_argument("--fight", required=True, choices=("allowed", "limited", "refused"),
                   help="its fight rule (songs work in boss fights, the user's decision: allowed, unless it would "
                   "break one)")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_game_song)

    p = commands.add_parser("new-voice", parents=[common], help="a game person's whole talk of the mod's said instead "
                            "of theirs, a line of src/mod_voices.def and its table")
    p.add_argument("name", help="upper case: MODVOICE_<NAME>")
    p.add_argument("--for", dest="person", required=True, help="the game's person (ACTOR_*: never one of the mod's own)")
    p.add_argument("--when", help="a query of a module's that must hold too, s32 Fn(struct PlayState* play)")
    p.add_argument("--then-theirs", action="store_true", help="after it, his own talk (Link handed back to him)")
    p.add_argument("--say", nargs="+", help="its first box's text (wrapped to the box; a stand-in without it)")
    p.add_argument("--about", help="what it is, in a few words")
    p.set_defaults(run=new_voice)

    p = commands.add_parser("game-text", parents=[common],
                            help="a message of the game's: its boxes, lines and codes, from your ROM (numbers only)")
    p.add_argument("text", help="its text id (0x5B) or a get-item name (GI_POTION_RED: the text Link holds it up with)")
    p.set_defaults(run=game_text)

    p = commands.add_parser("new-game-text", parents=[common], help="a game person's own lines by name, a line of "
                            "src/mod_game_texts.def")
    p.add_argument("name", help="upper case: MOD_GAME_TEXT_<NAME>")
    p.add_argument("--actor", required=True, help="whose lines (ACTOR_*, one of the game's)")
    p.add_argument("--id", required=True, help="the first message's id (0x2710), as the actor's source names it")
    p.add_argument("--count", type=int, default=1, help="how many messages from it, one after another (1)")
    p.add_argument("--about", help="what they are and what picks one, in a few words (never what they say)")
    p.set_defaults(run=new_game_text)

    p = commands.add_parser("font", parents=[common], help="the game's soundfonts, from your ROM (numbers and names)")
    p.add_argument("index", nargs="?", type=int, help="one font: its instruments, drums and effects")
    p.set_defaults(run=font)

    p = commands.add_parser("room", parents=[common], help="what a scene's rooms have, from your ROM (numbers only)")
    p.add_argument("scene", nargs="?", help="SCENE_*")
    p.add_argument("room", nargs="?", type=int, help="only this room")
    p.add_argument("--all", action="store_true", help="every scene: does any actor name an exit from 0x40?")
    p.add_argument("--find", nargs="+", metavar="NAME", help="ACTOR_* or OBJECT_*: every placement of the actor in "
                   "the game's scenes (or the rooms holding the object), with the commonest params")
    p.add_argument("--into", action="store_true", help="with a scene: the exits of every scene leading into it, by "
                   "its spawns")
    p.add_argument("--at", help="x,z or x,y,z: the ground there (each floor, its kind, water, ceiling and walls)")
    p.add_argument("--radius", type=float, default=100.0, help="--at: how far round it walls are listed (100)")
    p.add_argument("--header", "--settings", action="store_true", help="the scene's and its rooms' settings: sub-keep, "
                   "sky, lights, music, cutscenes, cameras; each room's type, time, echo, wind")
    p.add_argument("--boss-room", action="store_true", help="with a room: can a boss's fight be sealed in it "
                   "(ModRoom): its ways out by the kit's kinds, the count, the room's type, the exits")
    p.add_argument("--flags", action="store_true", help="only the switch, chest and collectible flags its actors name, "
                   "used and free (by the decomp's own macros)")
    p.add_argument("--surfaces", action="store_true", help="the scene's surfaces: each kind with its polygons and the "
                   "surface preset that matches it")
    p.set_defaults(run=room)

    p = commands.add_parser("oot", parents=[common], help="Ocarina of Time, read from your own ROM (names, counts, "
                            "offsets and hashes only)")
    p.add_argument("what", choices=OOT_WHAT)
    p.add_argument("args", nargs="*", help="scene SCENE_X | room SCENE_X N | object OBJECT_X | collision SCENE_X | "
                   "collision OBJECT_X OFF | skel OBJECT_X OFF | dl FILE OFF... | piece NAME")
    p.add_argument("--rom", help="your Ocarina of Time (US 1.0) ROM (else MOD_OOT_ROM, else one in rom/)")
    p.add_argument("--draw", help="the segments set at draw time, 8,9,0xC (a room's: 8 to 0xD; a skeleton's: 8, 9, "
                   "0xC, 0xD)")
    p.add_argument("--reads", action="append", help="SEG=OBJECT_X: another object the lists read through SEG "
                   "(4=OBJECT_GAMEPLAY_KEEP)")
    p.add_argument("--limb", choices=("lod", "standard"), help="skel: the limbs' type (else told by their spacing)")
    p.add_argument("--pack", action="store_true", help="dl: pack the lists into one piece and walk it again")
    p.add_argument("--check", metavar="DESCRIPTION", help="scene: check a scene of its pieces' description "
                   "(tools/scenes/mod_<x>.py) against its collision: spawns, landmarks, exit floors, ways and paths")
    p.add_argument("--yaw", type=float, help="render: the view's turn in degrees (0: the front, 90: his left side)")
    p.add_argument("--pitch", type=float, help="render: the view's tilt in degrees (10)")
    p.add_argument("--on", help="render: the limb whose list ROOT replaces (LEFT_HAND or a limb number), with --skel")
    p.add_argument("--skel", help="render: the skeleton root ROOT is drawn on (--on)")
    p.add_argument("--pose", choices=("wait", "zero"), default="wait", help="render: Link's standing frame (MM's own "
                   "animation, from the decomp's extracted assets) or every rotation zero")
    p.add_argument("--env", help="render: R,G,B the environment colour grey textures are tinted with (a tunic; "
                   "adult Link's default: the Kokiri tunic's green)")
    p.add_argument("--size", type=int, help="render: the picture's width and height (512)")
    p.set_defaults(run=oot_command)

    p = commands.add_parser("sm64", parents=[common], help="Super Mario 64, read from your own ROM (names, counts, "
                            "offsets and hashes only)")
    p.add_argument("what", choices=SM64_WHAT)
    p.add_argument("args", nargs="*", help="geo [MODEL] | dl ADDRESS... | anims [N...] | sounds [BANK...] | "
                   "render OUT.png")
    p.add_argument("--rom", help="your Super Mario 64 (US) ROM (else MOD_SM64_ROM, else one in rom/)")
    p.add_argument("--lod", choices=("high", "medium", "low"), default="high", help="geo and render: the body's level of detail "
                   "(render --piece --lod medium: the far piece's body, its head the near one's)")
    p.add_argument("--case", action="append", help="geo: FUNCTION=N or FUNCTION:PARAM=N, a switch's case "
                   "(geo_switch_mario_hand=1: open hands)")
    p.add_argument("--wings", action="store_true", help="geo: draw the wing cap's wings (the cap switch hides them)")
    p.add_argument("--model", help="dl: the model whose segments the lists are in (MODEL_MARIO, 1, by default)")
    p.add_argument("--anim", help="render: an animation (its SM64 id, or a line of src/mod_mario_anims.def by name; "
                   "else his bind pose)")
    p.add_argument("--frame", help="render: the animation's frame, or frames side by side (0,3,11: a move's sheet)")
    p.add_argument("--yaw", type=float, help="render: the view's turn in degrees (0: the front, 90: his left side)")
    p.add_argument("--pitch", type=float, help="render: the view's tilt in degrees (10)")
    p.add_argument("--swell", action="append", help="render: PART=SCALE, a part's list scaled (11=1.8: the first "
                   "punch's fist)")
    p.add_argument("--piece", action="store_true", help="render: from the filled pieces (the programs run on your "
                   "ROM), and the count of pixels that differ from the reader's")
    p.add_argument("--size", type=int, help="render: each frame's width and height (384)")
    p.set_defaults(run=sm64_command)

    p = commands.add_parser("object", parents=[common], help="what one of the game's objects has, from its asset XML "
                            "and your ROM (numbers only)")
    p.add_argument("object", help="OBJECT_* (or GAMEPLAY_*)")
    p.add_argument("name", nargs="?", help="only this skeleton, animation or display list (a DList's bounds)")
    p.add_argument("--anim", help="the skeletons' standing heights in this animation's frame 0 (else the bind pose)")
    p.add_argument("--scale", type=float, default=0.01, help="the actor's scale the heights are given at (0.01)")
    p.add_argument("--scene", help="SCENE_*: the object's size against that scene's object space")
    p.set_defaults(run=game_object)

    p = commands.add_parser("survey", parents=[common], help="where a boss arena fits in a scene, from your ROM "
                            "(numbers only)")
    p.add_argument("scene", help="SCENE_*")
    p.add_argument("--radius", type=int, nargs="+", help="the arena's radii (420 620 800)")
    p.add_argument("--least", type=float, default=0.0, help="the least clear radius a roomiest point is listed with "
                   "(0: the top ones)")
    p.add_argument("--near-spawn", type=float, help="only centres within this of one of Link's spawns")
    p.add_argument("--room", type=int, help="only this room's actors counted inside, and the row's room")
    p.add_argument("--top", type=int, default=6, help="how many centres and points each (6)")
    p.add_argument("--map", action="store_true", help="a coarse top-down map into out/ (git-ignored)")
    p.set_defaults(run=survey)

    p = commands.add_parser("list", parents=[common], help="what's in one of the mod's lists, read from it")
    p.add_argument("what", choices=list(LISTS) + ["all"])
    p.set_defaults(run=list_things)

    p = commands.add_parser("trial", parents=[common], help="(the trial build) a trial scene and its door, written "
                            "into a checkout that's built and thrown away")
    p.add_argument("--summary", type=Path, help="where to write what the trial has and where its door is (Markdown)")
    p.add_argument("--scratch", action="store_true", help="this checkout is a copy (check.sh's): no note")
    p.add_argument("--rom-from", type=Path, help="a decomp with the user's ROM extracted, to read the door's and the "
                   "arrival's spots from (check.sh's: its trial copy's decomp, a clone, has none)")
    p.set_defaults(run=trial)

    p = commands.add_parser("templates", parents=[common], help="(check.sh) the templates, filled in, into DIR")
    p.add_argument("dir", type=Path)
    p.set_defaults(run=templates)

    p = commands.add_parser("manual", parents=[common], help="the player's manual (docs/guide/): its outline, "
                            "--stamp, --add")
    p.add_argument("--stamp", action="store_true", help="sum README.md's sections into the manual's readme markers, "
                   "once the entries that follow them say what they say")
    p.add_argument("--add", nargs=2, metavar=("KIND", "KEY"), help="an entry for something made without a command "
                   "of the kit's (a feature: --add feature \"the moon's mouth\"), filed by the flags below")
    p.set_defaults(run=manual)

    # The player's manual's flag, on every command that makes something the player meets (kit_parts/manual.py)
    add_manual_arguments(commands)

    # A place's x,y,z can start with a minus (--pos -398,0,-521), which argparse takes for an option of its own and
    # refuses: the value is joined to its option (--pos=-398,0,-521) before parsing
    argv = sys.argv[1:]
    for i in range(len(argv) - 1):
        if argv[i] in COORD_OPTIONS and argv[i + 1].startswith("-"):
            argv[i] = f"{argv[i]}={argv[i + 1]}"
            argv[i + 1] = None
    args = parser.parse_args([a for a in argv if a is not None])
    args.decomp = args.decomp.resolve()
    # --about lands as it is in C comments and strings and in Python strings and f-strings (a generator's text, a row
    # of mod_flags.py), which run only after the rest is written: what would break one is refused before anything is
    if getattr(args, "about", None) and re.search(r'["{}\\\n\r]|\*/', args.about):
        die(f"--about {args.about!r}: a few plain words (no quotes, braces, backslashes, */ or line breaks)")
    # Its entry in the player's manual is planned before anything is written (a flag it can't follow refuses the
    # command), and written once the thing is
    plan = manual_plan(args)
    args.run(args)
    manual_write(plan)


if __name__ == "__main__":
    main()
