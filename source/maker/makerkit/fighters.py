"""
What fights: every ready-made body a boss or a creature can have (maker/README.md, "Bodies and attack cards"), each a
model of either game's with the animation it does each thing in, how big it is and how it holds itself, and what it's
like as the maker's own boss ("phases") or creature ("cards", "health"...). Data alone: parts/fight.py reads it. A body
of Ocarina of Time's needs the maker's Ocarina ROM, as its model does.

  "stalfos": {"name": what the editor calls it, "model": its catalog id,
              "poses": "stand=Middle guard; walk=Fast advance; ...", each an animation of the model's by name (POSES),
              "voice": a line of VOICES, "size": its scale at a boss's 1 (1: the game's own),
              "radius", "height": its body (its model's box by default), "lift": how high it floats, "dips", "bobs",
              "parts": [[model id, [side, up, ahead], animation while it attacks, animation else]],
              "tail": [model id, how many, how far apart],
              "tough": what hurts it and what knocks it down (parts/fight.py's), "cards": its attacks,
              "creature": {its health, move, speed... as a creature}, "boss": {its health, phases... as a boss}}
"group" is what the editor lists it under: "boss", "creature" or "both".
"""

POSES = ("stand", "walk", "windup", "attack", "jump", "roar", "hurt", "down", "die", "rest")

# Its sounds: as it begins, hurt, beaten, and at an attack's tell (the game's NA_SE_EN_ names, each one of its own
# actors plays: the game has names left of sounds it hasn't, and one of those stops it dead; none that
# loops till it's stopped)
VOICES = {
    "lizard": ("RIZA_CRY", "RIZA_DAMAGE", "RIZA_DEAD", "RIZA_ATTACK"),
    "wolf": ("WOLFOS_CRY", "WOLFOS_DAMAGE", "WOLFOS_DEAD", "WOLFOS_ATTACK"),
    "bones": ("STALKIDS_SURPRISED", "STALKID_DAMAGE", "STALKID_DEAD", "STALKID_ATTACK"),
    "little_bones": ("STALKID_APPEAR", "STALKID_DAMAGE", "STALKID_DEAD", "STALKID_ATTACK"),
    "ghost": ("PO_LAUGH", "PO_DAMAGE", "PO_DEAD", "PO_LAUGH2"),
    "dead": ("REDEAD_CRY", "REDEAD_DAMAGE", "REDEAD_DEAD", "REDEAD_AIM"),
    "bat": ("FFLY_ATTACK", "FFLY_DEAD", "FFLY_DEAD", "FFLY_ATTACK"),
    "bird": ("KAICHO_CRY", "KAICHO_DEAD", "KAICHO_DEAD", "KAICHO_ATTACK"),
    "tektite": ("TEKU_JUMP", "TEKU_DAMAGE", "TEKU_DEAD", "TEKU_JUMP"),
    "octorok": ("OCTAROCK_JUMP", "OCTAROCK_DEAD1", "OCTAROCK_DEAD2", "OCTAROCK_JUMP"),
    "big_octo": ("DAIOCTA_LAND", "DAIOCTA_DAMAGE", "DAIOCTA_DEAD2", "DAIOCTA_REVERSE"),
    "scrub": ("NUTS_UP", "NUTS_DAMAGE", "NUTS_DEAD", "NUTS_THROW"),
    "plant": ("DEKU_WAKEUP", "DEKU_DAMAGE", "DEKU_DEAD", "DEKU_MOUTH"),
    "statue": ("AMOS_WAVE", "IRONNACK_ARMOR_HIT", "AMOS_WALK", "AMOS_VOICE"),
    "machine": ("BIMOS_AIM", "IRONNACK_ARMOR_HIT", "IRONNACK_ARMOR_HIT", "BIMOS_AIM"),
    "jelly": ("SLIME_SURFACE", "SLIME_DAMAGE", "SLIME_DEAD", "SLIME_JUMP1"),
    "bubble": ("BUBLE_LAUGH", "BUBLE_DAMAGE", "BUBLE_DEAD", "BUBLE_BITE"),
    "hand": ("FALL_AIM", "FALL_DAMAGE", "FLOORMASTER_SM_DEAD", "FALL_CATCH"),
    "knight": ("IRONNACK_PULLOUT", "IRONNACK_DAMAGE", "IRONNACK_DEAD", "IRONNACK_SWING_AXE"),
    "thief": ("ANSATSUSYA_LAUGH", "ANSATSUSYA_DAMAGE", "ANSATSUSYA_DEAD", "ANSATSUSYA_SKIP"),
    "leever": ("RIVA_MOVE", "RIVA_DAMAGE", "RIVA_DEAD", "RIVA_MOVE"),
    "dodongo": ("DODO_J_CRY", "DODO_J_DAMAGE", "DODO_J_DEAD", "DODO_J_TAIL"),
    "big_dodongo": ("INBOSS_ROAR_OLD", "INBOSS_DAMAGE_OLD", "INBOSS_DEAD_OLD", "INBOSS_ROAR_OLD"),
    "witch": ("KOUME_LAUGH", "KOUME_DAMAGE", "KOUME_DAMAGE2", "TWINROBA_SHOOT_VOICE"),
    "phantom": ("BOSU_LAUGH_DEMO", "BOSU_DAMAGE", "BOSU_DEAD_VOICE", "BOSU_ATTACK"),
    "spider": ("STALTU_LAUGH", "STALTU_DAMAGE", "STALTU_DEAD", "STALTU_UP"),
    "giant": ("EYEGOLE_STAND", "EYEGOLE_DAMAGE", "EYEGOLE_DEAD", "EYEGOLE_ATTACK"),
    "pirate": ("PIRATE_SHOUT", "PIRATE_DAMAGE", "PIRATE_DEAD", "PIRATE_ATTACK"),
    "wizard": ("WIZ_LAUGH", "WIZ_DAMAGE", "WIZ_DEAD", "WIZ_VOICE"),
    "servant": ("YASE_LAUGH_K", "YASE_DAMAGE", "YASE_DEAD_VOICE", "YASE_ATTACK_W"),
}


def card(kind, **k):
    return dict({"kind": kind}, **k)


def phase(share, cards, order="random", **k):
    return dict({"from": share, "cards": cards, "order": order}, **k)


SHOVE = card("charge", damage=8, speed=9, range=250, windup=16, recovery=20)
BITE = card("swipe", damage=8, range=45, speed=6, hold=14, windup=14, recovery=20, far=130)
SLASH = card("swipe", damage=8, range=60, speed=8, hold=14, windup=14, recovery=22, far=150)
LEAP = card("slam", damage=8, speed=6, range=100, windup=16, recovery=24, far=300)
SPIT = card("volley", damage=8, count=1, speed=11, range=600, windup=20, recovery=20, near=80)

FIGHTERS = {
    # ------------------------------------------------------------------------------------------- Ocarina's bosses
    "gohma": {
        "name": "Queen Gohma", "group": "boss", "model": "oot:goma/gGohmaSkel", "voice": "spider",
        "poses": "stand=Stand; walk=Walk; windup=Prepare attack; attack=Attack; jump=Land; roar=Initial landing; "
                 "hurt=Damage; down=Stunned; die=Death; rest=Rest after attack",
        "radius": 65, "height": 100, "boss_size": 1.4,
        "tough": {"armour": "down", "stuns": ["arrow", "nut", "hookshot", "deku"]},
        "boss": {"health": 10, "phases": [
            phase(1.0, [card("swipe", damage=16, range=70, speed=10, hold=16, windup=30, recovery=30),
                        card("charge", damage=16, speed=11, range=500, attack_anim="Walk")], speed=2.5, pause=45),
            phase(0.5, [card("swipe", damage=16, range=70, speed=12, hold=16, windup=24, recovery=26,
                             attack_anim="Violent attack"),
                        card("summon", creature="gohma_larva", count=2, range=120, attack_anim="Lay eggs"),
                        card("charge", damage=16, speed=14, range=600, attack_anim="Walk")], speed=3.2, pause=35)]}},
    "king_dodongo": {
        "name": "King Dodongo", "group": "boss", "model": "oot:kingdodongo/object_kingdodongo_Skel_01B310",
        "voice": "big_dodongo",
        "poses": "stand=Move 1; walk=Move 13; windup=Move 10; attack=Move 8; jump=Move 14; roar=Move 10; hurt=Move 3; "
                 "down=Move 7; die=Move 4; rest=Move 11",
        "radius": 90, "height": 150, "tough": {"armour": "down", "stuns": ["bomb"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("breath", element="fire", damage=16, range=330, hold=50, windup=50, recovery=30),
                        card("charge", damage=24, speed=11, range=900, windup=30, recovery=50, attack_anim="Move 13")],
                  "turn", speed=2.0, pause=50),
            phase(0.4, [card("breath", element="fire", damage=16, range=380, hold=55, windup=40, recovery=24),
                        card("charge", damage=24, speed=15, range=1200, windup=24, recovery=44, attack_anim="Move 13"),
                        card("slam", damage=16, speed=9, range=450, windup=30)], speed=2.6, pause=35)]}},
    "barinade": {
        "name": "Barinade", "group": "boss", "model": "oot:bv/gBarinadeBodySkel", "voice": "jelly",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Barinade body", "radius": 75, "height": 190,
        "parts": [["oot:bv/gBarinadeBariSkel", [110, 60, 0], None, None],
                  ["oot:bv/gBarinadeBariSkel", [-110, 60, 0], None, None]],
        "tough": {"armour": "opening", "stuns": ["zora", "hookshot"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("beam", element="shock", damage=16, range=22, hold=50, windup=35, recovery=40),
                        card("summon", creature="biri", count=3, range=160)], speed=1.2, pause=40, move="stay"),
            phase(0.6, [card("spin", element="shock", damage=16, speed=6, range=60, hold=80, windup=24, recovery=45),
                        card("beam", element="shock", damage=16, range=22, hold=60, windup=30, recovery=36)],
                  speed=2.6, pause=35),
            phase(0.3, [card("spin", element="shock", damage=16, speed=9, range=70, hold=90, windup=20, recovery=45),
                        card("rain", element="shock", damage=16, count=8, range=280, windup=24, recovery=40)],
                  speed=3.5, pause=28)]}},
    "phantom_ganon": {
        "name": "Phantom Ganon", "group": "boss", "model": "oot:gnd/gPhantomGanonSkel", "voice": "phantom",
        "poses": "stand=Neutral; walk=Neutral; windup=Charge windup; attack=Throw; jump=Charge start; roar=Mask on; "
                 "hurt=Ground damage; down=Stunned; die=Scream; rest=Limp",
        "radius": 30, "height": 110, "lift": 60, "dips": True, "bobs": True, "tough": {"armour": "opening"},
        "boss": {"health": 14, "phases": [
            phase(1.0, [card("vanish", range=260, hold=20, count=1, windup=12, recovery=10),
                        card("orbs", element="shock", damage=16, count=1, speed=11, rally=1, windup=24, recovery=16),
                        card("charge", element="shock", damage=16, speed=16, range=700, windup=26, recovery=50,
                             attack_anim="Charge")], speed=3, pause=25, move="circle"),
            phase(0.5, [card("orbs", element="shock", damage=16, count=1, speed=14, rally=3, windup=20, recovery=12),
                        card("charge", element="shock", damage=16, speed=20, range=900, windup=20, recovery=44,
                             attack_anim="Charge"),
                        card("vanish", range=220, hold=14, count=2, windup=10, recovery=10)],
                  speed=4, pause=18, move="circle")]}},
    "volvagia": {
        "name": "Volvagia", "group": "boss", "model": "oot:fd/gVolvagiaHeadSkel", "voice": "big_dodongo",
        "poses": "stand=Emerge; walk=Emerge; windup=Emerge (3); attack=Emerge (3); roar=Emerge (3)",
        "radius": 40, "height": 70, "lift": 90, "dips": True, "bobs": True,
        "tail": ["oot:fd/gVolvagiaBodySkel", 10, 34], "boss_size": 1.2,
        "tough": {"armour": "opening", "stuns": ["bomb", "goron"]},
        "boss": {"health": 14, "phases": [
            phase(1.0, [card("breath", element="fire", damage=16, range=330, hold=45, windup=30, recovery=40),
                        card("burrow", damage=16, speed=8, range=90, hold=90, windup=20, recovery=50),
                        card("charge", element="fire", damage=16, speed=14, range=900, windup=20, recovery=36)],
                  speed=4.5, pause=30),
            phase(0.5, [card("rain", element="fire", damage=16, count=10, range=300, windup=26, recovery=26),
                        card("breath", element="fire", damage=16, range=380, hold=50, windup=24, recovery=36),
                        card("burrow", damage=16, speed=11, range=100, hold=80, windup=16, recovery=44)],
                  speed=5.5, pause=22)]}},
    "bongo_bongo": {
        "name": "Bongo Bongo", "group": "boss", "model": "oot:sst/gBongoHeadSkel", "voice": "phantom",
        "poses": "stand=Eye close idle; walk=Eye open idle; windup=Eye open; attack=Charge; jump=Charge; "
                 "roar=Eye open; hurt=Damage; down=Stunned; die=Knockout; rest=Eye open idle",
        "radius": 90, "height": 260, "size": 0.35, "lift": 90, "dips": True, "bobs": True,
        "parts": [["oot:sst/gBongoLeftHandSkel", [330, 60, 180], "Clench", "Idle"],
                  ["oot:sst/gBongoRightHandSkel", [-330, 60, 180], "Clench", "Idle"]],
        "tough": {"armour": "down", "stuns": ["arrow", "hookshot", "light"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("slam", damage=16, speed=9, range=500, windup=30),
                        card("swipe", damage=16, range=120, speed=8, hold=20, windup=30, recovery=30),
                        card("charge", damage=24, speed=16, range=900, windup=40, recovery=50)], speed=3, pause=35),
            phase(0.5, [card("grab", damage=16, speed=13, range=450, hold=50, windup=26, finish="crush"),
                        card("slam", damage=16, speed=12, range=600, windup=24),
                        card("volley", element="poison", damage=8, count=6, spread="fan", speed=11, windup=26),
                        card("charge", damage=24, speed=20, range=1000, windup=32, recovery=44)],
                  speed=3.8, pause=26)]}},
    "morpha": {
        "name": "Morpha", "group": "boss", "model": "oot:mo/gMorphaCoreMembraneDL", "voice": "jelly", "poses": "",
        "radius": 28, "height": 45, "lift": 40, "bobs": True, "dips": True, "boss_size": 1.5,
        "tough": {"armour": "opening", "stuns": ["hookshot", "ice", "zora"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("grab", damage=16, speed=13, range=450, hold=60, windup=30, recovery=40),
                        card("volley", element="water", damage=8, count=5, spread="fan", speed=10, windup=24)],
                  speed=3.5, pause=30, move="keep"),
            phase(0.5, [card("spin", element="water", damage=16, speed=8, range=90, hold=80, windup=24, recovery=40),
                        card("grab", damage=16, speed=17, range=550, hold=60, windup=24, recovery=36),
                        card("volley", element="water", damage=8, count=12, spread="ring", speed=9, windup=24)],
                  speed=4.5, pause=22, move="keep")]}},
    "kotake": {
        "name": "Kotake", "group": "boss", "model": "oot:tw/gTwinrovaKotakeSkel", "voice": "witch",
        "poses": "stand=Idle loop; walk=Fly; windup=Attack start; attack=Attack loop; jump=Spin; roar=Laugh; "
                 "hurt=Damage start; down=Damage start; die=Damage start; rest=Damage end",
        "radius": 28, "height": 55, "lift": 80, "dips": True, "bobs": True, "tough": {"stuns": ["fire", "light"]},
        "boss": {"health": 8, "phases": [
            phase(1.0, [card("beam", element="ice", damage=16, range=20, hold=50, windup=30, recovery=40),
                        card("volley", element="ice", damage=8, count=5, spread="fan", speed=12)],
                  speed=4, pause=25, move="circle")]}},
    "koume": {
        "name": "Koume", "group": "boss", "model": "oot:tw/gTwinrovaKoumeSkel", "voice": "witch",
        "poses": "stand=Idle loop; walk=Fly; windup=Attack start; attack=Attack loop; jump=Spin; roar=Laugh; "
                 "hurt=Damage start; down=Damage start; die=Damage start; rest=Damage end",
        "radius": 28, "height": 55, "lift": 80, "dips": True, "bobs": True, "tough": {"stuns": ["ice", "light"]},
        "boss": {"health": 8, "phases": [
            phase(1.0, [card("beam", element="fire", damage=16, range=20, hold=50, windup=30, recovery=40),
                        card("volley", element="fire", damage=8, count=5, spread="fan", speed=12)],
                  speed=4, pause=25, move="circle")]}},
    "twinrova": {
        "name": "Twinrova", "group": "boss", "model": "oot:tw/gTwinrovaSkel", "voice": "witch",
        "poses": "stand=Hover; walk=Hover; windup=Wind up; attack=Ice attack; jump=Fire attack; roar=Laugh; "
                 "hurt=Damage; down=Stun loop; die=Death; rest=Hover",
        "radius": 60, "height": 170, "size": 0.5, "lift": 60, "dips": True, "bobs": True,
        "tough": {"armour": "down", "stuns": ["light", "bomb"]},
        "boss": {"health": 16, "phases": [
            phase(1.0, [card("beam", element="ice", damage=16, range=26, hold=45, windup=30, attack_anim="Ice attack"),
                        card("beam", element="fire", damage=16, range=26, hold=45, windup=30,
                             attack_anim="Fire attack"),
                        card("orbs", element="light", damage=16, count=1, speed=11, rally=0, windup=24)],
                  speed=3.5, pause=26, move="circle"),
            phase(0.5, [card("volley", element="ice", damage=8, count=7, spread="fan", speed=13,
                             attack_anim="Ice attack"),
                        card("rain", element="fire", damage=16, count=8, range=280, attack_anim="Fire attack"),
                        card("orbs", element="light", damage=16, count=2, speed=13, rally=1, windup=20)],
                  speed=4.5, pause=20, move="circle")]}},
    "ganondorf": {
        "name": "Ganondorf", "group": "boss", "model": "oot:ganon/gGanondorfSkel", "voice": "phantom",
        "poses": "stand=Float; walk=Float; windup=Charge light ball; attack=Throw; jump=Pound; roar=Laugh while "
                 "leaning; hurt=Damage; down=Vulnerable; die=Defeated start; rest=Light energy hit",
        "radius": 32, "height": 110, "lift": 70, "dips": True, "bobs": True, "boss_size": 1.1,
        "tough": {"armour": "down", "stuns": ["light"]},
        "boss": {"health": 18, "phases": [
            phase(1.0, [card("orbs", element="light", damage=16, count=1, speed=12, rally=2, windup=24, recovery=14),
                        card("slam", damage=16, speed=10, range=500, windup=26, attack_anim="Pound"),
                        card("volley", element="dark", damage=8, count=5, spread="fan", speed=12)],
                  speed=3, pause=30, move="keep"),
            phase(0.5, [card("orbs", element="light", damage=24, count=1, speed=15, rally=4, windup=20, recovery=12),
                        card("volley", element="dark", damage=16, count=8, spread="fan", speed=14, windup=40,
                             windup_anim="Big magic windup", attack_anim="Big magic throw"),
                        card("slam", damage=16, speed=13, range=700, windup=20, attack_anim="Pound"),
                        card("rain", element="shock", damage=16, count=8, range=300)],
                  speed=4, pause=22, move="circle")]}},
    "ganon": {
        "name": "Ganon", "group": "boss", "model": "oot:ganon2/gGanonSkel", "voice": "giant",
        "poses": "stand=Guard idle; walk=Walk; windup=Guard idle; attack=Right sword swing; jump=Uncurl and flail; "
                 "roar=Roar; hurt=Damage; down=Stun loop; die=Dead start; rest=Guard idle",
        "radius": 75, "height": 145, "boss_size": 1.3,
        "tough": {"armour": "opening", "stuns": ["light"]},
        "boss": {"health": 22, "phases": [
            phase(1.0, [card("swipe", damage=24, range=130, speed=8, hold=26, windup=26, recovery=34),
                        card("swipe", damage=24, range=130, speed=8, hold=22, windup=20, recovery=34,
                             attack_anim="Left sword swing"),
                        card("charge", damage=24, speed=12, range=700, attack_anim="Walk")], speed=3, pause=26),
            phase(0.5, [card("swipe", damage=32, range=140, speed=11, hold=22, windup=18, recovery=30),
                        card("spin", element="fire", damage=24, speed=7, range=130, hold=60, windup=24, recovery=44),
                        card("slam", element="fire", damage=24, speed=12, range=700, windup=24),
                        card("rain", element="fire", damage=16, count=10, range=320, windup=30)],
                  speed=3.8, pause=20)]}},
    "big_octo": {
        "name": "Big Octo", "group": "boss", "model": "oot:bigokuta/object_bigokuta_Skel_006BC0", "voice": "big_octo",
        "poses": "stand=Move 1; walk=Move 1; windup=Move 5; attack=Move 4; roar=Move 5; hurt=Move 2; down=Move 2; "
                 "die=Move 3; rest=Move 2",
        "radius": 70, "height": 130, "tough": {"armour": "front", "stuns": ["zora", "hookshot"]},
        "boss": {"health": 8, "phases": [
            phase(1.0, [card("spin", damage=16, speed=5, range=40, hold=70, windup=20, recovery=50),
                        card("charge", damage=16, speed=12, range=700),
                        card("volley", element="water", damage=8, count=3, speed=11)], speed=3, pause=30)]}},
    "dead_hand": {
        "name": "Dead Hand", "group": "boss", "model": "oot:dh/object_dh_Skel_007E88", "voice": "dead",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Move 6; walk=Move 6; windup=Move 8; attack=Move 2; jump=Move 3; hurt=Move 7; down=Move 7; "
                 "die=Move 4; rest=Move 8",
        "radius": 35, "height": 75, "boss_size": 1.4,
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("burrow", damage=16, speed=6, range=70, hold=80, windup=20, recovery=50),
                        card("grab", damage=16, speed=9, range=250, hold=60, grip=2, windup=30, finish="crush")],
                  speed=1.6, pause=40),
            phase(0.5, [card("burrow", damage=16, speed=8, range=80, hold=70, windup=16, recovery=44),
                        card("swipe", damage=16, range=70, speed=7, hold=16, windup=20),
                        card("grab", damage=16, speed=11, range=300, hold=60, grip=2, windup=24, finish="crush")],
                  speed=2.2, pause=30)]}},
    # ------------------------------------------------------------------------------------- Majora's Mask's bosses
    "odolwa": {
        "name": "Odolwa", "group": "boss", "model": "boss01/gOdolwaSkel", "voice": None, "size": 0.5,
        "poses": "stand=Ready; walk=Run; windup=Sword guard; attack=Vertical slash; jump=Jump; "
                 "roar=Moth summon dance; hurt=Damaged start; down=Stun; die=Death; rest=Ready",
        "radius": 90, "height": 220,
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("swipe", damage=16, range=110, speed=8, hold=18, windup=24, recovery=34),
                        card("slam", damage=16, speed=9, range=450)], speed=3, pause=30),
            phase(0.5, [card("spin", damage=16, speed=7, range=90, hold=60, attack_anim="Spin attack"),
                        card("slam", damage=16, speed=12, range=600),
                        card("summon", actor="ACTOR_EN_FIREFLY", params=2, count=3, range=160),
                        card("swipe", damage=16, range=110, speed=10, hold=18, windup=18)], speed=4, pause=22)]}},
    "goht": {
        "name": "Goht", "group": "boss", "model": "boss_hakugin/gGohtSkel", "voice": "giant", "size": 0.6,
        "poses": "stand=Stationary; walk=Run; windup=Stationary; attack=Run; jump=Run; down=Writhe on side; "
                 "die=Twitch on side", "radius": 100, "height": 240,
        "tough": {"stuns": ["bomb", "goron"]},
        "boss": {"health": 16, "phases": [
            phase(1.0, [card("charge", damage=24, speed=18, range=1500, windup=24, recovery=30),
                        card("rain", damage=16, count=6, range=260)], speed=7, pause=20, move="circle"),
            phase(0.5, [card("charge", damage=24, speed=22, range=1800, windup=20, recovery=26),
                        card("beam", element="shock", damage=16, range=24, hold=40, windup=30),
                        card("rain", element="fire", damage=16, count=9, range=300)],
                  speed=8, pause=16, move="circle")]}},
    "gyorg": {
        "name": "Gyorg", "group": "boss", "model": "boss03/gGyorgSkel", "voice": "big_octo", "size": 0.5,
        "poses": "stand=Idle; walk=Gentle swimming; windup=Backing up; attack=Fast swimming; jump=Jumping; "
                 "roar=Jumping; hurt=Stunned; down=Stunned; die=Flopping; rest=Crawling",
        "radius": 110, "height": 200, "lift": 50, "dips": True, "bobs": True, "tough": {"stuns": ["zora", "arrow"]},
        "boss": {"health": 14, "phases": [
            phase(1.0, [card("charge", damage=24, speed=16, range=1200), card("slam", damage=16, speed=9, range=500)],
                  speed=5, pause=26, move="circle"),
            phase(0.5, [card("grab", damage=24, speed=18, range=600, hold=50, finish="crush"),
                        card("summon", actor="ACTOR_EN_SB", params=0, count=2),
                        card("charge", damage=24, speed=20, range=1400)], speed=6, pause=20, move="circle")]}},
    "twinmold": {
        "name": "Twinmold", "group": "boss", "model": "boss02/gTwinmoldHeadSkel", "voice": "giant", "size": 3.0,
        "poses": "stand=Fly; walk=Fly; rest=Stationary", "radius": 22, "height": 28, "lift": 30, "bobs": True,
        "dips": True, "tail": ["boss02/gTwinmoldHeadSkel", 10, 22],
        "boss": {"health": 16, "phases": [
            phase(1.0, [card("burrow", damage=24, speed=9, range=90, hold=90, recovery=44),
                        card("charge", damage=24, speed=16, range=1400)], speed=6, pause=24),
            phase(0.5, [card("volley", element="fire", damage=16, count=6, spread="fan", speed=13),
                        card("burrow", damage=24, speed=12, range=100, hold=80, recovery=36),
                        card("charge", damage=24, speed=20, range=1600)], speed=7, pause=18)]}},
    "igos": {
        "name": "Igos du Ikana", "group": "boss", "model": "knight/gIgosSkel", "voice": "bones",
        "poses": "stand=Idle; walk=March; windup=Fast block standing; attack=Heavy attack; jump=Jump; roar=Igos laugh; "
                 "hurt=Damaged front; down=Struck by light ray; die=Fall backwards; rest=Idle",
        "radius": 40, "height": 110, "tough": {"armour": "front", "stuns": ["light", "fire"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("swipe", damage=16, range=90, speed=9, hold=18, attack_anim="Right swing"),
                        card("swipe", damage=24, range=90, speed=10, hold=22)], speed=2.5, pause=26),
            phase(0.5, [card("breath", element="ice", damage=16, range=280, hold=45,
                             windup_anim="Igos breath attack start", attack_anim="Igos breath attack"),
                        card("swipe", damage=24, range=90, speed=12, hold=22, windup=18),
                        card("slam", damage=16, speed=9, range=350)], speed=3.2, pause=20)]}},
    "gomess": {
        "name": "Gomess", "group": "boss", "model": "death/gGomessSkel", "voice": "phantom",
        "poses": "stand=Float; walk=Float; windup=Scythe spin; attack=Scythe swing; roar=Bat swarm start; "
                 "hurt=Damaged; down=Begin death; die=Death", "radius": 45, "height": 90, "lift": 35, "dips": True,
        "bobs": True, "tough": {"armour": "opening", "stuns": ["light"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("swipe", damage=16, range=100, speed=10, hold=20),
                        card("summon", actor="ACTOR_EN_FIREFLY", params=2, count=3, attack_anim="Bat swarm")],
                  speed=3, pause=26),
            phase(0.5, [card("spin", damage=16, speed=8, range=90, hold=60, attack_anim="Scythe spin"),
                        card("swipe", damage=16, range=110, speed=13, hold=20, windup=18),
                        card("vanish", range=200, hold=16, count=1)], speed=4, pause=18)]}},
    "wart": {
        "name": "Wart", "group": "boss", "model": "boss04/gWartSkel", "voice": "jelly", "size": 0.8,
        "poses": "stand=Idle", "radius": 95, "height": 180, "lift": 20, "bobs": True, "dips": True,
        "tough": {"armour": "opening", "stuns": ["arrow", "hookshot"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("charge", damage=16, speed=9, range=700), card("volley", damage=8, count=10,
                                                                            spread="ring", speed=8)],
                  speed=2, pause=34),
            phase(0.5, [card("slam", damage=16, speed=11, range=500), card("charge", damage=16, speed=14, range=900),
                        card("summon", actor="ACTOR_EN_SLIME", params=0, count=3)], speed=3, pause=24)]}},
    "majoras_mask": {
        "name": "Majora's Mask", "group": "boss", "model": "boss07/gMajorasMaskSkel", "voice": "phantom", "size": 9.0,
        "poses": "stand=Floating; walk=Floating; hurt=Jerking; down=Jerking; die=Jerking", "radius": 6, "height": 12,
        "lift": 10, "bobs": True, "dips": True, "tough": {"armour": "front", "stuns": ["arrow", "light"]},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("spin", damage=16, speed=11, range=20, hold=60), card("charge", damage=16, speed=14)],
                  speed=4, pause=24, move="circle"),
            phase(0.5, [card("beam", element="fire", damage=16, range=20, hold=50),
                        card("spin", damage=16, speed=14, range=20, hold=70)], speed=5, pause=18, move="circle")]}},
    "majoras_incarnation": {
        "name": "Majora's Incarnation", "group": "boss", "model": "boss07/gMajorasIncarnationSkel", "voice": "phantom",
        "poses": "stand=Stationary; walk=Run; windup=Pumping up; attack=Energy ball attack; jump=Taunt jump; "
                 "roar=Intro dance; hurt=Damaged; down=Jerking; die=Fall over start; rest=Taunt dance 1",
        "radius": 35, "height": 135,
        "boss": {"health": 14, "phases": [
            phase(1.0, [card("volley", element="fire", damage=8, count=6, speed=14),
                        card("rest", hold=50, attack_anim="Moonwalk", windup=10, recovery=10),
                        card("charge", damage=16, speed=16, range=900)], speed=7, pause=18, move="circle")]}},
    "majoras_wrath": {
        "name": "Majora's Wrath", "group": "boss", "model": "boss07/gMajorasWrathSkel", "voice": "phantom",
        "poses": "stand=Idle; walk=Sidestep; windup=Heavy breathing; attack=Long single whip attack; jump=Backflip; "
                 "roar=Taunt; hurt=Damaged; down=Stun; die=Death; rest=Heavy breathing",
        "radius": 35, "height": 130, "boss_size": 1.2, "tough": {"stuns": ["light"]},
        "boss": {"health": 20, "phases": [
            phase(1.0, [card("swipe", damage=16, range=220, speed=4, hold=20),
                        card("swipe", damage=16, range=60, speed=14, hold=16, attack_anim="Double kick and jump back")],
                  speed=4, pause=22),
            phase(0.5, [card("grab", damage=24, speed=15, range=350, hold=50, windup_anim="Grab", attack_anim="Throw"),
                        card("swipe", damage=24, range=260, speed=6, hold=24, attack_anim="Whip flurry attack"),
                        card("spin", damage=16, speed=8, range=120, hold=60, attack_anim="Spin attack")],
                  speed=5, pause=16)]}},
    # ------------------------------------------------------------- Those that are either: a mini-boss or a creature
    "gekko": {
        "name": "Gekko", "group": "both", "model": "bigslime/gGekkoSkel", "voice": None, "size": 1.71,
        "poses": "stand=Boxing stance; walk=Jump forward; windup=Windup punch; attack=Hook punch; jump=Jump up; "
                 "roar=Call; hurt=Damaged; down=Fall on ground; die=Knockback; rest=Nervous idle",
        "radius": 16, "height": 47, "cards": [SLASH, LEAP],
        "creature": {"health": 6, "speed": 3}},
    "eeno": {
        "name": "Eeno", "group": "both", "model": "snowman/gEenoSkel", "voice": None, "size": 1.2,
        "poses": "stand=Idle; walk=Idle; windup=Large snowball create; attack=Large snowball throw; jump=Emerge; "
                 "roar=Small snowball create; hurt=Damage; down=Damage; die=Damage; rest=Idle",
        "radius": 27, "height": 62, "cards": [dict(SPIT, element="ice")],
        "creature": {"health": 4, "speed": 0, "move": "stay"}},
    "dinolfos": {
        "name": "Dinolfos", "group": "both", "model": "dinofos/gDinolfosSkel", "voice": "lizard", "size": 1.5,
        "look": {"paints": [[20, 40, 40]]},
        "poses": "stand=Idle; walk=Walk; windup=Fire start; attack=Attack; jump=Jump; roar=Cry; hurt=Hit; down=Hit; "
                 "die=Die; rest=Idle", "radius": 20, "height": 50,
        "cards": [SLASH, LEAP, card("breath", element="fire", damage=8, range=150, hold=25, far=200)],
        "creature": {"health": 8, "speed": 3.5, "move": "circle"}},
    "garo_master": {
        "name": "Garo Master", "group": "both", "model": "jso/gGaroMasterSkel", "voice": "thief", "size": 1.2,
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Idle; walk=Bounce; windup=Slash start; attack=Slash loop; jump=Jump back; roar=Laugh; "
                 "hurt=Damaged; down=Fall down; die=Collapse; rest=Tremble", "radius": 21, "height": 54,
        "cards": [SLASH, card("vanish", range=160, hold=14, count=1), card("charge", damage=16, speed=16, range=500)],
        "creature": {"health": 8, "speed": 4, "move": "circle"}},
    "garo": {
        "name": "Garo", "group": "both", "model": "jso/gGaroSkel", "voice": "thief",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Idle; walk=Bounce; windup=Slash start; attack=Slash loop; jump=Jump back; roar=Laugh; "
                 "hurt=Damaged; down=Fall down; die=Collapse; rest=Tremble", "radius": 21, "height": 54,
        "tough": {"armour": "front"},
        "cards": [SLASH, card("charge", damage=16, speed=14, range=400, attack_anim="Dash attack"),
                  card("spin", damage=16, speed=6, range=45, hold=24, windup=16, attack_anim="Spin attack", far=180)],
        "creature": {"health": 6, "speed": 4, "move": "circle", "pause": 26}},
    "pirate": {
        "name": "Fighter pirate", "group": "both", "model": "kz/gFighterPirateSkel", "voice": "pirate", "size": 1.25,
        "look": {"paints": [[255, 130, 10]]},
        "poses": "stand=Fighting idle; walk=Sidestep; windup=Block; attack=Slash; jump=Jump; roar=Unsheathe; "
                 "hurt=Damage; down=Defeat; die=Defeat; rest=Lower weapons", "radius": 16, "height": 56,
        "tough": {"armour": "front"},
        "cards": [SLASH, card("spin", damage=16, speed=5, range=45, hold=26, windup=18, recovery=34,
                              attack_anim="Spin attack", far=180), dict(LEAP, attack_anim="Flip")],
        "creature": {"health": 10, "speed": 4, "move": "circle", "pause": 26},
        "boss": {"health": 10, "phases": [
            phase(1.0, [SLASH, card("spin", damage=16, speed=6, range=45, hold=30, windup=18, recovery=34,
                                    attack_anim="Spin attack"),
                        card("slam", damage=16, speed=8, range=200, attack_anim="Flip")],
                  speed=4, pause=22, move="circle")]}},
    "pirate_guard": {
        "name": "Pirate guard", "group": "creature", "model": "gla/gGerudoPurpleSkel", "voice": "pirate", "size": 1.2,
        "poses": "stand=Looking about; walk=Walking; windup=Slash to standing; attack=Horizontal slash; jump=Charging; "
                 "roar=Charging; hurt=Standing to crouch; down=Falling to ground; die=Falling to ground; "
                 "rest=Looking about", "radius": 16, "height": 56,
        "cards": [SLASH, card("charge", damage=8, speed=9, range=300, attack_anim="Charging")],
        "creature": {"health": 4, "speed": 4, "idle": "wander", "roam": 240, "notice": 300, "catches": True}},
    "wizrobe": {
        "name": "Wizrobe", "group": "both", "model": "wiz/gWizrobeSkel", "voice": "wizard", "size": 1.5,
        "poses": "stand=Idle; walk=Run; windup=Wind up; attack=Attack; jump=Dance; roar=Dance; hurt=Damage; "
                 "down=Damage; die=Damage; rest=Idle", "radius": 15, "height": 56,
        "cards": [card("volley", element="fire", damage=16, count=1, speed=12, range=600, windup=24, recovery=18,
                       near=60),
                  card("vanish", range=260, hold=20, count=1, windup=10, recovery=10)],
        "creature": {"health": 8, "speed": 0, "move": "stay", "notice": 600, "pause": 24},
        "boss": {"health": 10, "phases": [
            phase(1.0, [card("vanish", range=300, hold=24, count=1, recovery=10),
                        card("volley", element="fire", damage=16, count=1, speed=13, windup=22)],
                  "turn", speed=1, pause=16, move="stay"),
            phase(0.5, [card("vanish", range=360, hold=30, count=3, recovery=10),
                        card("volley", element="ice", damage=16, count=3, spread="fan", speed=13, windup=18)],
                  "turn", speed=1, pause=12, move="stay")]}},
    "eyegore": {
        "name": "Eyegore", "group": "both", "model": "eg/gEyegoreSkel", "voice": "giant",
        "poses": "stand=Idle; walk=Walk; windup=Stand; attack=Slam; jump=Slam; roar=Stand; hurt=Damaged; down=Stunned; "
                 "die=Death; rest=Stun end", "radius": 40, "height": 110,
        "tough": {"armour": "opening", "stuns": ["arrow", "light", "hookshot"]},
        "cards": [card("slam", damage=24, speed=5, range=160, windup=22, recovery=46, far=320),
                  card("swipe", damage=16, range=90, speed=5, hold=14, windup=16, recovery=30, far=170,
                       attack_anim="Left punch"),
                  card("beam", element="light", damage=16, range=10, hold=26, windup=26, recovery=44, near=150,
                       attack_anim="Laser")],
        "creature": {"health": 10, "speed": 2, "steady": True, "notice": 400, "pause": 30},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("slam", damage=24, speed=6, range=260, windup=20, recovery=44),
                        card("swipe", damage=16, range=100, speed=6, hold=14, attack_anim="Right punch"),
                        card("beam", element="light", damage=16, range=12, hold=34, recovery=44, attack_anim="Laser")],
                  speed=2.4, pause=24)]}},
    "igos_servant": {
        "name": "Igos's servant", "group": "both", "model": "knight/gKnightSkel", "voice": "servant",
        "poses": "stand=Idle; walk=Slow walk shielding; windup=Fast block standing; attack=Left swing; jump=Jump; "
                 "roar=Laugh 1; hurt=Damaged front; down=Fall backwards; die=Fall backwards; rest=Idle",
        "radius": 24, "height": 76, "tough": {"armour": "front", "stuns": ["light", "fire"]},
        "cards": [SLASH, card("swipe", damage=16, range=70, speed=9, hold=16, windup=18, recovery=26, far=170,
                              attack_anim="Low swing")],
        "creature": {"health": 8, "speed": 2.5, "pause": 30},
        "boss": {"health": 10, "phases": [
            phase(1.0, [SLASH, card("swipe", damage=16, range=70, speed=9, hold=16, attack_anim="Low swing"),
                        card("slam", damage=16, speed=8, range=220, attack_anim="Jump attack end")],
                  speed=3, pause=24)]}},
    "gibdo_guard": {
        "name": "Gibdo guard", "group": "creature", "model": "rd/gGibdoSkel", "voice": "dead",
        "poses": "stand=Idle; walk=Walk; windup=Idle; attack=Grab attack; roar=Stand up; hurt=Damage; down=Idle; "
                 "die=Death; rest=Grab end", "radius": 16, "height": 70, "tough": {"stuns": ["light", "fire"]},
        "cards": [card("grab", damage=16, speed=7, range=130, hold=60, grip=2, windup=22, recovery=40,
                       finish="crush", windup_anim="Look back", attack_anim="Grab attack", far=170)],
        "creature": {"health": 8, "speed": 1, "steady": True, "notice": 260}},
    "deku_guard": {
        "name": "Deku Palace guard", "group": "creature", "model": "dnk/gDekuPalaceGuardSkel", "voice": "scrub",
        "poses": "stand=Wait; walk=Walk; windup=Start; attack=Attack; jump=Jump; roar=Happy; hurt=Start; down=Dig; "
                 "die=Dig; rest=Wait", "radius": 16, "height": 44, "cards": [SPIT, BITE],
        "creature": {"health": 2, "speed": 2.5, "idle": "wander", "roam": 200, "notice": 260, "move": "keep",
                     "catches": True}},
    "gold_skulltula": {
        "name": "Gold Skulltula", "group": "creature", "model": "st/object_st_Skel_005298", "voice": "spider",
        "size": 0.5, "look": {"paints": [[0, 0, 0]], "tint": [255, 190, 30], "wash": 0.55},
        "poses": "stand=Move 1; walk=Move 1; windup=Move 2; attack=Move 3", "radius": 36, "height": 90,
        "lift": 36, "cards": [BITE], "creature": {"health": 2, "speed": 0, "move": "stay", "notice": 120}},
    "white_wolfos": {
        "name": "White Wolfos", "group": "both", "model": "wf/gWolfosWhiteSkel", "voice": "wolf", "size": 0.75,
        "poses": "stand=Wait; walk=Run; windup=Sidestep; attack=Slash; jump=Backflip; roar=Block; hurt=Damaged; "
                 "down=Rear up fall over; die=Rear up fall over; rest=Wait", "radius": 40, "height": 60,
        "cards": [SLASH, card("charge", damage=8, speed=11, range=250)],
        "creature": {"health": 6, "speed": 4, "move": "circle"}},
    "dark_link": {
        "name": "Dark Link", "group": "both", "model": "oot:torch2/gDarkLinkSkel", "voice": None,
        "look": {"paints": [[255, 0, 0]]},
        "poses": "stand=Stand, on guard; walk=Run ready; windup=Ready a big sword; attack=Fight left side slash; "
                 "jump=Jump slash; hurt=Targeted front hit right; down=Back down; die=Back down; rest=Stand, on guard",
        "radius": 18, "height": 60, "tough": {"armour": "front", "stuns": ["light", "nut", "bomb"]},
        "cards": [SLASH, card("charge", damage=16, speed=13, range=300),
                  card("slam", damage=16, speed=7, range=120, windup=14, recovery=26, far=260)],
        "creature": {"health": 10, "speed": 4, "move": "circle", "pause": 25},
        "boss": {"health": 14, "phases": [
            phase(1.0, [SLASH, card("charge", damage=16, speed=13, range=400),
                        card("spin", damage=16, speed=4, range=45, hold=20, windup=16, recovery=30)],
                  speed=4, pause=20, move="circle"),
            phase(0.5, [card("vanish", range=120, hold=14, count=1, windup=10, recovery=10),
                        dict(SLASH, damage=16, windup=11), card("slam", damage=16, speed=8, range=160, windup=14),
                        card("spin", damage=16, speed=6, range=50, hold=24, windup=12)],
                  speed=5, pause=14, move="circle")]}},
    "iron_knuckle": {
        "name": "Iron Knuckle", "group": "both", "model": "oot:ik/gIronKnuckleSkel", "voice": "knight",
        "look": {"paints": [[245, 255, 205], [185, 135, 25], [255, 255, 255]]},
        "poses": "stand=Block; walk=Walk; windup=Block; attack=Horizontal attack; jump=Vertical attack; "
                 "roar=Stand up; hurt=Front hit; down=Axe stuck; die=Death; rest=Recover from horizontal attack",
        "radius": 35, "height": 75, "boss_size": 1.2, "tough": {"stuns": []},
        "cards": [card("swipe", damage=48, range=75, speed=4, hold=22, windup=24, recovery=30, far=150),
                  card("swipe", damage=64, range=75, speed=5, hold=24, windup=30, recovery=44, far=150,
                       attack_anim="Vertical attack")],
        "creature": {"health": 20, "speed": 1.2, "steady": True, "notice": 250},
        "boss": {"health": 12, "phases": [
            phase(1.0, [card("swipe", damage=48, range=75, speed=4, hold=22, windup=26, recovery=34),
                        card("swipe", damage=64, range=75, speed=5, hold=24, windup=32, recovery=48,
                             attack_anim="Vertical attack")], speed=1.2, pause=24),
            phase(0.4, [card("swipe", damage=48, range=75, speed=9, hold=22, windup=18, recovery=28),
                        card("charge", damage=48, speed=12, range=400, attack_anim="Run"),
                        card("spin", damage=48, speed=6, range=75, hold=40, windup=24, recovery=46)],
                  speed=4, pause=18)]}},
    "flare_dancer": {
        "name": "Flare Dancer", "group": "both", "model": "oot:fw/gFlareDancerSkel", "voice": "bubble",
        "poses": "stand=Casting fire; walk=Chasing; windup=Casting fire; attack=Twirl; jump=Backflip; "
                 "down=Getting up; rest=Getting up", "radius": 28, "height": 85,
        "tough": {"armour": "opening", "stuns": ["hookshot", "bomb"]},
        "cards": [card("spin", element="fire", damage=16, speed=8, range=30, hold=50, windup=20, recovery=40),
                  card("volley", element="fire", damage=8, count=8, spread="ring", speed=8, windup=24)],
        "creature": {"health": 8, "speed": 4, "steady": True},
        "boss": {"health": 9, "phases": [
            phase(1.0, [card("spin", element="fire", damage=16, speed=8, range=30, hold=60, windup=20, recovery=44),
                        card("volley", element="fire", damage=8, count=8, spread="ring", speed=8, windup=24),
                        card("breath", element="fire", damage=16, range=220, hold=30, attack_anim="Casting fire")],
                  speed=4.5, pause=22)]}},
    "stalfos": {
        "name": "Stalfos", "group": "both", "model": "oot:sk2/gStalfosSkel", "voice": "bones",
        "look": {"paints": [[200, 0, 0]]},
        "poses": "stand=Middle guard; walk=Fast advance; windup=Block with shield; attack=Down slash; jump=Jumpslash; "
                 "roar=Laugh; hurt=Flinch from hit front; down=Fall over backwards; die=Fall over backwards; "
                 "rest=Recover from down slash", "radius": 28, "height": 80, "boss_size": 1.2,
        "tough": {"armour": "front", "stuns": ["nut", "bomb"]},
        "cards": [SLASH, card("swipe", damage=8, range=60, speed=8, hold=18, windup=16, recovery=26, far=150,
                              attack_anim="Up slash"),
                  card("slam", damage=16, speed=6, range=110, windup=18, recovery=30, near=100, far=320)],
        "creature": {"health": 10, "speed": 3.5, "move": "circle", "pause": 30},
        "boss": {"health": 10, "phases": [
            phase(1.0, [SLASH, card("slam", damage=16, speed=8, range=200),
                        card("charge", damage=16, speed=11, range=400)], speed=3.5, pause=24, move="circle")]}},
    "lizalfos": {
        "name": "Lizalfos", "group": "both", "model": "oot:zf/gLizalfosSkel", "voice": "lizard",
        "look": {"paints": [[0, 0, 0], [0, 0, 0]]},
        "poses": "stand=Idle; walk=Walk; windup=Idle; attack=Slash; jump=Jump; roar=Turn around unsheath sword; "
                 "hurt=Damaged; down=Damaged; die=Die; rest=Land on feet", "radius": 24, "height": 68,
        "cards": [SLASH, LEAP], "creature": {"health": 6, "speed": 4, "move": "circle", "pause": 30}},
    "oot_dinolfos": {
        "name": "Dinolfos (Ocarina's)", "group": "both", "model": "oot:zf/gDinolfosSkel", "voice": "lizard",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Idle; walk=Walk; windup=Idle; attack=Slash; jump=Jump; roar=Turn around unsheath sword; "
                 "hurt=Damaged; down=Damaged; die=Die; rest=Land on feet", "radius": 26, "height": 80,
        "cards": [dict(SLASH, damage=16), LEAP, card("breath", element="fire", damage=8, range=150, hold=25, far=220)],
        "creature": {"health": 12, "speed": 4, "move": "circle", "pause": 26}},
    "gerudo_thief": {
        "name": "Gerudo Thief", "group": "both", "model": "oot:geldb/gGerudoRedSkel", "voice": "thief",
        "poses": "stand=Stand; walk=Walk; windup=Block; attack=Slash; jump=Jump; roar=Neutral; hurt=Damage; "
                 "down=Defeat; die=Defeat; rest=Neutral", "radius": 20, "height": 70,
        "tough": {"armour": "front"},
        "cards": [SLASH, card("spin", damage=16, speed=5, range=45, hold=26, windup=18, recovery=34,
                              attack_anim="Spin attack", far=180)],
        "creature": {"health": 10, "speed": 4, "move": "circle", "pause": 26}},
    "gerudo_guard": {
        "name": "Gerudo guard", "group": "creature", "model": "oot:gla/gObjectGlaSkel", "voice": "thief", "size": 1.2,
        "poses": "stand=Idle; walk=Walk; windup=Recover from attack; attack=Attack; jump=Run; roar=Run; hurt=Kneel; "
                 "down=Faint; die=Faint; rest=Idle", "radius": 16, "height": 56,
        "cards": [SLASH, card("charge", damage=8, speed=9, range=300, attack_anim="Run")],
        "creature": {"health": 4, "speed": 4, "idle": "wander", "roam": 240, "notice": 300, "catches": True}},
    "club_moblin": {
        "name": "Moblin with a club", "group": "both", "model": "oot:mb/gEnMbClubSkel", "voice": "giant",
        "poses": "stand=Stand still club up; walk=Walk; windup=Lift club; attack=Strike down; jump=Strike down; "
                 "hurt=Damaged from front; down=Kneeling; die=Fall on its back; rest=Stand still club down",
        "radius": 45, "height": 175,
        "cards": [card("swipe", damage=24, range=130, hold=12, windup=30, recovery=34, far=260),
                  card("slam", damage=24, speed=12, range=600, windup=30, recovery=40, near=200)],
        "creature": {"health": 12, "speed": 1.2, "steady": True, "notice": 700}},
    # -------------------------------------------------------------------------------------- Ocarina's creatures
    "spear_moblin": {
        "name": "Moblin with a spear", "group": "creature", "model": "oot:mb/gEnMbSpearSkel", "voice": "giant",
        "poses": "stand=Stand still; walk=Walk; windup=Prepare charge; attack=Charge; hurt=Damaged from front; "
                 "down=Damaged kneel; die=Fall on its back; rest=Slow down", "size": 0.6, "radius": 40, "height": 180,
        "cards": [card("charge", damage=16, speed=13, range=600, windup=18, recovery=30, attack_anim="Charge")],
        "creature": {"health": 6, "speed": 1.5, "idle": "wander"}},
    "gohma_larva": {
        "name": "Gohma Larva", "group": "creature", "model": "oot:gol/gObjectGolSkel", "voice": "spider",
        "poses": "stand=Stand; walk=Running; windup=Prepare jump; attack=Jump headbutt; jump=Jump headbutt; "
                 "hurt=Damaged; down=Dead twitching; die=Death; rest=Land from jump", "radius": 18, "height": 40,
        "cards": [card("slam", damage=8, speed=3, range=100, windup=14, recovery=26, far=220)],
        "creature": {"health": 2, "speed": 3}},
    "deku_baba": {
        "name": "Deku Baba", "group": "creature", "model": "oot:dekubaba/gDekubabaHeadSkel", "voice": "plant",
        "poses": "stand=Dekubaba idle; attack=Dekubaba chomp; windup=Dekubaba chomp", "size": 0.5,
        "radius": 40, "height": 80, "lift": 80, "dips": True,
        "cards": [card("swipe", damage=8, range=60, speed=0, hold=12, windup=12, recovery=34, far=130)],
        "creature": {"health": 2, "speed": 0, "move": "stay", "notice": 220}},
    "keese": {
        "name": "Keese", "group": "creature", "model": "oot:firefly/gKeeseSkel", "voice": "bat",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Fly; walk=Fly", "radius": 14, "height": 18, "lift": 45, "bobs": True,
        "cards": [card("charge", damage=8, speed=9, range=300, windup=10, recovery=14)],
        "creature": {"health": 1, "speed": 4, "move": "circle", "idle": "wander", "pause": 30}},
    "fire_keese": {
        "name": "Fire Keese", "group": "creature", "model": "oot:firefly/gKeeseSkel", "voice": "bat",
        "poses": "stand=Fly; walk=Fly", "radius": 14, "height": 18, "lift": 45, "bobs": True,
        "look": {"tint": [255, 90, 20], "wash": 0.5},
        "cards": [card("charge", element="fire", damage=8, speed=9, range=300, windup=10, recovery=14)],
        "creature": {"health": 1, "speed": 4, "move": "circle", "idle": "wander", "pause": 30}},
    "ice_keese": {
        "name": "Ice Keese", "group": "creature", "model": "oot:firefly/gKeeseSkel", "voice": "bat",
        "poses": "stand=Fly; walk=Fly", "radius": 14, "height": 18, "lift": 45, "bobs": True,
        "look": {"tint": [90, 180, 255], "wash": 0.5},
        "cards": [card("charge", element="ice", damage=8, speed=9, range=300, windup=10, recovery=14)],
        "creature": {"health": 1, "speed": 4, "move": "circle", "idle": "wander", "pause": 30}},
    "tektite": {
        "name": "Tektite", "group": "creature", "model": "oot:tite/object_tite_Skel_003A20", "voice": "tektite",
        "poses": "stand=Move 1; walk=Move 7; windup=Move 6; attack=Move 5; jump=Move 5; hurt=Move 6; rest=Move 1",
        "radius": 26, "height": 30, "cards": [dict(LEAP, range=100, speed=3)],
        "creature": {"health": 3, "speed": 3, "hops": True, "idle": "wander"}},
    "octorok": {
        "name": "Octorok", "group": "creature", "model": "oot:okuta/gOctorokSkel", "voice": "octorok",
        "poses": "stand=Float; windup=Appear; attack=Shoot; hurt=Hit; down=Hit; die=Die; rest=Float",
        "radius": 28, "height": 44, "cards": [SPIT],
        "creature": {"health": 1, "speed": 0, "move": "stay", "notice": 500, "idle": "buried"}},
    "mad_scrub": {
        "name": "Mad Scrub", "group": "creature", "model": "oot:dekunuts/gDekuNutsSkel", "voice": "scrub",
        "poses": "stand=Stand; walk=Run; windup=Up; attack=Spit; jump=Unburrow; hurt=Damage; down=Gasp; die=Die; "
                 "rest=Look around", "radius": 20, "height": 45, "cards": [SPIT],
        "creature": {"health": 1, "speed": 0, "move": "stay", "notice": 500, "idle": "buried"}},
    "deku_scrub": {
        "name": "Deku Scrub", "group": "creature", "model": "oot:hintnuts/gHintNutsSkel", "voice": "scrub",
        "poses": "stand=Stand; walk=Run; windup=Up; attack=Spit; jump=Unburrow; hurt=Freeze; down=Freeze; die=Freeze; "
                 "rest=Look around", "radius": 20, "height": 45, "cards": [dict(SPIT, count=3)],
        "creature": {"health": 2, "speed": 3.5, "move": "flee", "notice": 400, "idle": "buried"}},
    "wolfos": {
        "name": "Wolfos", "group": "creature", "model": "oot:wf/gWolfosGraySkel", "voice": "wolf",
        "poses": "stand=Idle; walk=Run; windup=Block; attack=Attack; jump=Backflip; roar=Howl; hurt=Damaged; "
                 "down=Damaged; die=Damaged; rest=Idle", "radius": 28, "height": 45, "cards": [SLASH],
        "creature": {"health": 6, "speed": 4, "move": "circle", "pause": 26}},
    "oot_white_wolfos": {
        "name": "White Wolfos (Ocarina's)", "group": "creature", "model": "oot:wf/gWolfosWhiteSkel", "voice": "wolf",
        "poses": "stand=Idle; walk=Run; windup=Block; attack=Attack; jump=Backflip; roar=Howl; hurt=Damaged; "
                 "down=Damaged; die=Damaged; rest=Idle", "radius": 28, "height": 45, "size": 1.3,
        "cards": [dict(SLASH, damage=16)],
        "creature": {"health": 10, "speed": 4.5, "move": "circle", "pause": 22}},
    "skulltula": {
        "name": "Skulltula", "group": "creature", "model": "oot:st/object_st_Skel_005298", "voice": "spider",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Move 1; walk=Move 1; windup=Move 2; attack=Move 3", "radius": 24, "height": 50,
        "lift": 20, "bobs": True, "tough": {"armour": "front"}, "cards": [BITE],
        "creature": {"health": 4, "speed": 0, "move": "stay", "notice": 180}},
    "oot_gold_skulltula": {
        "name": "Gold Skulltula (Ocarina's)", "group": "creature", "model": "oot:st/object_st_Skel_005298",
        "voice": "spider", "look": {"paints": [[0, 0, 0]], "tint": [255, 190, 30], "wash": 0.55},
        "poses": "stand=Move 1; walk=Move 1; windup=Move 2; attack=Move 3", "radius": 18, "height": 46, "lift": 36,
        "cards": [BITE], "creature": {"health": 2, "speed": 0, "move": "stay", "notice": 120}},
    "stalchild": {
        "name": "Stalchild", "group": "creature", "model": "oot:skb/gStalchildSkel", "voice": "little_bones",
        "poses": "stand=Walk; walk=Walk; windup=Uncurl; attack=Attack; jump=Uncurl; hurt=Damaged; down=Damaged; "
                 "die=Die; rest=Walk", "size": 1.6, "radius": 12, "height": 32, "cards": [BITE],
        "creature": {"health": 2, "speed": 2, "idle": "buried", "notice": 300}},
    "poe": {
        "name": "Poe", "group": "creature", "model": "oot:poh/gPoeSkel", "voice": "ghost",
        "poses": "stand=Float; walk=Float; windup=Appear; attack=Attack; jump=Disappear; hurt=Damaged; down=Damaged; "
                 "die=Damaged; rest=Flee", "radius": 24, "height": 60, "lift": 15, "bobs": True,
        "cards": [BITE, card("vanish", range=140, hold=24, count=1, windup=12, recovery=12)],
        "creature": {"health": 4, "speed": 2.5, "move": "circle", "idle": "wander"}},
    "big_poe": {
        "name": "Big Poe", "group": "creature", "model": "oot:po_field/gPoeFieldSkel", "voice": "ghost",
        "poses": "stand=Float; walk=Float; windup=Appear; attack=Attack; jump=Disappear; hurt=Damaged; down=Damaged; "
                 "die=Damaged; rest=Flee", "radius": 32, "height": 72, "lift": 15, "bobs": True,
        "cards": [BITE, card("breath", element="fire", damage=16, range=140, hold=24, far=200),
                  card("vanish", range=180, hold=24, count=1, windup=12, recovery=12)],
        "creature": {"health": 8, "speed": 3.5, "move": "circle", "idle": "wander"}},
    "poe_sister": {
        "name": "Poe Sister", "group": "both", "model": "oot:po_sisters/gPoeSistersSkel", "voice": "ghost",
        "poses": "stand=Sway; walk=Float; windup=Appear disappear; attack=Attack; jump=Appear disappear; "
                 "hurt=Damaged; down=Damaged; die=Meg cry; rest=Flee", "radius": 28, "height": 74, "lift": 15,
        "bobs": True, "cards": [card("spin", element="fire", damage=16, speed=7, range=30, hold=40),
                                card("vanish", range=180, hold=26, count=1)],
        "creature": {"health": 8, "speed": 3, "move": "circle"},
        "boss": {"health": 8, "phases": [
            phase(1.0, [card("vanish", range=200, hold=30, count=2, recovery=12),
                        card("spin", element="fire", damage=16, speed=8, range=30, hold=50, recovery=40),
                        card("volley", element="fire", damage=8, count=3, speed=11)],
                  speed=3.5, pause=22, move="circle")]}},
    "redead": {
        "name": "ReDead", "group": "creature", "model": "oot:rd/gRedeadSkel", "voice": "dead",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Idle; walk=Walk; windup=Idle; attack=Grab attack; roar=Stand up; hurt=Damage; down=Idle; "
                 "die=Death; rest=Grab end", "radius": 16, "height": 68, "tough": {"stuns": ["light", "fire"]},
        "cards": [card("grab", damage=16, speed=7, range=130, hold=60, grip=1, windup=22, recovery=40,
                       finish="crush", windup_anim="Look back", attack_anim="Grab attack", far=170)],
        "creature": {"health": 8, "speed": 0.8, "steady": True, "notice": 260}},
    "gibdo": {
        "name": "Gibdo", "group": "creature", "model": "oot:rd/gGibdoSkel", "voice": "dead",
        "look": {"paints": [[0, 0, 0]]},
        "poses": "stand=Idle; walk=Walk; windup=Idle; attack=Grab attack; roar=Stand up; hurt=Damage; down=Idle; "
                 "die=Death; rest=Grab end", "radius": 16, "height": 70, "tough": {"stuns": ["light", "fire"]},
        "cards": [card("grab", damage=16, speed=7, range=130, hold=60, grip=2, windup=22, recovery=40,
                       finish="crush", windup_anim="Look back", attack_anim="Grab attack", far=170)],
        "creature": {"health": 8, "speed": 1, "steady": True, "notice": 260}},
    "wallmaster": {
        "name": "Wallmaster", "group": "creature", "model": "oot:wallmaster/gWallmasterSkel", "voice": "hand",
        "poses": "stand=Wait; walk=Walk; windup=Hover; attack=Lunge; jump=Jump; hurt=Damage; down=Damage; die=Damage; "
                 "rest=Recover from damage", "size": 2.0, "radius": 11, "height": 22,
        "cards": [card("grab", damage=8, speed=11, range=250, hold=50, grip=1, windup=22, recovery=40)],
        "creature": {"health": 3, "speed": 2, "idle": "buried", "notice": 260}},
    "floormaster": {
        "name": "Floormaster", "group": "creature", "model": "oot:wallmaster/gWallmasterSkel", "voice": "hand",
        "poses": "stand=Wait; walk=Walk; windup=Floormaster tap finger; attack=Lunge; jump=Jump; hurt=Damage; "
                 "down=Damage; die=Damage; rest=Recover from damage", "size": 3.0, "radius": 11, "height": 22,
        "look": {"tint": [90, 60, 140], "wash": 0.35},
        "cards": [card("grab", damage=16, speed=13, range=300, hold=50, grip=2, windup=22, recovery=40), LEAP],
        "creature": {"health": 6, "speed": 2.5}},
    "armos": {
        "name": "Armos", "group": "creature", "model": "oot:am/gArmosSkel", "voice": "statue",
        "poses": "walk=Hop; attack=Hop; jump=Hop; hurt=Damaged; down=Ricochet; die=Damaged; stand=Ricochet",
        "radius": 24, "height": 72, "tough": {"hurts": ["bomb", "hookshot", "goron", "blade"]},
        "cards": [card("charge", damage=16, speed=9, range=200, attack_anim="Hop")],
        "creature": {"health": 4, "speed": 3, "hops": True, "notice": 90, "bursts": True}},
    "beamos": {
        "name": "Beamos", "group": "creature", "model": "oot:vm/gBeamosSkel", "voice": "machine",
        "poses": "stand=Beamos", "radius": 28, "height": 100, "tough": {"hurts": ["bomb", "goron"]},
        "cards": [card("beam", element="light", damage=16, range=10, hold=20, windup=24, recovery=40)],
        "creature": {"health": 1, "speed": 0, "move": "stay", "notice": 500, "bursts": True}},
    "bubble": {
        "name": "Bubble", "group": "creature", "model": "oot:Bb/object_Bb_Skel_001A30", "voice": "bubble",
        "poses": "stand=Move 1; walk=Move 1; windup=Move 2; attack=Move 2; hurt=Move 3; down=Move 3", "radius": 17,
        "height": 32, "lift": 35, "bobs": True, "tough": {"stuns": ["hookshot", "nut"]},
        "cards": [card("charge", element="fire", damage=8, speed=8, range=300, windup=14, recovery=24)],
        "creature": {"health": 3, "speed": 2.5, "idle": "wander"}},
    "leever": {
        "name": "Leever", "group": "creature", "model": "oot:reeba/object_reeba_Skel_001EE8", "voice": "leever",
        "poses": "stand=Move 1; walk=Move 1", "radius": 22, "height": 40,
        "cards": [card("spin", damage=8, speed=6, range=10, hold=50, windup=10, recovery=26)],
        "creature": {"health": 3, "speed": 3.5, "idle": "buried", "notice": 320}},
    "peahat": {
        "name": "Peahat", "group": "creature", "model": "oot:peehat/gPeehatSkel", "voice": "bird",
        "poses": "stand=Landing; walk=Flying; windup=Rising; attack=Flying; hurt=Recoil; down=Recoil; die=Recoil; "
                 "rest=Landing", "size": 2.5, "radius": 40, "height": 40, "lift": 25, "dips": True,
        "tough": {"armour": "opening", "stuns": ["hookshot", "bomb"]},
        "cards": [card("charge", damage=16, speed=9, range=600, windup=20, recovery=50, attack_anim="Flying"),
                  card("summon", creature="keese", count=2, range=120)],
        "creature": {"health": 8, "speed": 3, "steady": True, "notice": 500}},
    "guay": {
        "name": "Guay", "group": "creature", "model": "oot:crow/gGuaySkel", "voice": "bird",
        "poses": "stand=Fly; walk=Fly", "radius": 16, "height": 24, "lift": 60, "bobs": True,
        "cards": [card("charge", damage=8, speed=10, range=400, windup=12, recovery=18)],
        "creature": {"health": 1, "speed": 4, "move": "circle", "idle": "wander"}},
    "bari": {
        "name": "Bari", "group": "creature", "model": "oot:vali/gBariSkel", "voice": "jelly",
        "poses": "stand=Idle; walk=Idle; windup=Agitated; attack=Attack; hurt=Damaged; down=Damaged; die=Damaged; "
                 "rest=Recover", "size": 1.5, "radius": 22, "height": 50, "lift": 50, "bobs": True,
        "cards": [card("spin", element="shock", damage=16, speed=2, range=20, hold=50, windup=18, recovery=40)],
        "creature": {"health": 4, "speed": 1.5}},
    "biri": {
        "name": "Biri", "group": "creature", "model": "oot:bl/gBiriSkel", "voice": "jelly",
        "poses": "stand=Main; walk=Main; windup=Electrify; attack=Electrify; die=Ascend away", "size": 1.5,
        "radius": 12, "height": 34, "lift": 25, "bobs": True,
        "cards": [card("spin", element="shock", damage=8, speed=2, range=12, hold=40, windup=12, recovery=40)],
        "creature": {"health": 1, "speed": 1.2, "idle": "wander"}},
    "torch_slug": {
        "name": "Torch Slug", "group": "creature", "model": "oot:bw/gTorchSlugSkel", "voice": "bubble",
        "poses": "stand=Wave; walk=Wave; windup=Raise; attack=Flail; jump=Flail; hurt=Flail; down=Flail; die=Flail",
        "radius": 24, "height": 20,
        "cards": [card("breath", element="fire", damage=8, range=100, hold=24, windup=16, recovery=30, far=160)],
        "creature": {"health": 3, "speed": 1.5, "idle": "wander"}},
    "dodongo": {
        "name": "Dodongo", "group": "creature", "model": "oot:dodongo/gDodongoSkel", "voice": "dodongo",
        "poses": "stand=Wait; walk=Walk; windup=Lower tail; attack=Sweep tail right; hurt=Damage; down=Twitch; "
                 "die=Die; rest=After breathe fire", "size": 1.5, "radius": 38, "height": 42,
        "tough": {"stuns": ["bomb"]},
        "cards": [card("breath", element="fire", damage=16, range=150, hold=40, windup=20, recovery=40, far=240,
                       attack_anim="Breathe fire"),
                  card("spin", damage=16, speed=0, range=45, hold=24, windup=14, recovery=30, far=140)],
        "creature": {"health": 8, "speed": 1.2, "steady": True, "idle": "wander", "bursts": True}},
    "baby_dodongo": {
        "name": "Baby Dodongo", "group": "creature", "model": "oot:dodojr/object_dodojr_Skel_0020E0",
        "voice": "dodongo", "poses": "stand=Move 5; walk=Move 5; windup=Move 4; attack=Move 4; jump=Move 4; "
                                     "hurt=Move 2; down=Move 2; die=Move 3", "radius": 18, "height": 22,
        "cards": [card("slam", damage=8, speed=3, range=100, windup=12, recovery=30, far=180)],
        "creature": {"health": 1, "speed": 2.5, "idle": "buried", "notice": 240, "bursts": True}},
    "shell_blade": {
        "name": "Shell Blade", "group": "creature", "model": "oot:sb/object_sb_Skel_002BF0", "voice": "octorok",
        "poses": "stand=Move 2; walk=Move 3; windup=Move 1; attack=Move 4; jump=Move 3; rest=Move 5; hurt=Move 5",
        "radius": 26, "height": 26, "tough": {"armour": "opening", "stuns": ["hookshot"]},
        "cards": [card("charge", damage=16, speed=13, range=350, windup=16, recovery=50, attack_anim="Move 4")],
        "creature": {"health": 2, "speed": 2, "hops": True}},
    "stinger": {
        "name": "Stinger", "group": "creature", "model": "oot:ei/gStingerSkel", "voice": "octorok",
        "poses": "stand=Idle; walk=Idle; windup=Pop out; attack=Dive; jump=Backflip; hurt=Hit; down=Hit; die=Hit",
        "radius": 22, "height": 16, "lift": 40, "bobs": True,
        "cards": [card("charge", element="shock", damage=8, speed=8, range=350, windup=16, recovery=26)],
        "creature": {"health": 2, "speed": 2.5, "idle": "buried"}},
    "anubis": {
        "name": "Anubis", "group": "creature", "model": "oot:anubice/gAnubiceSkel", "voice": "statue",
        "poses": "stand=Idle; walk=Idle; windup=Laughing; attack=Attacking; jump=Attacking; roar=Stand up; "
                 "hurt=Fall down; down=Fall down; die=Fall down", "radius": 18, "height": 92, "lift": 8, "bobs": True,
        "tough": {"hurts": ["fire", "bomb"]},
        "cards": [card("breath", element="fire", damage=16, range=260, hold=34, windup=24, recovery=30)],
        "creature": {"health": 2, "speed": 2, "move": "keep"}},
    "skull_kid": {
        "name": "Skull Kid (Ocarina's)", "group": "creature", "model": "oot:skj/gSkullKidSkel", "voice": "scrub",
        "poses": "stand=Wait; walk=Walk to player; windup=Fighting stance; attack=Shoot needle; jump=Backflip; "
                 "roar=Play flute; hurt=Hit; down=Hit; die=Die; rest=Land", "size": 1.3, "radius": 16, "height": 45,
        "cards": [dict(SPIT, count=3), card("vanish", range=200, hold=20, count=1, windup=10, recovery=10)],
        "creature": {"health": 6, "speed": 3, "move": "keep"}},
    "like_like": {
        "name": "Like Like (a creature of the maker's)", "group": "creature", "model": "rr/gLikeLikeDL", "voice": None,
        "poses": "", "radius": 30, "height": 60,
        "cards": [card("grab", damage=16, speed=7, range=160, hold=70, grip=2, windup=20, recovery=40)],
        "creature": {"health": 6, "speed": 1.5, "steady": True}},
}
FIGHTERS["gerudo_thief"]["boss"] = {"health": 8, "phases": [
    phase(1.0, FIGHTERS["gerudo_thief"]["cards"] + [card("slam", damage=16, speed=7, range=160)],
          speed=4, pause=22, move="circle")]}
