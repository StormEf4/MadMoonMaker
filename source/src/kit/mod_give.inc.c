/*
 * File: mod_give.inc.c
 * Description: Mod - one of the mod's items held up as it's given (src/mod_give.h)
 *
 * An overlay kit: static functions an actor that gives includes once, after its own header and before the conversation
 * kit (`#include "kit/mod_give.inc.c"`, then `#include "kit/mod_talk.inc.c"`), so they're compiled into its overlay and
 * loaded only while it lives (two overlays never define one symbol: every overlay is linked into the same ELF). The
 * code segment has none of it (docs/how-it-works.md, "Memory"). The conversation and minigame kits see it's there
 * (MODGIVE_KIT) and hold up the mod's items they give through it.
 *
 * The hold-up is the mod's own, as its hand-written ones were (the gathering, the third boss's head): Link held
 * (ModHold, a cutscene's kind: a time stop ends as it starts, as for any cutscene), the item given at once, his raise
 * played on the hold's first frame (ModBoss_PlayerAct, which needs Player to have taken the hold), the game's get-item
 * fanfare, then its box, and Link let go only once that's closed.
 */

#ifndef MOD_GIVE_INC_C
#define MOD_GIVE_INC_C
#define MODGIVE_KIT

#include "global.h"
#include "mod_give.h"
#include "mod_item.h"
#include "mod_link.h"
#include "mod_hold.h"
#include "mod_event.h"
#include "mod_boss_link.h"
#include "mod_boss_cam.h"
#include "mod_boss_show.h"
#include "mod_music.h"
#include "mod_input.h"
#include "kit/mod_link_act.inc.c"
#include "z64draw.h"
#include "assets/objects/gameplay_keep/gameplay_keep.h"

// What Link must be free of to be held up (else the item's given at once): a cutscene, Epona, a wheel, and on his feet
// on the ground (the raise is a standing animation: the water and the air have their own)
#define MODGIVE_NEEDS (MOD_LINK_NO_CUTSCENE | MOD_LINK_NOT_EPONA | MOD_LINK_NOT_DRIVING | MOD_LINK_ON_GROUND)
// Frames the hold's first frame is waited for before he raises it without his animation
#define MODGIVE_HOLD_FRAMES 10
// Frames of the raise before its box (his arms up: the game's own get-item opens its text as the raise ends)
#define MODGIVE_RAISE_FRAMES 20
// Frames into the raise before the icon shows (his hands up), and how far over his head it stands
#define MODGIVE_SHOW_FRAMES 6
#define MODGIVE_ICON_LIFT 12.0f

// One of the mod's items: its icon (32x32 RGBA32), 16 units across, standing at its place, turned to the camera
static Vtx sModGiveIconVtx[] = {
    VTX(-8, 0, 0, 0, 1024, 255, 255, 255, 255),
    VTX(8, 0, 0, 1024, 1024, 255, 255, 255, 255),
    VTX(8, 16, 0, 1024, 0, 255, 255, 255, 255),
    VTX(-8, 16, 0, 0, 0, 255, 255, 255, 255),
};

static Gfx sModGiveIconDL[] = {
    gsSPVertex(sModGiveIconVtx, 4, 0),
    gsSP2Triangles(0, 1, 2, 0, 0, 2, 3, 0),
    gsSPEndDisplayList(),
};

/**
 * One of the mod's items' icon, read from the ROM by the item registry for this frame, `size` units across (16:
 * ModGive_DrawIcon's), its bottom middle at `pos`, turned to the camera and rocked `roll` about its middle in the
 * camera's plane. The registry keeps up to MOD_ITEM_ICONS in RAM for every caller together (ModItem_Icon), a block of
 * the actors' heap each while it's drawn, so with more of the mod's items in view, or no room in the heap beside its
 * margin, or one just shown, one can have none this frame: it's left off until it can. Several of one item in a frame
 * (the gathering's faces over its followers) share one
 */
static void ModGive_DrawIconEx(PlayState* play, s32 item, Vec3f* pos, f32 size, s16 roll) {
    TexturePtr icon = ModItem_Icon(play->state.gfxCtx, item);

    if (icon == NULL) {
        return;
    }
    OPEN_DISPS(play->state.gfxCtx);

    Gfx_SetupDL25_Xlu(play->state.gfxCtx);
    gDPSetRenderMode(POLY_XLU_DISP++, G_RM_PASS, G_RM_AA_ZB_XLU_SURF2);
    gSPClearGeometryMode(POLY_XLU_DISP++, G_FOG | G_CULL_BACK | G_LIGHTING);
    gDPSetCombineLERP(POLY_XLU_DISP++, TEXEL0, 0, PRIMITIVE, 0, TEXEL0, 0, PRIMITIVE, 0, 0, 0, 0, COMBINED, 0, 0, 0,
                      COMBINED);
    gDPSetPrimColor(POLY_XLU_DISP++, 0, 0, 255, 255, 255, 255);
    gDPLoadTextureBlock(POLY_XLU_DISP++, icon, G_IM_FMT_RGBA, G_IM_SIZ_32b, 32, 32, 0,
                        G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMIRROR | G_TX_CLAMP, G_TX_NOMASK, G_TX_NOMASK, G_TX_NOLOD,
                        G_TX_NOLOD);
    Matrix_Translate(pos->x, pos->y, pos->z, MTXMODE_NEW);
    Matrix_ReplaceRotation(&play->billboardMtxF);
    if (size != 16.0f) {
        Matrix_Scale(size / 16.0f, size / 16.0f, size / 16.0f, MTXMODE_APPLY);
    }
    if (roll != 0) {
        Matrix_Translate(0.0f, 8.0f, 0.0f, MTXMODE_APPLY);
        Matrix_RotateZS(roll, MTXMODE_APPLY);
        Matrix_Translate(0.0f, -8.0f, 0.0f, MTXMODE_APPLY);
    }
    MATRIX_FINALIZE_AND_LOAD(POLY_XLU_DISP++, play->state.gfxCtx);
    gSPDisplayList(POLY_XLU_DISP++, sModGiveIconDL);

    CLOSE_DISPS(play->state.gfxCtx);
}

/**
 * One of the mod's items' icon, 16 units across, standing at `pos` and turned to the camera (ModGive_DrawIconEx)
 */
static void ModGive_DrawIcon(PlayState* play, s32 item, Vec3f* pos) {
    ModGive_DrawIconEx(play, item, pos, 16.0f, 0);
}

/**
 * The giver's cutscene director, if its hold-up is part of a cutscene on one (MODGIVE_DIRECTOR: `cam` is that
 * director's camera, its first member), or NULL
 */
static ModBossCs* ModGive_Director(ModGive* give) {
    return ((give->flags & MODGIVE_DIRECTOR) && (give->cam != NULL)) ? (ModBossCs*)give->cam : NULL;
}

// Its hold-up begun, Link held: the item given before he's let go, whatever comes of it (CLAUDE.md)
static void ModGive_Start(ModGive* give, PlayState* play, u8 item, u16 text) {
    ModItem_Give(play, item);
    give->item = item;
    give->text = text;
    give->timer = 0;
    give->stage = MODGIVE_STAGE_HOLD;
}

// Link let go, as he was held for it (the caller's own hold is the caller's)
static void ModGive_Release(ModGive* give, PlayState* play, Actor* actor) {
    if (give->hold == MODGIVE_HOLD_CAMERA) {
        if (give->cam != NULL) {
            ModBossCam_End(give->cam, play, actor);
        }
    } else if (give->hold == MODGIVE_HOLD_KIT) {
        // Its own hold only (ModHold_End is safe when it doesn't hold him)
        ModHold_End(play, actor);
    }
    give->stage = MODGIVE_STAGE_NONE;
}

UNUSED static s32 ModGive_Begin(ModGive* give, PlayState* play, Actor* actor, u8 item, u16 text) {
    give->stage = MODGIVE_STAGE_NONE;
    give->hold = MODGIVE_HOLD_KIT;
    // Out of the item pool (the player's choice on the patcher's page): nothing given, nothing held up, done
    if (!ModItem_InPool(item)) {
        return false;
    }
    if (ModLink_CanAct(play, MODGIVE_NEEDS) && ModEvent_CanStartCutscene(play)) {
        // Its camera's two-shot if it has one and a camera's free (the camera holds Link), else the kit's hold
        if ((give->flags & MODGIVE_CAMERA) && (give->cam != NULL) && ModBossCam_Start(give->cam, play, actor)) {
            give->hold = MODGIVE_HOLD_CAMERA;
            ModGive_Start(give, play, item, text);
            return true;
        }
        if (ModHold_Begin(play, actor, MOD_HOLD_CUTSCENE)) {
            ModGive_Start(give, play, item, text);
            return true;
        }
    }
    // Not where he can be held up: given at once, as before
    ModItem_Give(play, item);
    ModMusic_Fanfare(NA_BGM_GET_SMALL_ITEM);
    return false;
}

UNUSED static s32 ModGive_BeginHeld(ModGive* give, PlayState* play, Actor* actor, u8 item, u16 text) {
    give->hold = MODGIVE_HOLD_CALLER;
    give->stage = MODGIVE_STAGE_NONE;
    // Out of the item pool: nothing given or held up (Update says it's done at once: the caller lets him go)
    if (ModItem_InPool(item)) {
        ModGive_Start(give, play, item, text);
    }
    return true;
}

UNUSED static s32 ModGive_Update(ModGive* give, PlayState* play, Actor* actor) {
    if (give->stage == MODGIVE_STAGE_NONE) {
        return true;
    }
    if (give->timer < 0x7FFF) {
        give->timer++;
    }
    if (give->hold == MODGIVE_HOLD_CAMERA) {
        // Its two-shot of Link and the giver, whichever side has room (twice as far back and higher for a big one)
        ModBossCam_TwoShot(give->cam, play, &GET_PLAYER(play)->actor, actor, 0,
                           (give->flags & MODGIVE_CAMERA_WIDE) ? 80.0f : 40.0f,
                           (give->flags & MODGIVE_CAMERA_WIDE) ? 70.0f : 45.0f, 0.15f);
        ModBossCam_Update(give->cam, play);
    }
    switch (give->stage) {
        case MODGIVE_STAGE_HOLD:
            // His raise once Player has taken the hold (its first frame), or without it if he never does
            if (ModBoss_PlayerAct(play,
                                  ((give->flags & MODGIVE_FORM_POSE) &&
                                   (GET_PLAYER(play)->transformation == PLAYER_FORM_DEKU))
                                      ? (void*)&gPlayerAnim_pn_getB
                                      : (void*)&gPlayerAnim_link_demo_get_itemB,
                                  false) ||
                (give->timer > MODGIVE_HOLD_FRAMES)) {
                ModMusic_Fanfare(NA_BGM_GET_ITEM | 0x900);
                if (give->title != NULL) {
                    // (Silent: the fanfare plays)
                    ModBoss_ShowTitleEx(play, give->title, 128, (give->flags & MODGIVE_TITLE_TALL) ? 64 : 40, 160, 180,
                                        true);
                }
                give->stage = MODGIVE_STAGE_RAISE;
                give->timer = 0;
            }
            break;

        case MODGIVE_STAGE_RAISE:
            if (give->timer < MODGIVE_RAISE_FRAMES) {
                break;
            }
            if (give->text != 0) {
                if (ModGive_Director(give) != NULL) {
                    // The box the giver's cutscene waits for: its director's clock holds while it's up
                    ModBossCs_Say(ModGive_Director(give), play, give->text, NULL);
                } else {
                    Message_StartTextbox(play, give->text, NULL);
                }
                give->stage = MODGIVE_STAGE_BOX;
                give->timer = 0;
                break;
            }
            ModGive_Release(give, play, actor);
            return true;

        default:
            // Its box, until it's closed (as its director sees it, when it has one)
            if (((ModGive_Director(give) != NULL) ? ModBoss_TextHolds(play, &ModGive_Director(give)->textWaiting)
                                                  : (Message_GetState(&play->msgCtx) != TEXT_STATE_NONE)) &&
                (give->timer < 0x7FFF)) {
                break;
            }
            ModGive_Release(give, play, actor);
            return true;
    }
    return false;
}

UNUSED static f32 ModGive_Lift(ModGive* give) {
    if (give->stage == MODGIVE_STAGE_BOX) {
        return 1.0f;
    }
    if ((give->stage != MODGIVE_STAGE_RAISE) || (give->timer < MODGIVE_SHOW_FRAMES)) {
        return 0.0f;
    }
    return CLAMP_MAX((f32)(give->timer - MODGIVE_SHOW_FRAMES) / (MODGIVE_RAISE_FRAMES - MODGIVE_SHOW_FRAMES), 1.0f);
}

UNUSED static void ModGive_HandsPos(PlayState* play, Vec3f* pos) {
    // Over his head, where his raised hands hold it
    *pos = GET_PLAYER(play)->bodyPartsPos[PLAYER_BODYPART_HEAD];
    pos->y += MODGIVE_ICON_LIFT;
}

UNUSED static void ModGive_Draw(ModGive* give, PlayState* play) {
    Vec3f pos;

    if ((give->flags & MODGIVE_OWN_LOOK) || (ModGive_Lift(give) <= 0.0f)) {
        return;
    }
    ModGive_HandsPos(play, &pos);
    ModGive_DrawIcon(play, give->item, &pos);
}

UNUSED static void ModGive_End(ModGive* give, PlayState* play, Actor* actor) {
    if (give->stage != MODGIVE_STAGE_NONE) {
        ModGive_Release(give, play, actor);
    }
    // (Its own hold whatever its stage: ModHold_End is safe when it doesn't hold him)
    if (give->hold == MODGIVE_HOLD_KIT) {
        ModHold_End(play, actor);
    }
}

// ---------------------------------------------------------------------------------------------------------------------
// A chest of the mod's (ModChestMod, mod_give.h)

#define MODCHEST_RANGE 75.0f     // Link this near, in front (within MODCHEST_ANGLE of its front), opens it with A
#define MODCHEST_ANGLE 0x2800
#define MODCHEST_STAND 62.0f     // Where Link stands to open it, out from its middle
#define MODCHEST_LID_START 14    // Frames into its opening: the lid lifts, the chest's fanfare
#define MODCHEST_RISE_START 26   // What's in it rises, in a light
#define MODCHEST_RISE_END 56
#define MODCHEST_HOLD_UP 62      // He holds it up (ModGive)
#define MODCHEST_RISE 50.0f      // How far up out of it it rises

UNUSED static void ModReward_ChestModInit(ModChestMod* chest, u8 item, u16 text, struct ModBossCam* cam, s32 opened) {
    chest->item = item;
    chest->text = text;
    chest->cam = cam;
    // (Its box through the chest's director with MODGIVE_DIRECTOR, set on chest->give.flags)
    chest->give.cam = cam;
    chest->timer = 0;
    chest->state = opened ? MODCHEST_EMPTY : MODCHEST_SHUT;
    chest->lid = opened ? MODCHEST_LID_OPEN : 0;
}

UNUSED static f32 ModReward_ChestModRise(ModChestMod* chest) {
    if ((chest->state != MODCHEST_OPEN) || (chest->timer <= MODCHEST_RISE_START)) {
        return 0.0f;
    }
    return CLAMP_MAX((f32)(chest->timer - MODCHEST_RISE_START) / (MODCHEST_RISE_END - MODCHEST_RISE_START), 1.0f);
}

// The chest's shot, from its front `yaw` turned and `dist` out, `height` up, looking `atHeight` over `at`
static void ModChestMod_Shot(ModChestMod* chest, Actor* actor, Vec3f* at, s16 turn, f32 dist, f32 height,
                             f32 atHeight, f32 speed) {
    Vec3f eye;
    Vec3f look;

    if (chest->cam == NULL) {
        return;
    }
    ModBoss_Offset(&eye, at, actor->shape.rot.y + turn, dist, 0.0f, height);
    ModBoss_Offset(&look, at, 0, 0.0f, 0.0f, atHeight);
    ModBossCam_Set(chest->cam, &eye, &look, speed);
}

/**
 * Link held for its opening: its camera's (its director's with MODGIVE_DIRECTOR, ModBossCs_Begin), else the kit's hold
 * (the game's camera). False changes nothing
 */
static s32 ModChestMod_Hold(ModChestMod* chest, PlayState* play, Actor* actor) {
    if (chest->cam == NULL) {
        return ModHold_Begin(play, actor, MOD_HOLD_CUTSCENE);
    }
    if (ModGive_Director(&chest->give) != NULL) {
        return ModBossCs_Begin(ModGive_Director(&chest->give), play, actor, 0);
    }
    return ModBossCam_Start(chest->cam, play, actor);
}

// Link let go as the chest held him (its camera, its director's, or the kit's hold)
static void ModChestMod_Release(ModChestMod* chest, PlayState* play, Actor* actor) {
    if (ModGive_Director(&chest->give) != NULL) {
        // (A box it waited for, still up, goes with it)
        ModBossCs_End(ModGive_Director(&chest->give), play, actor);
    } else if (chest->cam != NULL) {
        ModBossCam_End(chest->cam, play, actor);
    } else {
        ModHold_End(play, actor);
    }
}

UNUSED static s32 ModReward_ChestMod(ModChestMod* chest, PlayState* play, Actor* actor) {
    Player* player = GET_PLAYER(play);
    Vec3f spot;
    s16 front;

    switch (chest->state) {
        case MODCHEST_SHUT:
            front = Actor_WorldYawTowardActor(actor, &player->actor) - actor->shape.rot.y;
            if ((actor->xzDistToPlayer >= MODCHEST_RANGE) || (ABS_ALT(front) >= MODCHEST_ANGLE) ||
                !ModLink_CanAct(play, MOD_LINK_NO_CUTSCENE | MOD_LINK_NO_TEXT | MOD_LINK_ON_GROUND |
                                          MOD_LINK_NOT_DRIVING | MOD_LINK_A_FREE) ||
                // The side gate before its A is offered (no fight, no cutscene, time moving, a camera free): no
                // prompt that does nothing
                !ModEvent_CanStartCutscene(play)) {
                break;
            }
            ModInput_Claim(BTN_A, MODINPUT_OWNER_MOD_CHEST, DO_ACTION_OPEN);
            if (!ModInput_Pressed(MODINPUT_OWNER_MOD_CHEST, BTN_A)) {
                break;
            }
            // Held for its opening: its camera's, else the kit's hold (the game's camera)
            if (!ModChestMod_Hold(chest, play, actor)) {
                break;
            }
            Actor_PlaySfx(actor, NA_SE_EV_TBOX_UNLOCK);
            chest->timer = 0;
            chest->state = MODCHEST_OPEN;
            if (chest->cam != NULL) {
                // Its first shot on the frame it starts (the camera's own view was never set on it: the world's middle)
                ModChestMod_Shot(chest, actor, &actor->world.pos, 0x3000, 190.0f, 85.0f, 30.0f, 1.0f);
                ModBossCam_Update(chest->cam, play);
            }
            break;

        case MODCHEST_OPEN:
            chest->timer++;
            // At its front, facing it, lifting the lid
            ModBoss_Offset(&spot, &actor->world.pos, actor->shape.rot.y, MODCHEST_STAND, 0.0f, 0.0f);
            ModBoss_PlayerPlace(play, &spot, actor->shape.rot.y + 0x8000);
            if (chest->timer <= 3) {
                ModChestMod_Shot(chest, actor, &actor->world.pos, 0x3000, 190.0f, 85.0f, 30.0f, 1.0f);
            }
            if ((chest->timer >= 3) && (chest->timer < MODCHEST_LID_START) &&
                (player->skelAnime.animation != (void*)&gPlayerAnim_link_demo_Tbox_open)) {
                ModBoss_PlayerAct(play, (void*)&gPlayerAnim_link_demo_Tbox_open, false);
            }
            if (chest->timer == MODCHEST_LID_START) {
                Actor_PlaySfx(actor, NA_SE_EV_TBOX_OPEN);
                ModMusic_Fanfare(NA_BGM_OPEN_CHEST | 0x900);
            }
            if (chest->timer >= MODCHEST_LID_START) {
                Math_ScaledStepToS(&chest->lid, MODCHEST_LID_OPEN, 0x600);
            }
            if (chest->timer == MODCHEST_RISE_START) {
                Actor_PlaySfx(actor, NA_SE_EV_TRE_BOX_FLASH);
                ModChestMod_Shot(chest, actor, &actor->world.pos, 0x1000, 150.0f, 55.0f, 60.0f, 0.08f);
            }
            if ((chest->timer > MODCHEST_RISE_START) && (chest->timer <= MODCHEST_RISE_END) &&
                ((chest->timer % 2) == 0)) {
                spot = actor->world.pos;
                spot.y += 30.0f + ModReward_ChestModRise(chest) * MODCHEST_RISE;
                EffectSsKirakira_SpawnSmallYellow(play, &spot, &gZeroVec3f, &gZeroVec3f);
            }
            if (chest->timer >= MODCHEST_HOLD_UP) {
                // He holds it up (on the chest's hold), its shot on him
                ModChestMod_Shot(chest, &player->actor, &player->actor.world.pos, 0x1800, 120.0f, 55.0f, 58.0f, 1.0f);
                ModGive_BeginHeld(&chest->give, play, actor, chest->item, chest->text);
                chest->state = MODCHEST_GIVE;
            }
            // (After this frame's shot: a cut shows on its own frame, never the shot before it once more)
            if (chest->cam != NULL) {
                ModBossCam_Update(chest->cam, play);
            }
            break;

        case MODCHEST_GIVE:
            if (chest->cam != NULL) {
                ModBossCam_Update(chest->cam, play);
            }
            if (ModGive_Update(&chest->give, play, actor)) {
                ModChestMod_Release(chest, play, actor);
                chest->state = MODCHEST_EMPTY;
            }
            break;
    }
    return chest->state;
}

UNUSED static void ModReward_ChestModEnd(ModChestMod* chest, PlayState* play, Actor* actor) {
    if ((chest->state == MODCHEST_OPEN) || (chest->state == MODCHEST_GIVE)) {
        ModGive_End(&chest->give, play, actor);
        ModChestMod_Release(chest, play, actor);
        chest->state = MODCHEST_SHUT;
    }
}

#endif
