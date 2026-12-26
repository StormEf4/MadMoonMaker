/*
 * File: z_boss_maker.c
 * Overlay: ovl_Boss_Maker
 * Description: Mod - the Zelda maker's boss: its look, health, phases, title, music, reward and its attacks (a deck of
 * cards) read from its record in the maker's pool (z_boss_maker.h; maker/README.md, "The boss")
 *
 * Started by tools/kit.py new-actor (--kind room_boss, --plain) from tools/templates/boss_room.c.in, and built on it: a
 * boss fought in a room (docs/boss-kit.md, "A fight in a room"), here a room of a maker project's scene. It waits in its
 * room; when Link walks in, its doors are sealed behind him (the project's shutters, locked to the room's clear, stay
 * shut until it's beaten), the room's clear is held off, its intro shows its title (the project's message, the game's
 * own title card of a message: ModBoss_ShowTitleText) and starts its theme (a song of the game's by its record), and it
 * fights within the room's own walls. Its attacks are its phase's cards, dealt in turn or shuffled (the kit's deck,
 * ModBossAttacks) and each played as a timeline (ModBossMove): a tell, the blow, an opening. Its phases begin at shares
 * of its health (the kit's lines). Beaten, it dies in its defeat's cutscene, the room is cleared the game's way (its
 * shutters open), its flag is set (what the project shows on it appears), and a heart container comes out if its record
 * asks. Each rule of the template's it keeps is commented with the commit that paid for it.
 *
 * A bad project never crashes the game: its record and cards are read once, at Init, and every number clamped to what
 * the runtime can do; no record, and it isn't there.
 */

#include "z_boss_maker.h"
#include "mod_boss.h"
#include "mod_actor.h"
#include "z_en_item00.h"
// The room kit (CLAUDE.md, "Code and memory": static functions compiled into its own overlay, what it doesn't call
// left out): its room, seal, clear, adds, rewards and the room's walls as its arena
#include "kit/mod_boss_room.inc.c"
#include "kit/mod_boss_claim.inc.c"
#include "kit/mod_boss_save.inc.c"
// Its title (a message), its theme, its defeat's end, the frame's room for effects (the say kit)
#include "kit/mod_boss_say.inc.c"
// Whether a point touches Link's body (ModBoss_PlayerTouches: the lobs kit's)
#include "kit/mod_boss_lobs.inc.c"
#include "kit/mod_boss_fight.inc.c"
#include "kit/mod_boss_parts.inc.c"
#include "kit/mod_boss_death.inc.c"
// Its body and its cards (the maker's fighting kit, which includes the boss kit's pieces they play)
#include "kit/maker_fight.inc.c"

// Both culling flags, always (a boss behind the camera would freeze mid-attack, z_actor.c:2734-2741). Hostile only in
// its fight
#define FLAGS (ACTOR_FLAG_UPDATE_CULLING_DISABLED | ACTOR_FLAG_DRAW_CULLING_DISABLED)

#define THIS ((BossMaker*)thisx)

void BossMaker_Init(Actor* thisx, PlayState* play);
void BossMaker_Destroy(Actor* thisx, PlayState* play);
void BossMaker_Update(Actor* thisx, PlayState* play);
void BossMaker_Draw(Actor* thisx, PlayState* play);

void BossMaker_Wait(BossMaker* this, PlayState* play);
void BossMaker_Intro(BossMaker* this, PlayState* play);
void BossMaker_Fight(BossMaker* this, PlayState* play);
void BossMaker_Beaten(BossMaker* this, PlayState* play);
void BossMaker_Reward(BossMaker* this, PlayState* play);

static void BossMaker_Won(BossMaker* this, PlayState* play);
static void BossMaker_RoomWon(BossMaker* this, PlayState* play);
static void BossMaker_Sealed(BossMaker* this, PlayState* play);

// ACTORCAT_BOSS: the game refuses an ENEMY in a room cleared this cycle, and a boss's death never clears its room by
// itself (ModBossRoom_Clear does, the game's way). Its object is GAMEPLAY_KEEP, always loaded (230e826): its body's
// is taken as its own once it's in (the maker's models), so one missing from the room never stops it
ActorProfile Boss_Maker_Profile = {
    /**/ ACTOR_BOSS_MAKER,
    /**/ ACTORCAT_BOSS,
    /**/ FLAGS,
    /**/ GAMEPLAY_KEEP,
    /**/ sizeof(BossMaker),
    /**/ BossMaker_Init,
    /**/ BossMaker_Destroy,
    /**/ BossMaker_Update,
    /**/ BossMaker_Draw,
};

#define BOSS_MAKER_REACH 1200.0f   // How far out the room's walls are looked for, from where it waits
#define BOSS_MAKER_INTRO_TITLE 20
#define BOSS_MAKER_INTRO_END 80
#define BOSS_MAKER_FREE_AFTER 30
#define BOSS_MAKER_FIRST_WAIT 40   // Frames into its fight before its first card
// Every boss fight holds the clock and continues at its start after a game over, and none locks the songs (the
// user's decision: f0eac26, f8d5c83)
#define BOSS_MAKER_FIGHT_FLAGS (MODBOSSFIGHT_HOLD_CLOCK | MODBOSSFIGHT_CONTINUE_HERE)

// The records' sizes, as makerkit writes them (maker/makerkit/parts/boss.py)
typedef char sBossMakerRecSize[(sizeof(ModMakerBossRec) == 0x40) ? 1 : -1];
typedef char sBossMakerPhaseCards[(BOSS_MAKER_PHASE_CARDS <= BOSS_MAKER_DECK_MAX) ? 1 : -1];
typedef char sBossMakerDeck[(BOSS_MAKER_DECK_MAX <= 16) ? 1 : -1]; // (The kit's dealt bits, a u16)

// Its body's touch between its cards, as data (the kit's ModBoss_Strike lands it the way the game would in Link's
// situation)
static ModBossHit sTouchHit = { 0x08, MODBOSS_REACT_HOP, 0, 8.0f, 0.0f, 0.0f, MODBOSS_GUARDFX_NONE };

// Its intro: the title and its theme at its moment, then the fight
#define BOSS_MAKER_EV_TITLE 1
static ModBossCue sIntroCues[] = {
    { BOSS_MAKER_INTRO_TITLE, MODBOSSCUE_EVENT, 0, BOSS_MAKER_EV_TITLE },
    { BOSS_MAKER_INTRO_TITLE, MODBOSSCUE_QUAKE, 15, 3 },
    { BOSS_MAKER_INTRO_END, MODBOSSCUE_END, 0, 0 },
};

static u8 sFlamePrim[3] = { 255, 220, 160 };
static u8 sFlameEnv[3] = { 200, 40, 0 };

/**
 * Its record and its phases' cards, read once and made safe: a phase past the first
 * whose line isn't below the one before (or a phase with no card) ends the phases there; a card's numbers within its
 * kind's; an add that isn't one of the game's actors (or whose object isn't one) is no card at all. False when it
 * can't fight at all (no record, no card)
 */
static s32 BossMaker_ReadRecord(BossMaker* this) {
    ModMakerBossRec* rec = &this->rec;
    ModMakerBossPhase* ph;
    s32 last = 101;
    s32 phases = 0;
    s32 base = 0;
    s32 i;
    s32 k;
    s32 n;

    if (!ModMaker_Record(MOD_MAKER_TABLE_BOSSES, this->actor.params, rec, sizeof(ModMakerBossRec))) {
        return false;
    }
    rec->scale = ModMakerFight_Clamp(rec->scale, 25, 400);
    rec->health = ModMakerFight_Clamp(rec->health, 1, 200);
    if ((rec->titleTextId != 0) && (rec->titleTextId < MOD_MAKER_TEXT_FIRST)) {
        rec->titleTextId = 0; // Only the project's own messages
    }
    // Its warp to one of the game's entrances (the maker's scenes are among them), or back
    if (((rec->warpTo >> 9) & 0x7F) >= ENTR_SCENE_MAX) {
        rec->warpTo = 0;
    }
    for (i = 0; (i < rec->phaseCount) && (i < BOSS_MAKER_PHASES); i++) {
        ph = &rec->phase[i];
        k = (i == 0) ? 100 : ph->from;
        if ((k >= last) || (k <= 0) || (ph->count == 0)) {
            break;
        }
        last = k;
        ph->from = k;
        ph->order = (ph->order == BOSS_MAKER_ORDER_RANDOM) ? BOSS_MAKER_ORDER_RANDOM : BOSS_MAKER_ORDER_TURN;
        ph->pause = ModMakerFight_Clamp(ph->pause, 10, 200);
        ph->speed = ModMakerFight_Clamp(ph->speed, 5, 80);
        ph->move = (ph->move <= MOD_STEER_FLEE) ? ph->move : MOD_STEER_CHASE;
        n = 0;
        for (k = 0; (k < ph->count) && (k < BOSS_MAKER_PHASE_CARDS); k++) {
            if (ModMakerFight_ReadCard(&this->cards[base + n], ph->firstCard + k)) {
                n++;
            }
        }
        if (n == 0) {
            break;
        }
        this->cardCount[i] = n;
        base += n;
        phases++;
    }
    rec->phaseCount = phases;
    return phases != 0;
}

void BossMaker_Init(Actor* thisx, PlayState* play) {
    BossMaker* this = THIS;
    s32 i;

    // No project, or no such record (or not one card it can play): it isn't there. Killed before anything's begun, so
    // its Destroy has nothing to end
    if (!BossMaker_ReadRecord(this)) {
        Actor_Kill(&this->actor);
        return;
    }
    // A passive Init: it runs inside Actor_Spawn, in stopped time too, and Destroy runs after an Init that kills itself.
    // Nothing global is begun here: no cutscene, theme, fight, seal or claim (03abc77, 7d534bc)
    this->size = this->rec.scale / 100.0f;
    ModMakerFight_Init(&this->f, play, &this->actor, this->rec.body, this->size, this->cards);
    this->f.tough = this->rec.tough;
    Actor_SetScale(&this->actor, MAKER_MODEL_UNIT * this->size);
    // The game draws the shadow at its scale times this: the template's 30 at 0.015 for a body 30 round, so the same
    // size round its feet at every body and scale
    ActorShape_Init(&this->actor.shape, 0.0f, ActorShadow_DrawCircle,
                    CLAMP_MAX(this->f.radius, 90.0f) * 0.015f / this->actor.scale.x);
    this->actor.gravity = -2.0f;
    this->actor.colChkInfo.damageTable = &gModBossDamageTable;
    ModBossParts_Init(&this->parts, play, &this->actor, 1);
    // Its health counts blows, whatever the sword (the second boss's rule: a project's numbers mean the same fight with
    // any), and its phases are lines of it, each from its share on
    ModBossHealth_Init(&this->hp, this->rec.health);
    this->hp.countHits = true;
    for (i = 1; i < this->rec.phaseCount; i++) {
        this->hp.phaseAt[i - 1] = CLAMP_MIN(this->rec.health * this->rec.phase[i].from / 100, 1);
    }
    ModBossCam_Init(&this->cs.cam);
    this->death.frames = 60;
    this->death.slowFrames = 16;
    this->death.blastEvery = 8;
    this->death.blastsEnd = 40;
    this->death.blastRadius = 30.0f * this->size;
    this->death.fade = 1.0f;
    // Its room: the one it was put in, and its doorways (the kit's)
    ModBossRoom_Init(&this->room, play, this->actor.room);
    // Beaten (its record's flag): only what's still owed is put out (its Reward). Else it waits, and the door's camera
    // is handed over to its intro as soon as Link is in, as the game's Big Slime does
    if (ModMaker_FlagGet(play, &this->rec.beaten)) {
        this->actionFunc = BossMaker_Reward;
        this->state = BOSS_MAKER_STATE_REWARD;
    } else {
        this->actionFunc = BossMaker_Wait;
        this->state = BOSS_MAKER_STATE_WAIT;
        this->room.cutDoorCamera = true;
    }
    // One of it at a time (the kit's)
    ModBoss_ClaimUnique(play, &this->actor);
}

void BossMaker_Destroy(Actor* thisx, PlayState* play) {
    BossMaker* this = THIS;

    // Killed at its Init: nothing was begun
    if (this->actionFunc == NULL) {
        return;
    }
    // Whatever it started ends here, and only what it started: each End is safe in stopped time and while the scene is
    // being taken down
    // Its hold on Link let go, its adds gone with it (a room change or a game over: none left unclaimed in a room its
    // fight no longer holds) and its models given back
    ModMakerFight_Destroy(&this->f, play, &this->actor);
    ModBossParts_Destroy(&this->parts, play);
    ModBossCs_End(&this->cs, play, &this->actor);
    ModBossFlash_Stop(&this->death.flash, play);
    if (this->musicStarted) {
        ModBoss_EndThemeAuto(play, this->rec.music);
    }
    ModBoss_RestoreMusic(play);
    ModBossFight_End(&this->fight, play, &this->actor, false);
    // Its seal: the doors let go, the exits and the room's clear given back (only what it changed)
    ModBossRoom_Destroy(&this->room, play);
}

// ---------------------------------------------------------------------------------------------------------------------
// Waiting, and the intro

/**
 * Waiting in its room. Link walking in (the kit's walk-in: well past the doorway, and a boss cutscene can start) seals
 * it, in the order a room fight needs: the seal (doors held shut, the room's clear held off) before anything dies, then
 * its intro
 */
void BossMaker_Wait(BossMaker* this, PlayState* play) {
    if (!this->room.entered || !ModMakerBody_Settled(&this->f.body)) {
        this->room.wasInside = false;
        return;
    }
    // Its own cutscene not while another boss's fight is on (353de84), and Link where a hold begins (e4fd13a)
    if (!ModBoss_ReadyLink(play) || !ModBoss_CanStartBossCutscene(play, &this->actor)) {
        this->room.wasInside = false; // Asked again next frame
        return;
    }
    // The doors shut behind him before anything else; a room with more doorways than the kit keeps can't be sealed,
    // and its fight goes on unsealed
    if (!ModBossRoom_Seal(&this->room, play, MODBOSS_SEAL_ALL) && !this->room.overflow) {
        this->room.wasInside = false;
        return;
    }
    // Begun on the frame it was checked (34a39a9, fee29fb); the camera says whether it started
    if (!ModBoss_BeginIntro(&this->cs, play, &this->actor)) {
        ModBossRoom_Unseal(&this->room, play);
        this->room.wasInside = false;
        return;
    }
    ModBossSave_Set(ACTOR_BOSS_MAKER, MODBOSS_KEEP_CYCLE, MODBOSS_SAVE_MET);
    ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_ROAR, 0, true);
    ModMakerFight_Cry(&this->actor, this->f.body.rec.cry, NA_SE_EN_LAST1_DEMO_BREAK);
    this->actionFunc = BossMaker_Intro;
    this->state = BOSS_MAKER_STATE_INTRO;
}

static void BossMaker_StartFight(BossMaker* this, PlayState* play);

// Its theme: a song of the game's (none past the game's songs)
static s32 BossMaker_HasTheme(BossMaker* this) {
    return (this->rec.music != NA_BGM_DISABLED) && (this->rec.music < NA_BGM_MAX);
}

void BossMaker_Intro(BossMaker* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    s32 t = ModBossCs_Tick(&this->cs, play);

    if (t == 0) {
        return;
    }
    // Its shots are the kit's rigs, placed from Link and the boss as they stand (6e2f4b1, 40007fe)
    if (t < BOSS_MAKER_INTRO_TITLE) {
        ModBossCam_TwoShot(&this->cs.cam, play, &player->actor, &this->actor, 0, 80.0f, 60.0f, 0.2f);
    } else {
        ModBossCam_Orbit(&this->cs.cam, &this->actor.world.pos, this->actor.shape.rot.y, 0x40,
                         200.0f + 100.0f * this->size, 60.0f * this->size, 50.0f * this->size, 0.1f);
    }
    switch (ModBossCs_Cues(&this->cs, play, &this->actor, sIntroCues, ARRAY_COUNT(sIntroCues))) {
        case BOSS_MAKER_EV_TITLE:
            // Its title, the project's message, as the game names a place (the say kit's: no texture of its own), and
            // its theme
            this->titleShown = ModBoss_ShowTitleText(play, this->rec.titleTextId);
            if (BossMaker_HasTheme(this)) {
                ModBoss_Reveal(play, NULL, this->rec.music);
                this->musicStarted = true;
            }
            break;

        case MODBOSSCS_DONE:
            ModBossCs_End(&this->cs, play, &this->actor);
            BossMaker_StartFight(this, play);
            break;
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// The fight

// The first card of phase `phase` in `cards`
static s32 BossMaker_PhaseBase(BossMaker* this, s32 phase) {
    s32 base = 0;
    s32 i;

    for (i = 0; i < phase; i++) {
        base += this->cardCount[i];
    }
    return base;
}

// Between its cards: moving as its phase says, or standing
static void BossMaker_Walk(BossMaker* this, PlayState* play) {
    ModMakerBossPhase* ph = &this->rec.phase[this->phaseSeen];

    ModSteer_Set(&this->f.steer, ph->move, ph->speed / 10.0f * CLAMP(this->size, 0.5f, 1.5f));
    this->f.steer.nearDist = (ph->move == MOD_STEER_CHASE) ? this->f.radius + 20.0f : 220.0f;
    this->f.steer.farDist = 380.0f;
    ModMakerBody_Pose(&this->f.body, play, (ph->move == MOD_STEER_STAND) ? MAKER_POSE_STAND : MAKER_POSE_WALK, 0,
                      true);
}

// The phase its cards are dealt from now (the kit's health lines passed), and its deck a fresh one
static void BossMaker_DealPhase(BossMaker* this, PlayState* play, s32 phase) {
    ModMakerBossPhase* ph;
    ModBossAttack* line;
    s32 base;
    s32 copies;
    s32 n = 0;
    s32 i;
    s32 k;

    phase = CLAMP_MAX(phase, this->rec.phaseCount - 1);
    ph = &this->rec.phase[phase];
    base = BossMaker_PhaseBase(this, phase);
    this->phaseSeen = phase;
    this->turn = 0;
    // Its cards as the kit's attack lines: each at its own distances, one at a time, dealt from a shuffled deck (each card its
    // weight's times in it: how often it comes up) or, in turn, the next alone (BossMaker_Choose)
    for (i = 0; i < this->cardCount[phase]; i++) {
        copies = (ph->order == BOSS_MAKER_ORDER_RANDOM) ? this->cards[base + i].weight : 1;
        for (k = 0; (k < copies) && (n < BOSS_MAKER_DECK_MAX); k++) {
            line = &this->lines[n++];
            line->id = base + i;
            line->weight = 1;
            line->phase = 0;
            line->flags = (ph->order == BOSS_MAKER_ORDER_RANDOM) ? MODBOSS_ATK_DECK : 0;
            line->minDist = this->cards[base + i].near;
            line->maxDist = this->cards[base + i].far;
            line->cooldown = 0;
        }
    }
    this->deckCount = n;
    ModBossAttacks_Init(&this->atk, ph->pause);
    BossMaker_Walk(this, play);
}

static void BossMaker_StartFight(BossMaker* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    f32 floorY;

    // Its continue point: where Link stands as it begins, on the ground (dry land: he walked in)
    this->fight.continuePos = player->actor.world.pos;
    floorY = ModBoss_GroundBelow(play, &player->actor.world.pos, 100.0f);
    if (floorY > BGCHECK_Y_MIN) {
        this->fight.continuePos.y = floorY;
    }
    this->fight.continueYaw = Math_Vec3f_Yaw(&player->actor.world.pos, &this->actor.world.pos);
    // What its record refuses, for its own fight only (the kit's rules: every line that can do it, a project's items
    // too; read as the fight begins)
    this->fight.rules.refuse = this->rec.refuse;
    if (!ModBossFight_Begin(&this->fight, play, &this->actor, BOSS_MAKER_FIGHT_FLAGS)) {
        // Another boss's fight began meanwhile: the doors let go, and it waits
        ModBossRoom_Unseal(&this->room, play);
        this->room.wasInside = false;
        this->actionFunc = BossMaker_Wait;
        this->state = BOSS_MAKER_STATE_WAIT;
        return;
    }
    // What lived in the room goes up in smoke, its clear held (by the seal) so their going opens nothing
    ModBoss_ClearEnemies(play, &this->actor.home.pos, BOSS_MAKER_REACH);
    // Its wall: the room's own walls, each way out stopped at the room's doorways (invisible: the walls show where it
    // is), holding Link however he moves
    ModBossArena_PlaceWalls(&this->arena, play, &this->actor.home.pos, BOSS_MAKER_REACH, &this->room);
    this->arena.on = true;
    ModBoss_SetRespawn(play, &this->fight.continuePos, this->fight.continueYaw);
    this->actor.flags |= ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE;
    this->f.steer.arena = &this->arena;
    ModMakerFight_Start(&this->f, play, BossMaker_PhaseBase(this, this->rec.phaseCount));
    BossMaker_DealPhase(this, play, 0);
    this->atk.wait = BOSS_MAKER_FIRST_WAIT;
    this->actionFunc = BossMaker_Fight;
    this->state = BOSS_MAKER_STATE_FIGHT;
}

/**
 * Its next card: from the kit's deck, shuffled, or the next in turn alone (the kit still says when: not while Link
 * can't be attacked). Its place in `cards`, or -1 for none now
 */
static s32 BossMaker_Choose(BossMaker* this, PlayState* play) {
    ModMakerBossPhase* ph = &this->rec.phase[this->phaseSeen];
    s32 count = this->cardCount[this->phaseSeen];
    s32 id;

    if (ph->order == BOSS_MAKER_ORDER_RANDOM) {
        return ModBossAttacks_Choose(&this->atk, play, &this->actor, this->lines, this->deckCount, 0, ph->pause);
    }
    id = ModBossAttacks_Choose(&this->atk, play, &this->actor, &this->lines[this->turn % count], 1, 0, ph->pause);
    if (id >= 0) {
        this->turn = (this->turn + 1) % count;
    }
    return id;
}

// Its cards: moving between them, the kit saying when the next is dealt, then the card's timeline
static void BossMaker_Cards(BossMaker* this, PlayState* play) {
    ModMakerFight* f = &this->f;
    s32 id;

    if (f->card >= 0) {
        if (!ModMakerFight_Card(f, play, &this->actor)) {
            BossMaker_Walk(this, play);
        }
        return;
    }
    ModSteer_Update(&f->steer, play, &this->actor, &f->target.pos);
    if (f->steer.mode != MOD_STEER_CHASE) {
        // (Round him, away or standing, it still faces him)
        Math_SmoothStepToS(&this->actor.shape.rot.y, this->actor.yawTowardsPlayer, 4, 0x800, 0x80);
    }
    if (!ModBossAttacks_Update(&this->atk, play)) {
        return;
    }
    id = BossMaker_Choose(this, play);
    if (id >= 0) {
        ModMakerFight_Play(f, play, &this->actor, id);
    }
}

/**
 * A phase's line crossed (the kit's): the card in play called off, and its next phase's cards dealt from a fresh deck,
 * after a roar
 */
static void BossMaker_NewPhase(BossMaker* this, PlayState* play) {
    ModMakerFight_Stop(&this->f, play, &this->actor);
    this->f.down = 0;
    this->phaseChanges++;
    BossMaker_DealPhase(this, play, this->hp.phase);
    ModBoss_Quake(&this->actor, play, 4, 20);
    Actor_PlaySfx(&this->actor, NA_SE_EN_LAST1_DEMO_BREAK);
    ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_ROAR, 0, false);
}

void BossMaker_Fight(BossMaker* this, PlayState* play) {
    ModBossHurt hurt;
    s32 wasDown = this->f.down > 0;
    s32 kind;
    s32 result;

    // Sealed in the sealing scroll: beaten at once (every boss handles it wherever it asks:
    // tools/check_seals.py). Out of its room (it can't be, sealed: a room it couldn't seal): the fight's lost, the doors
    // let go, and it waits
    result = ModBossFight_Update(&this->fight, play, &this->actor);
    if (result == MODBOSSFIGHT_SEALED) {
        BossMaker_Sealed(this, play);
        return;
    }
    if (result == MODBOSSFIGHT_LINK_LEFT) {
        ModMakerFight_CallOff(&this->f, play, &this->actor);
        ModBossMinions_KillAll(&this->f.minions, play, true);
        ModBossRoom_Unseal(&this->room, play);
        this->actor.flags &= ~ACTOR_FLAG_HOSTILE;
        ModBoss_FightLost(&this->fight, play, &this->actor, &this->arena, this->rec.music, &this->musicStarted);
        this->room.wasInside = false;
        this->actionFunc = BossMaker_Wait;
        this->state = BOSS_MAKER_STATE_WAIT;
        return;
    }
    if (!ModMakerFight_Update(&this->f, play, &this->actor, 0.0f)) {
        if (wasDown) {
            BossMaker_Walk(this, play); // Up again
        }
        BossMaker_Cards(this, play);
    }
    // Its body's touch, outside a card whose blow it is (and not while it's down or out of sight)
    kind = (this->f.card >= 0) ? this->f.cards[this->f.card].kind : MAKER_CARD_KINDS;
    if ((kind != MAKER_CARD_CHARGE) && (kind != MAKER_CARD_GRAB) && (kind != MAKER_CARD_SPIN) &&
        (this->f.down == 0) && !this->f.body.hidden &&
        ModBoss_PlayerTouches(play, &this->f.middle, this->f.steer.radius)) {
        ModBoss_Strike(play, &this->actor, &sTouchHit, &this->actor.world.pos, this->actor.yawTowardsPlayer);
    }
    // Blows on it (the kit reads what hit it)
    ModBossParts_Set(&this->parts, 0, &this->f.middle, CLAMP_MIN(this->f.radius, this->f.height * 0.5f) + 10.0f,
                     MODBOSS_PART_WEAK);
    // (Its health's lines met another way than a blow the kit read count as a blow's: the fight kit's)
    if ((ModBossParts_Update(&this->parts, play, &this->actor, &hurt,
                             (this->hp.invincible == 0) && !this->f.body.hidden) != MODBOSS_HURT_HIT) ||
        !ModMakerFight_Takes(&this->f, play, &this->actor, &hurt)) {
        result = ModBossHealth_Settle(&this->hp);
    } else {
        result = ModBossHurt_Take(&this->hp, NULL, play, &this->actor, &hurt);
        if (this->f.card < 0) {
            ModMakerBody_Pose(&this->f.body, play, (this->f.down > 0) ? MAKER_POSE_DOWN : MAKER_POSE_HURT, 0, false);
        }
        ModMakerFight_Cry(&this->actor, this->f.body.rec.cryHurt, NA_SE_EN_LAST1_DEMO_BREAK);
    }
    ModBoss_ShowHealth(&this->actor, this->hp.health, this->hp.max);
    if (result & MODHEALTH_PHASE) {
        BossMaker_NewPhase(this, play);
    }
    if (!(result & MODHEALTH_DEFEAT)) {
        return;
    }
    BossMaker_Won(this, play);
    ModBossCsGate_Init(&this->gate, 0, BOSS_MAKER_FREE_AFTER);
    this->actionFunc = BossMaker_Beaten;
    this->state = BOSS_MAKER_STATE_BEATEN;
}

/**
 * Won, by its last blow or sealed in the scroll: the fight handed back (the clock), beaten (its record's flag: what the
 * project shows on it appears), its adds gone in a puff
 */
static void BossMaker_Won(BossMaker* this, PlayState* play) {
    ModBossFight_End(&this->fight, play, &this->actor, true);
    ModMaker_FlagPut(play, &this->rec.beaten, true);
    ModBoss_HideHealth(&this->actor);
    ModBossMinions_KillAll(&this->f.minions, play, true);
    ModMakerFight_CallOff(&this->f, play, &this->actor);
    this->arena.on = false;
    this->actor.speed = 0.0f;
}

/**
 * Its room won: cleared the game's way (its shutters locked to the clear open), a few hearts where it fell, and its
 * rewards next (its defeat's end, or a seal's)
 */
static void BossMaker_RoomWon(BossMaker* this, PlayState* play) {
    ModBossRoom_Clear(&this->room, play, true);
    ModBoss_DropSpread(play, &this->actor.world.pos, ITEM00_RECOVERY_HEART, 3, 60.0f);
    this->room.cutDoorCamera = false;
    this->actionFunc = BossMaker_Reward;
    this->state = BOSS_MAKER_STATE_REWARD;
}

/**
 * Sealed in the sealing scroll (ModBossFight_Update's MODBOSSFIGHT_SEALED, once the seal's cutscene has let
 * Link go): beaten as its defeat leaves it, with nothing of its death shown: the fanfare, its room cleared, its rewards
 */
static void BossMaker_Sealed(BossMaker* this, PlayState* play) {
    BossMaker_Won(this, play);
    ModBoss_WinFanfare(play, this->rec.music, NA_BGM_CLEAR_EVENT);
    this->musicStarted = false;
    BossMaker_RoomWon(this, play);
}

/**
 * Beaten: its death in its defeat's cutscene, then the room cleared the game's way and its rewards
 */
void BossMaker_Beaten(BossMaker* this, PlayState* play) {
    Player* player = GET_PLAYER(play);
    s32 t;

    if (!MODBOSSCS_IS_ON(&this->cs) && !ModBoss_BeginDefeat(&this->cs, &this->gate, play, &this->actor, 0)) {
        return;
    }
    t = ModBossCs_Tick(&this->cs, play);
    if (t == 0) {
        return;
    }
    if (t == 1) {
        ModBossCam_OverShoulder(&this->cs.cam, &player->actor, &this->actor, 160.0f + 80.0f * this->size, -40.0f,
                                60.0f * this->size, 1.0f);
        ModBossDeath_Start(&this->death, play, &this->actor);
        ModMakerBody_Pose(&this->f.body, play, MAKER_POSE_DIE, 0, false);
        ModMakerFight_Cry(&this->actor, this->f.body.rec.cryDie, NA_SE_EN_LAST1_DEMO_BREAK);
    }
    if (ModBossDeath_Update(&this->death, play, &this->actor, &this->f.middle, 1) != MODBOSSDEATH_EV_DONE) {
        return;
    }
    // Its theme ends with the fanfare, and the cutscene with it, before the room's cleared: its doors opening hand the
    // music back (Audio_RestorePrevBgm), and their cutscene mustn't start under the boss's camera. The clear waits for
    // every cutscene to end by itself (the kit's)
    ModBoss_EndDefeat(&this->cs, play, &this->actor, BossMaker_HasTheme(this) ? this->rec.music : NA_BGM_DISABLED,
                      NA_BGM_CLEAR_EVENT);
    this->musicStarted = false;
    BossMaker_RoomWon(this, play);
}

/**
 * Its rewards, out on its first frame here: the heart container until its record's heart flag is set (set as Link
 * takes it, so a game over before then puts it out again), and the blue warp out if its record asks. It stays, unseen,
 * the heart's giver and the warp's keeper, until Link goes
 */
void BossMaker_Reward(BossMaker* this, PlayState* play) {
    Vec3f warp;

    if (!this->rewardsOut) {
        this->rewardsOut = true;
        this->actor.flags &= ~(ACTOR_FLAG_ATTENTION_ENABLED | ACTOR_FLAG_HOSTILE);
        if ((this->rec.heart.kind != MOD_FLAG_NONE) && !ModMaker_FlagGet(play, &this->rec.heart)) {
            ModBossReward_Heart(&this->reward, play, &this->actor, &this->actor.home.pos);
        }
        if (this->rec.warp) {
            ModBoss_Offset(&warp, &this->actor.home.pos, this->actor.home.rot.y, 150.0f, 0.0f, 0.0f);
            // Where its record says (an entrance), or back where Link came into the scene
            ModBossReward_Warp(&this->reward, play, &this->actor, &warp, MODBOSS_WARP_BACK, this->rec.warpTo);
        }
    }
    if (ModBossReward_Update(&this->reward, play, &this->actor) & MODBOSS_REWARD_HEART_TAKEN) {
        ModMaker_FlagPut(play, &this->rec.heart, true);
    }
}

// ---------------------------------------------------------------------------------------------------------------------

void BossMaker_Update(Actor* thisx, PlayState* play) {
    BossMaker* this = THIS;

    // Everything it does runs from here, so a time stop freezes it all (7d534bc; da47a91). Its room first: where Link
    // is, the walk-in, its doors kept shut, and a clear waiting for a cutscene to end
    this->timer++;
    ModBossRoom_Update(&this->room, play, &this->actor);
    ModBossHealth_Update(&this->hp);
    this->actionFunc(this, play);
    if (this->actor.update == NULL) {
        return;
    }
    if (MODBOSSCS_IS_ON(&this->cs)) {
        ModBossCam_Update(&this->cs.cam, play);
    }
    ModBossArena_Update(&this->arena, play, &this->actor);
    if (this->actionFunc == BossMaker_Reward) {
        return; // Unseen, where its rewards are: it doesn't move
    }
    Actor_MoveWithGravity(&this->actor);
    Actor_UpdateBgCheckInfo(play, &this->actor, 30.0f, this->f.steer.radius, this->f.height,
                            UPDBGCHECKINFO_FLAG_1 | UPDBGCHECKINFO_FLAG_4);
    if (this->actionFunc == BossMaker_Fight) {
        ModBossArena_KeepInside(&this->arena, &this->actor.world.pos, this->f.steer.radius);
    }
    // Its body, its poses' frames on from here, so a time stop freezes them
    ModMakerFight_Move(&this->f, play, &this->actor);
}

void BossMaker_Draw(Actor* thisx, PlayState* play) {
    BossMaker* this = THIS;

    // Only drawing here (da47a91). Its sealed doorways, a curtain of flames each (the kit's)
    ModBossRoom_Draw(&this->room, play, sFlamePrim, sFlameEnv);
    if (this->actionFunc != BossMaker_Reward) {
        // Its body where it stands, shrinking away as it dies (its death's fade: 1 until then), and what it's put out
        ModMakerFight_Draw(&this->f, play, &this->actor, this->death.fade);
    }
    // The heart container, last (it binds its own object)
    ModBossReward_Draw(&this->reward, play, &this->actor);
}
