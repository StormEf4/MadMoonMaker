"""
The game's own fights (maker/README.md, "The boss"): a boss of Majora's Mask fought as the game has it, by its own
actor, with its own logic, cutscenes, title and music, in a room of a project ({"kind": "boss", "fight": "odolwa"}).
Data alone: parts/boss.py writes a fight's record from it, which the runtime's keeper of these fights (Boss_Maker_Game,
maker/runtime/parts/fights.py) reads, moved.py asks where a fight of a set place must be, and rooms.py what it builds
round one.

  "goht": {"name": what the editor calls it, "about": what it's like and what beats it, in a line,
           "group": "boss" (a big one, with a room of its own in the game: temple.py's own_room brings that in) or
           "small" (a small boss),
           "look": the body of fighters.py's it's drawn as in the editor, "size" how big: its actor's own scale over
           that model's in the list (1 unsaid),
           "actor": its actor, or "ocarina": Ocarina of Time's (oot_actors.py), by its own code from the maker's ROM of
           it, "params": that actor's own (`params`), "objects": what its room loads for it, the first its own,
           "cs": its cutscene entry's differences from scenekit.Cutscene's, or a chain of them,
           "scene": the game's scene it's fought in, whose rules and lights are its room's while it lasts (Ocarina's:
           ootroom.py's name of it),
           "seen": the game's flags for its cutscenes seen (a rematch goes straight to the fight),
           "end": how its fight ends (ENDS), "there": whether it's there as Link comes to the door,
           "giant": whether Link may be a giant at its end,
           "helpers": what it's fought with: (actor, params, place, turn, object); Ocarina's own by its name there,
           with its object unsaid; "after": the same, what's in its room once it's beaten and Link comes back to it,
           "songs": what of Ocarina's music its code plays (oot_songs.py),
           "own_lights": which of its scene's lights are its room's own instead (a dungeon's: a small boss's room had
           only its dungeon's),
           "sky": whether its fight has the sky and the storm of its scene, which a project's scene must have for them,
           "open": whether its room has no ceiling, in a dark of its own,
           "variants": its kinds, where the game has more than one: {its name: (what the editor calls it, the "params"
           or the turn about z, "turn", the game tells it by)}, the first the one it is unasked,
           "loses": whether it sends Link away when it beats him (to an exit of its scene), instead of a game over,
           "reach": how far round it its fight goes at least, "tall": how high its room is at least,
           "at": (x, y, z, the floor there, the way it faces): the one place its fight works at (its cameras, its
           attacks and what it calls are at places of its own room's: `Fixed fights` below), none: anywhere,
           "middle": (x, z): what its "reach" is round, when that isn't where it stands,
           "heart", "warp": where its heart container and its blue warp are at that place,
           "shape": what its room must be there ([(x, z, its floor from, to, or "water")], and what to say),
           "walls": walls its room gets there, from its floor to its top ((x0, z0), (x1, z1), the way it faces: Goht
           finds his way round by the walls either side of him, which must turn a corner as his own ring's do),
           "desert": its room's floor is dunes, too wide for a room of the maker's: (the steps its heights are to, how
           high it goes before the room ends, how high what stands in the middle is), and "ground": what draws it, the
           room of the game's having none of its own: (its object, its display lists),
           "climbs": (x, z, how far round it): what stands there has sides Link climbs, as in the game: back up from
           under a floor that falls, out of lava, out of a pool,
           "below": how high its room's floors go (a gallery of the game's over its pit isn't in it), "hot": its floors as
           low as this are lava,
           "hole": (how far round it, how high): the ground where its room has none, under a floor it brings in itself,
           "pool": (x0, z0, x1, z1): where its pool's water is, which its boss draws, moves and drains (its scene's
           first water, and none once it's beaten),
           "steps": floors it hasn't in the game, (x, how high, z) each: Link gets out of Morpha's pool by them, whose rim
           only a grown-up reaches,
           "mini": (scale, y): its room is there again, that much smaller and that far up, where the game fights a part
           of it (Link a giant in Twinmold's desert is Link his own size in a desert a tenth as wide),
           "needs": what Link can't beat it without: each a list of what would do (parts/link.py's names,
           "mirror_shield", or an element of an item of the project's own: "fire", "ice", "light"),
           "helps": what the game means him to have (parts/link.py's names)}

Fixed fights: most of the big bosses' own code has places of their room in it (Odolwa falls from over the middle of his,
Goht runs a ring round (0, 0), Gyorg's platform stands at it). A project's scene with one of these is written moved
over, the whole of it, so that the boss stands where the game has it (moved.py): one of them to a scene, and nobody who
makes a dungeon has to know.
"""

# How a fight ends (z_boss_maker_game.h): it puts out a heart container and a blue warp of the game's, whose places the
# project's take; it's gone from its room; it sends Link to another scene, and he stays instead
ENDS = {"warp": "BOSS_MAKER_GAME_END_WARP", "gone": "BOSS_MAKER_GAME_END_GONE", "leave": "BOSS_MAKER_GAME_END_LEAVE"}
GROUPS = ("boss", "small")


def _corners(line, out):
    """A line of points round a corner of a ring, at its four corners: walls ((x0, z0), (x1, z1), the way they face)
    between each two, facing away from the ring's middle (`out`: its inner walls) or toward it"""
    walls = []
    for sx, sz in ((1, 1), (-1, 1), (-1, -1), (1, -1)):
        for (x0, z0), (x1, z1) in zip(line, line[1:]):
            a, b = (sx * x0, sz * z0), (sx * x1, sz * z1)
            nx, nz = b[1] - a[1], a[0] - b[0]
            away = nx * (a[0] + b[0]) + nz * (a[1] + b[1]) > 0
            size = (nx * nx + nz * nz) ** 0.5 * (1 if away == out else -1)
            walls.append((a, b, (nx / size, nz / size)))
    return walls


# The tiles of Ganondorf's floor, as his room has them round its pillar (they fall as he strikes it), and what draws them
TILES = [("Bg_Ganon_Otyuka", 0x23, (0, -1000, 0), (0, 0, 0))]
TILES += [("Bg_Ganon_Otyuka", 0, (x, 0, z), (0, 0, 0)) for x in range(-420, 421, 120) for z in range(-420, 421, 120)
          if 60 < max(abs(x), abs(z)) and min(abs(x), abs(z)) < 300]

FIGHTS = {
    "odolwa": {
        "name": "Odolwa", "group": "boss", "look": "odolwa", "size": 0.75,
        "about": "The masked jungle warrior of Woodfall Temple: he dances, slashes, kicks, and calls moths, beetles "
                 "and a ring of fire. Arrows and bombs stun him; the sword does the rest.",
        "actor": "ACTOR_BOSS_01", "objects": ["OBJECT_BOSS01"], "scene": "SCENE_MITURIN_BS",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_ODOLWA"], "end": "warp",
        "reach": 700, "tall": 800, "at": (0, 0, 0, 0, 0), "heart": (0, 0, 250), "warp": (0, 0, 0),
        "helps": ["bow"]},
    "goht": {
        "name": "Goht", "group": "boss", "look": "goht",
        "about": "The masked mechanical beast of Snowhead Temple: frozen until a fire arrow melts him, then he runs "
                 "round and round a ring. Roll after him as a Goron.",
        "actor": "ACTOR_BOSS_HAKUGIN", "objects": ["OBJECT_BOSS_HAKUGIN"],
        "cs": {"priority": 300, "end_cam": 0}, "scene": "SCENE_HAKUGIN_BS",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_GOHT", "EVENTINF_ENTR_CS_WATCHED_GOHT"], "end": "warp", "there": True,
        "reach": 200, "tall": 700, "at": (750, 0, -1600, 0, 270), "heart": (0, 0, -1500), "warp": (0, 0, -1300),
        "shape": ([(x, z, -340, 20) for x, z in ((0, -1600), (1600, 0), (0, 1600), (-1600, 0), (1400, -1400),
                                                 (1400, 1400), (-1400, 1400), (-1400, -1400))],
                  "a square ring to run round, 1200 to 2000 out from its middle"),
        "walls": _corners([(2000, 800), (1853, 1400), (1400, 1853), (800, 2000)], False)
        + _corners([(1200, 800), (1160, 1000), (1000, 1160), (800, 1200)], True),
        "needs": [["bow", "fire"], ["fire_arrow", "fire"]], "helps": ["goron_mask"]},
    "gyorg": {
        "name": "Gyorg", "group": "boss", "look": "gyorg",
        "about": "The gargantuan masked fish of Great Bay Temple: he rams the platform in the middle of his pool. "
                 "Stun him from it, then swim at him as a Zora.",
        "actor": "ACTOR_BOSS_03", "objects": ["OBJECT_BOSS03"], "scene": "SCENE_SEA_BS",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_GYORG"], "end": "warp",
        "reach": 200, "tall": 1200, "at": (-11, 0, -119, 440, 0), "heart": (0, 440, 0), "warp": (0, 440, 200),
        "shape": ([(0, 0, 430, 450), (200, 0, 430, 450), (-200, 0, 430, 450), (0, 200, 430, 450), (0, -200, 430, 450),
                   (900, 0, "water"), (-900, 0, "water"), (0, 900, "water"), (0, -900, "water")],
                  "a platform 440 over a round pool's bed, and water 430 deep all round it"),
        "helps": ["zora_mask", "bow"]},
    "twinmold": {
        "name": "Twinmold", "group": "boss", "look": "twinmold", "size": 2,
        "about": "The two giant masked insects of Stone Tower Temple, over a desert as wide as they are long. Shoot "
                 "the red one's tail and the blue one's head, or wear the Giant's Mask.",
        "actor": "ACTOR_BOSS_02", "objects": ["OBJECT_BOSS02"], "scene": "SCENE_INISIE_BS",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_TWINMOLD"], "end": "warp", "giant": True, "sky": True, "mini": (0.1, 3150),
        "desert": (150, 300, 20), "ground": ("OBJECT_INIBS_OBJECT", [0x060062D8, 0x06006140]),
        "reach": 4000, "tall": 1500, "at": (-36, 47, -1074, 0, 0), "heart": (0, 30, -150), "warp": (0, 60, 0),
        "shape": ([(x, z, -100, 1300) for x, z in ((0, 0), (4000, 0), (-4000, 0), (0, 4000), (0, -4000))],
                  "open ground 4000 out from its middle every way"),
        "helps": ["giants_mask", "bow"]},
    "majora": {
        "name": "Majora", "group": "boss", "look": "majoras_mask", "size": 10,
        "about": "Majora's Mask, Majora's Incarnation and Majora's Wrath, one after the other, in the room inside "
                 "the Moon.",
        "actor": "ACTOR_BOSS_07", "objects": ["OBJECT_BOSS07"], "scene": "SCENE_LAST_BS",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_MAJORA"], "end": "leave",
        "reach": 850, "tall": 700, "at": (0, 0, 0, 0, 0), "heart": (0, 0, 200), "warp": (0, 0, 0),
        "helps": ["fierce_deity_mask", "bow"]},
    "igos": {
        "name": "Igos du Ikana", "group": "boss", "look": "igos", "size": 0.94,
        "about": "The King of Ikana and his two knights in their throne room: burn the curtains with fire arrows, "
                 "and turn the light on them with the Mirror Shield.",
        "actor": "ACTOR_EN_KNIGHT", "objects": ["OBJECT_KNIGHT", "OBJECT_MIR_RAY"],
        "cs": {"priority": 150, "length": 45},
        "scene": "SCENE_IKNINSIDE", "seen": ["EVENTINF_INTRO_CS_WATCHED_IGOS_DU_IKANA"], "end": "gone", "there": True,
        "helpers": [("ACTOR_MIR_RAY3", 0xFE01, (931, 0, 2851), (0, 0, 0), "OBJECT_MIR_RAY")],
        "reach": 300, "tall": 350, "at": (935, 0, 2834, 0, 270), "heart": (1000, 0, 2865), "warp": (800, 0, 2865),
        "needs": [["mirror_shield"]], "helps": ["bow", "fire_arrow"]},
    "gekko_jelly": {
        "name": "Gekko and the Mad Jelly", "group": "small", "look": "gekko",
        "about": "Great Bay Temple's Gekko, inside a jelly that swallows you. An ice arrow freezes the jelly, and it "
                 "falls to pieces.",
        "actor": "ACTOR_EN_BIGSLIME", "params": 2, "objects": ["OBJECT_BIGSLIME", "OBJECT_FR"],
        "cs": [{}, {"priority": 2001, "hud": 1, "letterbox": 0}], "scene": "SCENE_SEA", "end": "gone",
        "own_lights": [0, 1, 5, 6, 7],
        "reach": 250, "tall": 450, "at": (1345, -390, -2760, -690, 0), "heart": (1338, -690, -2300),
        "warp": (1338, -690, -2460), "needs": [["bow", "ice"], ["ice_arrow", "ice"]]},
    "gekko": {
        "name": "Gekko on Snapper", "group": "small", "look": "gekko",
        "about": "Woodfall Temple's Gekko, who jumps on a Snapper's back. Turn the Snapper over, and shoot the Gekko "
                 "off the walls.",
        "actor": "ACTOR_EN_PAMETFROG", "params": 1, "objects": ["OBJECT_BIGSLIME", "OBJECT_TL", "OBJECT_FR"],
        "cs": [{}, {"priority": 2001, "hud": 1, "letterbox": 0}], "scene": "SCENE_MITURIN", "end": "gone",
        "own_lights": True, "reach": 400, "tall": 400, "helps": ["bow", "deku_mask", "goron_mask"]},
    "wizrobe": {
        "name": "Wizrobe", "group": "small", "look": "wizrobe", "size": 1.5,
        "about": "The wizard of ice or fire, who comes up on one of his stands and is gone again. He leads Link "
                 "round his room, then splits into many.",
        "actor": "ACTOR_EN_WIZ", "objects": ["OBJECT_WIZ"],
        "variants": {"ice": ("Ice", {"params": 0x017F}), "fire": ("Fire", {"params": 0x007F}),
                     "fire_quiet": ("Fire, and the room's music goes on", {"params": 0x027F})},
        "cs": [{}, {"priority": 400, "end_cam": 0}], "end": "gone", "stands": "ACTOR_EN_WIZ_BROCK",
        "reach": 400, "tall": 200, "helps": ["bow"]},
    "gomess": {
        "name": "Gomess", "group": "small", "look": "gomess",
        "about": "The reaper of Stone Tower Temple, behind a cloud of bats, in the dark. A light arrow scatters them "
                 "from his heart.",
        "actor": "ACTOR_EN_DEATH", "objects": ["OBJECT_DEATH"], "cs": {}, "scene": "SCENE_INISIE_R",
        "seen": ["EVENTINF_INTRO_CS_WATCHED_GOMESS"], "end": "gone", "own_lights": [20],
        "reach": 420, "tall": 400, "helps": ["bow", "light_arrow"]},
    "wart": {
        "name": "Wart", "group": "small", "look": "wart",
        "about": "The one-eyed masked jelly of Great Bay Temple, on the ceiling until you look up at it. Shoot its "
                 "bubbles off it, then its eye.",
        "actor": "ACTOR_BOSS_04", "objects": ["OBJECT_BOSS04"], "seen": ["EVENTINF_INTRO_CS_WATCHED_WART"],
        "end": "gone", "there": True, "reach": 400, "tall": 650, "helps": ["bow", "hookshot", "zora_mask"]},
    "pirate": {
        "name": "Pirate leader", "group": "small", "look": "pirate", "size": 1.25,
        "about": "One of the Pirates' Fortress's three swordfighters: she circles, leaps and slashes with two "
                 "scimitars. If she beats Link she throws him out, and he may come back.",
        "actor": "ACTOR_EN_KAIZOKU", "params": 0x1FC0, "objects": ["OBJECT_KZ"], "cs": {"priority": 1900},
        "end": "gone", "there": True, "loses": True,
        "variants": {"orange": ("In orange", {"turn": 0}), "lavender": ("In lavender", {"turn": 1}),
                     "green": ("In green", {"turn": 2})},
        "reach": 210, "tall": 250},
    # Ocarina of Time's
    "oot_gohma": {
        "name": "Gohma", "group": "boss", "look": "gohma",
        "about": "The parasitic armored arachnid of the Great Deku Tree: she waits on her ceiling till Link looks up "
                 "at her, and lays eggs. Shoot her eye while it's red, then strike it.",
        "ocarina": "Boss_Goma", "scene": "deku_tree_boss", "songs": ["boss"], "end": "warp", "there": True,
        "reach": 450, "tall": 400, "at": (-160, -280, -371, -640, 0), "heart": (141, -640, -84), "warp": (0, -640, 0),
        "helps": ["bow"]},
    "oot_king_dodongo": {
        "name": "King Dodongo", "group": "boss", "look": "king_dodongo",
        "about": "The infernal dinosaur of Dodongo's Cavern: he rolls round his pit of lava. Throw a bomb into his mouth "
                 "as he breathes in.",
        "ocarina": "Boss_Dodongo", "scene": "dodongos_cavern_boss", "songs": ["dinosaur_boss"], "end": "warp",
        "after": [("Bg_Breakwall", 0x6000, (-890, -1523, -3304), (0, 0, 0))],  # (the lava, hard: as he's beaten he does)
        "there": True, "reach": 500, "tall": 500, "at": (-1386, -1504, -3339, -1504, 0), "middle": (-890, -3304),
        "below": -800, "hot": -1515,
        "heart": (-690, -1524, -3304), "warp": (-890, -1524, -3304), "needs": [["bombs"]]},
    "oot_barinade": {
        "name": "Barinade", "group": "boss", "look": "barinade",
        "about": "The bio-electric anemone in Jabu-Jabu's Belly: cut it loose from the ceiling, then stun it through its "
                 "ring of jellyfish.",
        "ocarina": "Boss_Va", "scene": "jabu_jabu_boss", "songs": ["boss"], "end": "warp", "there": True,
        "reach": 500, "tall": 400, "at": (10, 0, -220, 0, 0), "heart": (170, 0, -220), "warp": (10, 0, -220),
        "needs": [["zora_mask"]]},
    "oot_phantom_ganon": {
        "name": "Phantom Ganon", "group": "boss", "look": "phantom_ganon",
        "about": "The evil spirit from beyond, on his horse, in the paintings of the Forest Temple: shoot him as he rides "
                 "out of one, then strike his balls of light back at him.",
        "ocarina": "Boss_Ganondrof", "scene": "forest_temple_boss", "songs": ["boss"], "end": "warp", "there": True,
        "reach": 400, "tall": 700, "at": (15, 606, -3321, -33, 0), "heart": (214, -33, -3315), "warp": (14, -33, -3315),
        "needs": [["bow"], ["hookshot", "bow"]]},
    "oot_volvagia": {
        "name": "Volvagia", "group": "boss", "look": "volvagia",
        "about": "The subterranean lava dragon of the Fire Temple: he comes up from the holes of his island. Strike his "
                 "head as it's out, as a Goron.",
        "ocarina": "Boss_Fd", "scene": "fire_temple_boss", "songs": ["dinosaur_boss"], "end": "warp", "there": True,
        "reach": 400, "tall": 900, "at": (-2, 90, 11, 90, 0), "hot": -90, "climbs": (0, 0, 480), "heart": (0, 100, 200),
        "warp": (0, 100, 0),
        "needs": [["goron_mask"]]},
    "oot_morpha": {
        "name": "Morpha", "group": "boss", "look": "morpha",
        "about": "The giant aquatic amoeba of the Water Temple: its core swims in arms of water. Pull it out with the "
                 "Hookshot, and strike it.",
        "ocarina": "Boss_Mo", "scene": "water_temple_boss", "songs": ["boss"], "end": "warp", "there": True,
        "reach": 600, "tall": 600, "at": (20, -280, 14, -280, 0), "pool": (-680, -680, 680, 680),
        "steps": [(480, -48, 0), (-480, -48, 0), (0, -48, 480), (0, -48, -480)], "climbs": (0, 0, 280),
        "heart": (-200, -280, 0),
        "warp": (0, -280, 0),
        "needs": [["hookshot"]]},
    "oot_twinrova": {
        "name": "Twinrova", "group": "boss", "look": "twinrova",
        "about": "The sorceress sisters of the Spirit Temple, one of fire and one of ice: turn each one's magic on the "
                 "other with the Mirror Shield.",
        "ocarina": "Boss_Tw", "scene": "spirit_temple_boss", "songs": ["boss", "kotake_koume"], "end": "warp",
        "there": True, "reach": 600, "tall": 800, "at": (-10, 529, 0, 240, 315), "climbs": (0, 0, 370),
        "heart": (-600, 230, 0), "warp": (600, 230, 0), "needs": [["mirror_shield"]]},
    "oot_bongo_bongo": {
        "name": "Bongo Bongo", "group": "boss", "look": "bongo_bongo",
        "about": "The phantom shadow beast of the Shadow Temple, over a drum as wide as his room: shoot his hands, then "
                 "his eye, which only the Lens of Truth shows.",
        "ocarina": "Boss_Sst", "scene": "shadow_temple_boss", "songs": ["boss"], "end": "warp", "there": True,
        "reach": 500, "tall": 700, "at": (-50, 1358, 7, -100, 0), "below": 1000, "hole": (700, -100),
        "heart": (-50, 0, -200), "warp": (-50, 0, 0),
        "helps": ["bow", "lens"]},
    "oot_ganondorf": {
        "name": "Ganondorf", "group": "boss", "look": "ganondorf",
        "about": "The Great King of Evil, at the top of his tower: strike his ball of light back at him, then stun him "
                 "with a light arrow, over tiles that fall.",
        "ocarina": "Boss_Ganon", "scene": "ganondorf_boss", "songs": ["ganondorf"], "end": "leave", "there": True,
        "helpers": TILES, "after": TILES, "climbs": (0, 0, 120),
        "reach": 480, "tall": 480, "at": (-5, 0, 2, 0, 0), "heart": (0, 0, 120), "warp": (0, 0, 0),
        "needs": [["bow", "light"], ["light_arrow", "light"]]},
    "oot_ganon": {
        "name": "Ganon", "group": "boss", "look": "ganon",
        "about": "The last of the King of Evil, by night in the ruins of his castle: stun him with a light arrow, and "
                 "strike his tail.",
        "ocarina": "Boss_Ganon2", "scene": "ganon_boss", "songs": ["ganon"], "end": "leave", "there": True, "open": True,
        "reach": 1000, "tall": 900, "at": (-263, 1086, -216, 1086, 0), "heart": (-280, 1086, 0),
        "warp": (-280, 1086, -220), "helps": ["bow", "light_arrow"]},
}


def fixed(fight):
    """Whether a fight (its row) works at one place only"""
    return "at" in fight


def params(fight):
    """A fight's actor's params: none said, 0 (Ocarina's: -1, as every room of that game's says its boss)"""
    return fight.get("params", 0 if "actor" in fight else 0xFFFF)


def chain(fight):
    """A fight's cutscene entries, as the keywords of scenekit.Cutscene each"""
    cs = fight.get("cs", {})
    return [dict(c) for c in ([cs] if isinstance(cs, dict) else cs)]


def table():
    """The editor's list of them, in this list's order: what each is called and like, what its room and its Link should
    have, and which of the choices a fight can have are its own"""
    return [{"fight": key, "name": f["name"], "about": f["about"], "group": f["group"], "look": f["look"],
             "size": f.get("size", 1), "reach": f["reach"], "tall": f["tall"],
             "shape": f["shape"][1] if "shape" in f else None, "sky": bool(f.get("sky")),
             "fixed": fixed(f), "needs": f.get("needs", []), "helps": f.get("helps", []),
             "variants": [[name, label] for name, (label, _) in f.get("variants", {}).items()],
             "stands": "stands" in f, "loses": bool(f.get("loses"))}
            for key, f in FIGHTS.items()]
