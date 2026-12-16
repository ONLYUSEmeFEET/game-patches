/*
 * Alien Front Arcade - Nokia N-Gage ARMv4 (ARM9TDMI) Native Backport Payload
 *
 * Compiled with:
 *   clang --target=armv4t-none-eabi -mcpu=arm9tdmi -marm -Os -ffreestanding
 *         -fno-builtin -fno-stack-protector -nostdlib -T src/ngage/arcade_patch.ld
 *
 * Zero writable static/global variables (Symbian 6.1 E32 DLL compliant).
 * All runtime state (~1.3 KB) lives inside the existing 0xBF8-byte heap block
 * allocated at AfoScreenMgr + 0x84 (reclaimed from dead AfoArenaScreen).
 */

#include <stdint.h>

/* ============================================================================
 * Native AF.APP Function Pointers (verified in assets/canonical/AF.APP)
 * ========================================================================== */
#define FN_GET_APP          ((void *(*)(void))0x1005DAE4u)
#define FN_GET_TICK         ((uint32_t (*)(void))0x1005D788u)
#define FN_GET_SCENE        ((void *(*)(void))0x10001AA0u)
#define FN_GET_SOUNDMGR     ((void *(*)(void))0x10001B60u)
#define FN_GET_SAVEMGR      ((void *(*)(void))0x10001BD8u)
#define FN_GET_GAMESTATE    ((void *(*)(void))0x10001C28u)
#define FN_SAVE_DIR         ((const char *(*)(void *))0x10012050u)
#define FN_OP_NEW           ((void *(*)(uint32_t))0x1005E5BCu)
#define FN_OP_NEW_ARR       ((void *(*)(uint32_t))0x1005E5C8u)
#define FN_OP_DEL_ARR       ((void (*)(void *))0x1005E5DCu)
#define FN_MEMCPY           ((void *(*)(void *, const void *, uint32_t))0x100D476Cu)
#define FN_CPOLY_CTOR       ((void *(*)(void *))0x10019EC0u)
#define FN_CPOLY_ADD_PT     ((void (*)(void *, int32_t, int32_t))0x10019FE8u)
#define FN_CMAP_COLLIDE     ((uint32_t (*)(void *, void *, uint32_t, void *))0x1001B114u)
#define FN_GL_GET_SEC       ((void *(*)(void *))0x1005EDECu)
#define FN_LOAD_IMAGE       ((void *(*)(const char *, uint32_t))0x1006A878u)
#define FN_FILE_OPEN        ((void *(*)(const char *, const char *, uint32_t))0x10062B18u)

#define FN_SOUNDMGR_CTOR    ((void *(*)(void *, uint32_t, uint32_t))0x100260DCu)
#define FN_SOUND_REG        ((void (*)(void *, uint32_t, const char *, uint32_t))0x100263C4u)
#define FN_SOUND_PLAY       ((void (*)(void *, uint32_t, uint32_t, uint32_t))0x10026568u)

#define FN_SCREEN_EVENT     ((void (*)(void *, uint32_t, uint32_t))0x10012D60u)
#define FN_SCENE_CLEAR      ((void (*)(void *))0x1002CD3Cu)
#define FN_LOAD_LEVEL_INIT  ((void (*)(void *))0x1001B3F4u)
#define FN_START_LEVEL      ((void (*)(void *))0x100160C4u)
#define FN_FINISH_LEVEL     ((void (*)(void *))0x10016780u)
#define FN_GS_ONKEY         ((void (*)(void *, uint32_t))0x10016874u)
#define FN_GS_ONTICK        ((void (*)(void *))0x100169D0u)
#define FN_GS_RENDER_THUNK  ((void (*)(void *))0x100DAB70u)
#define FN_HUD_MSG          ((void (*)(void *, const char *, uint32_t, uint32_t))0x10003F54u)
#define FN_HUD_DIGITS       ((void (*)(void *, void *, int32_t, int32_t, uint32_t))0x100111D0u)
#define FN_GROUND_RENDER    ((void (*)(void *, void *, void *))0x100184B8u)

#define FN_VEH_IS_PLAYER    ((uint32_t (*)(void *))0x1000DAE8u)
#define FN_VEH_IS_FRIENDLY  ((uint32_t (*)(void *))0x1000DB0Cu)
#define FN_VEH_TAKE_DMG     ((void (*)(void *, void *, uint32_t, uint32_t))0x1000E098u)
#define FN_VEH_CALC_DMG     ((void (*)(void *, uint32_t))0x1000FB98u)
#define FN_VEH_SET_CTRL     ((void (*)(void *, void *))0x1002F934u)
#define FN_NODE_GET_ID      ((uint32_t (*)(void *))0x10032124u)
#define FN_LMGR_SPAWN_VEH   ((void *(*)(void *, uint32_t))0x100104B0u)
#define FN_LMGR_ADD_TEAM0   ((void (*)(void *, uint32_t))0x100103B0u)
#define FN_LMGR_ADD_TEAM1   ((void (*)(void *, uint32_t))0x10010424u)
#define FN_SPAWN_NEXT_PT    ((void (*)(void *, uint32_t, void *))0x10021848u)

#define FN_AI_CHASE_CTOR    ((void *(*)(void *))0x100037C8u)
#define FN_AI_DODGE_CTOR    ((void *(*)(void *, void *))0x10003638u)
#define FN_AI_RANGED_CTOR   ((void *(*)(void *))0x10002C38u)

#define FN_NET_DISCONNECT   ((void (*)(void *))0x1001EC00u)
#define FN_ENDSCR_INIT      ((void (*)(void *))0x10015208u)
#define FN_RES_LOAD         ((void *(*)(void *, uint32_t))0x1001F5F0u)
#define FN_RES_FIND         ((void *(*)(void *, uint32_t))0x1001F510u)
#define FN_LIST_BEGIN       ((void *(*)(void *))0x100DD794u)
#define FN_ITER_VALID       ((uint32_t (*)(void *))0x100DEF94u)
#define FN_ITER_GET         ((void *(*)(void *))0x100DE014u)
#define FN_LIST_ERASE       ((void (*)(void *, void *, uint32_t))0x100E2234u)

/* Symbian N-Gage keycodes */
#define KEY_LEFT    0x0Eu
#define KEY_RIGHT   0x0Fu
#define KEY_UP      0x10u
#define KEY_DOWN    0x11u
#define KEY_5       0x35u
#define KEY_7       0x37u
#define KEY_LSK     0xA4u
#define KEY_RSK     0xA5u
#define KEY_OK      0xA7u

/* Arcade constants (exact match to PC Dreamcast-style Arcade Mode) */
#define ARC_STAGES          4
#define ARC_QUOTA           15
#define ARC_MAX_AI          6
#define ARC_MAX_SCORES      10
#define ARC_START_MS        180000
#define ARC_CLEAR_BONUS_MS  30000
#define ARC_CONT_REFILL_MS  180000
#define ARC_CONT_COUNTDOWN  10000
#define ARC_SCORE_MAGIC     0x32435241u /* 'ARC2' */

#define PHASE_NONE          0u
#define PHASE_PLAYING       1u
#define PHASE_STAGE_CLEAR   2u
#define PHASE_CONTINUE      3u
#define PHASE_RESULTS       4u
#define PHASE_INITIALS      5u
#define PHASE_TOP10         6u

#define RD32(p, off)   (*(volatile uint32_t *)((uintptr_t)(p) + (uint32_t)(off)))
#define WR32(p, off,v) (*(volatile uint32_t *)((uintptr_t)(p) + (uint32_t)(off)) = (uint32_t)(v))

typedef struct {
    uint32_t score;
    uint16_t kills;
    uint8_t  stages_cleared;
    uint8_t  faction;
    uint8_t  deaths;
    uint8_t  continues;
    char     rank;
    char     initials[4];
    uint8_t  pad;
} NgageScoreEntry; /* 16 bytes */

typedef struct {
    void    *surf;
    uint8_t  x0[94];
    uint8_t  adv[94];
    uint8_t  cell_w;
    uint8_t  cell_h;
    uint8_t  space_adv;
    uint8_t  ready;
} NgageFont;

typedef struct {
    uint32_t magic;            /* 0x41464152 'AFAR' */
    uint8_t  active;
    uint8_t  in_gameplay;
    uint8_t  is_alien;
    uint8_t  phase;

    int32_t  stage_idx;
    int32_t  stages_cleared;
    int32_t  stage_kills;
    int32_t  stage_quota;
    int32_t  timer_ms;
    uint32_t mission_card_ms;
    uint32_t stage_clear_ms;
    uint32_t invuln_ms;
    uint32_t last_tick_ms;

    int32_t  continues_used;
    int32_t  continue_ms;

    uint32_t kills;
    uint32_t deaths;
    uint32_t combat_score;
    uint32_t stage_bonus;
    uint32_t death_penalty;
    uint32_t gross_score;
    uint32_t final_score;
    char     final_rank;
    char     entry_initials[4];
    int8_t   entry_slot;
    int8_t   saved_row_idx;
    uint8_t  pending_stage_advance;
    uint8_t  pending_return_menu;
    uint8_t  enemies_spawned;
    uint8_t  ai_count;
    uint8_t  combo;
    uint8_t  extra_voices_loaded;
    uint8_t  mp_match_ending;
    uint8_t  mp_end_won;
    uint8_t  gfx_loaded;

    uint32_t combo_decay_ms;
    uint32_t medbot_rng;
    uint32_t banner_ms;
    char     banner_text[44];

    void    *game_screen;
    void    *player_veh;
    void    *ground_patched;
    void    *cmap_welded;
    int32_t  cmap_min_x;
    int32_t  cmap_min_z;
    int32_t  cmap_max_x;
    int32_t  cmap_max_z;
    void    *ai_vehs[ARC_MAX_AI];
    void    *ai_ctrls[ARC_MAX_AI];
    int32_t  ai_anchor_x[ARC_MAX_AI];
    int32_t  ai_anchor_z[ARC_MAX_AI];
    uint32_t ai_stuck_ms[ARC_MAX_AI];
    uint32_t ai_check_acc_ms;

    uint32_t mp_last_local_kills;
    uint32_t mp_last_remote_kills;
    uint32_t human_voice_rr;
    uint32_t alien_voice_rr;

    /* Baked XFcGLSurface* pointers loaded from AFO.cfl */
    NgageFont font_small;
    NgageFont font_big;
    void     *surf_time3_army;
    void     *surf_time3_alien;
    void     *surf_time2_army;
    void     *surf_time2_alien;
    void     *surf_card_army;
    void     *surf_card_alien;
    void     *surf_bar_army;
    void     *surf_bar_alien;
    void     *surf_banner;
    void     *surf_continue_bg;
    void     *surf_results_bg;
    void     *surf_enterscore_bg;
    void     *surf_highscore_bg;
    void     *surf_ranks;

    uint32_t        score_count;
    NgageScoreEntry scores[ARC_MAX_SCORES];
} NgageArcadeState; /* ~960 bytes, comfortably inside 0xBF8 (3,064 bytes) */

/* ============================================================================
 * Freestanding ARMv4 Utilities (Zero libc / Zero __aeabi_uidiv calls)
 * ========================================================================== */
#define NOINLINE __attribute__((noinline))

static NOINLINE void mem_zero(void *dst, uint32_t n) {
    uint8_t *p = (uint8_t *)dst;
    while (n--) *p++ = 0u;
}

static NOINLINE void str_copy(char *dst, const char *src, uint32_t max_len) {
    uint32_t i = 0;
    if (!max_len) return;
    while (i + 1u < max_len && src[i]) {
        dst[i] = src[i];
        i++;
    }
    dst[i] = '\0';
}

static NOINLINE void str_cat(char *dst, const char *src, uint32_t max_len) {
    uint32_t i = 0;
    while (i < max_len && dst[i]) i++;
    uint32_t j = 0;
    while (i + 1u < max_len && src[j]) {
        dst[i++] = src[j++];
    }
    if (i < max_len) dst[i] = '\0';
}

static NOINLINE uint32_t u32_divmod(uint32_t n, uint32_t d, uint32_t *rem_out) {
    uint32_t q = 0u, r = 0u;
    if (d == 0u) { if (rem_out) *rem_out = 0u; return 0u; }
    for (int i = 31; i >= 0; --i) {
        r = (r << 1u) | ((n >> (uint32_t)i) & 1u);
        if (r >= d) {
            r -= d;
            q |= (1u << (uint32_t)i);
        }
    }
    if (rem_out) *rem_out = r;
    return q;
}

static NOINLINE void fmt_u32(char *out, uint32_t v, int min_digits) {
    char tmp[12];
    int len = 0;
    do {
        uint32_t rem = 0u;
        v = u32_divmod(v, 10u, &rem);
        tmp[len++] = (char)('0' + rem);
    } while (v != 0u || len < min_digits);
    for (int i = 0; i < len; ++i) out[i] = tmp[len - 1 - i];
    out[len] = '\0';
}

static inline NgageArcadeState *get_arc(void) {
    void *app = FN_GET_APP();
    if (!app) return (NgageArcadeState *)0;
    void *smgr = (void *)RD32(app, 0x2Cu);
    if (!smgr) return (NgageArcadeState *)0;
    NgageArcadeState *a = (NgageArcadeState *)RD32(smgr, 0x84u);
    if (!a || a->magic != 0x41464152u) return (NgageArcadeState *)0;
    return a;
}

/* ============================================================================
 * Direct XFcGLSurface RGB565 Blitter & X-Forge Bitmap Font Renderer
 * ========================================================================== */
static inline uint16_t *surf_pixels(void *surf, int *out_w, int *out_h) {
    if (!surf) return (uint16_t *)0;
    void *mi = (void *)RD32(surf, 0x00u);
    if (!mi) return (uint16_t *)0;
    uint16_t *px = (uint16_t *)RD32(mi, 0x04u);
    if (out_w) *out_w = (int)RD32(mi, 0x1Cu);
    if (out_h) *out_h = (int)RD32(mi, 0x20u);
    return px;
}

static uint16_t *get_backbuffer(int *out_w, int *out_h) {
    void *app = FN_GET_APP();
    if (!app) return (uint16_t *)0;
    void *gl = (void *)RD32(app, 0x0Cu);
    if (!gl) return (uint16_t *)0;
    void *sec = FN_GL_GET_SEC(gl);
    return surf_pixels(sec, out_w, out_h);
}

static NOINLINE void fb_fill(uint16_t *fb, int fw, int fh, int x, int y, int rw, int rh, uint16_t col) {
    int x0 = x < 0 ? 0 : x;
    int y0 = y < 0 ? 0 : y;
    int x1 = (x + rw > fw) ? fw : (x + rw);
    int y1 = (y + rh > fh) ? fh : (y + rh);
    for (int py = y0; py < y1; ++py) {
        uint16_t *row = fb + py * fw;
        for (int px = x0; px < x1; ++px) row[px] = col;
    }
}

static NOINLINE void blit_surf_sub(void *src_surf, int sx0, int sy0, int sw, int sh,
                          uint16_t *fb, int fw, int fh, int dx, int dy, int keyed) {
    int iw = 0, ih = 0;
    uint16_t *spx = surf_pixels(src_surf, &iw, &ih);
    if (!spx || iw <= 0 || ih <= 0) return;
    for (int y = 0; y < sh; ++y) {
        int fy = sy0 + y, ty = dy + y;
        if (fy < 0 || fy >= ih || ty < 0 || ty >= fh) continue;
        const uint16_t *srow = spx + fy * iw;
        uint16_t *drow = fb + ty * fw;
        for (int x = 0; x < sw; ++x) {
            int fx = sx0 + x, tx = dx + x;
            if (fx < 0 || fx >= iw || tx < 0 || tx >= fw) continue;
            uint16_t p = srow[fx];
            if (keyed && p == 0x0000u) continue;
            drow[tx] = p;
        }
    }
}

static NOINLINE void blit_surf_full(void *src_surf, uint16_t *fb, int fw, int fh, int dx, int dy, int keyed) {
    int iw = 0, ih = 0;
    if (!surf_pixels(src_surf, &iw, &ih)) return;
    blit_surf_sub(src_surf, 0, 0, iw, ih, fb, fw, fh, dx, dy, keyed);
}

static void init_font_metrics(NgageFont *f, void *surf, uint8_t cw, uint8_t ch, uint8_t sp) {
    f->surf = surf;
    f->cell_w = cw;
    f->cell_h = ch;
    f->space_adv = sp;
    f->ready = 0u;
    int iw = 0, ih = 0;
    uint16_t *px = surf_pixels(surf, &iw, &ih);
    if (!px || iw < (int)cw || ih < (int)ch * 94) return;
    for (int i = 0; i < 94; ++i) {
        int min_x = cw, max_x = -1;
        int y0 = i * (int)ch;
        for (int y = 0; y < (int)ch; ++y) {
            const uint16_t *row = px + (y0 + y) * iw;
            for (int x = 0; x < (int)cw; ++x) {
                if (row[x] != 0x0000u) {
                    if (x < min_x) min_x = x;
                    if (x > max_x) max_x = x;
                }
            }
        }
        char c = (char)(33 + i);
        if (max_x < min_x) {
            f->x0[i] = 0u;
            f->adv[i] = sp;
        } else if (c >= '0' && c <= '9') {
            f->x0[i] = 1u;
            f->adv[i] = (cw >= 16u) ? 12u : 6u;
        } else {
            f->x0[i] = (uint8_t)min_x;
            f->adv[i] = (uint8_t)((max_x - min_x + 1) + 1);
        }
    }
    f->ready = 1u;
}

static uint16_t mod_rgb565(uint16_t src, uint16_t tint) {
    if (tint == 0xFFFFu) return src;
    uint32_t sr = (src >> 11) & 31u;
    uint32_t sg = (src >> 5)  & 63u;
    uint32_t sb =  src        & 31u;
    if (sr <= 4u && sg <= 8u && sb <= 5u) return src; /* keep shadow dark */
    uint32_t tr = (tint >> 11) & 31u;
    uint32_t tg = (tint >> 5)  & 63u;
    uint32_t tb =  tint        & 31u;
    uint32_t r = (sr * tr + 15u) >> 5;
    uint32_t g = (sg * tg + 31u) >> 6;
    uint32_t b = (sb * tb + 15u) >> 5;
    if (r > 31u) r = 31u;
    if (g > 63u) g = 63u;
    if (b > 31u) b = 31u;
    return (uint16_t)((r << 11) | (g << 5) | b);
}

static int text_width(const NgageFont *f, const char *s, int sc) {
    if (!f || !f->ready || !s) return 0;
    int tw = 0;
    while (*s) {
        unsigned char c = (unsigned char)*s++;
        if (c >= 33u && c <= 126u) tw += (int)f->adv[c - 33u] * sc;
        else tw += (int)f->space_adv * sc;
    }
    return tw;
}

static NOINLINE void draw_text(const NgageFont *f, uint16_t *fb, int fw, int fh,
                      int x, int y, const char *s, uint16_t tint, int sc) {
    if (!f || !f->ready || !fb || !s) return;
    int iw = 0, ih = 0;
    uint16_t *spx = surf_pixels(f->surf, &iw, &ih);
    if (!spx) return;
    int cx = x;
    while (*s) {
        unsigned char c = (unsigned char)*s++;
        if (c < 33u || c > 126u) {
            cx += (int)f->space_adv * sc;
            continue;
        }
        int idx = (int)(c - 33u);
        int gx0 = (int)f->x0[idx];
        int adv = (int)f->adv[idx];
        int gy0 = idx * (int)f->cell_h;
        int gw  = (int)f->cell_w - gx0;
        if (gw > adv + 1) gw = adv + 1;
        for (int r = 0; r < (int)f->cell_h; ++r) {
            const uint16_t *srow = spx + (gy0 + r) * iw + gx0;
            for (int sy = 0; sy < sc; ++sy) {
                int py = y + r * sc + sy;
                if (py < 0 || py >= fh) continue;
                uint16_t *drow = fb + py * fw;
                for (int col = 0; col < gw; ++col) {
                    uint16_t p = srow[col];
                    if (p == 0x0000u) continue;
                    uint16_t mp = mod_rgb565(p, tint);
                    int bx = cx + col * sc;
                    for (int sx = 0; sx < sc; ++sx) {
                        int px = bx + sx;
                        if (px >= 0 && px < fw) drow[px] = mp;
                    }
                }
            }
        }
        cx += adv * sc;
    }
}

static NOINLINE void draw_text_c(const NgageFont *f, uint16_t *fb, int fw, int fh,
                        int cx, int y, const char *s, uint16_t tint, int sc) {
    int tw = text_width(f, s, sc);
    draw_text(f, fb, fw, fh, cx - (tw >> 1), y, s, tint, sc);
}

static void ensure_gfx_loaded(NgageArcadeState *a) {
    if (a->gfx_loaded) return;
    a->gfx_loaded = 1u;
    init_font_metrics(&a->font_small, FN_LOAD_IMAGE("layout/fonts/arcade_small.pcx", 0u), 8u, 8u, 4u);
    init_font_metrics(&a->font_big,   FN_LOAD_IMAGE("layout/fonts/arcade_big.pcx",   0u), 16u, 16u, 6u);
    a->surf_time3_army   = FN_LOAD_IMAGE("layout/game_screen/hud_time_3d_army.pcx", 0u);
    a->surf_time3_alien  = FN_LOAD_IMAGE("layout/game_screen/hud_time_3d_alien.pcx", 0u);
    a->surf_time2_army   = FN_LOAD_IMAGE("layout/game_screen/hud_time_digits.pcx", 0u);
    a->surf_time2_alien  = FN_LOAD_IMAGE("layout/game_screen/hud_time_digits_Alien.pcx", 0u);
    a->surf_card_army    = FN_LOAD_IMAGE("layout/arcade/mission_card_army.pcx", 0u);
    a->surf_card_alien   = FN_LOAD_IMAGE("layout/arcade/mission_card_alien.pcx", 0u);
    a->surf_bar_army     = FN_LOAD_IMAGE("layout/arcade/hud_bar_army.pcx", 0u);
    a->surf_bar_alien    = FN_LOAD_IMAGE("layout/arcade/hud_bar_alien.pcx", 0u);
    a->surf_banner       = FN_LOAD_IMAGE("layout/arcade/banner_strip.pcx", 0u);
    a->surf_continue_bg  = FN_LOAD_IMAGE("layout/arcade/continue_bg.pcx", 0u);
    a->surf_results_bg   = FN_LOAD_IMAGE("layout/arcade/results_bg.pcx", 0u);
    a->surf_enterscore_bg = FN_LOAD_IMAGE("enterscore_background.pcx", 0u);
    a->surf_highscore_bg  = FN_LOAD_IMAGE("highscore_background.pcx", 0u);
    a->surf_ranks        = FN_LOAD_IMAGE("layout/arcade/rank_badges.pcx", 0u);
}

/* ============================================================================
 * Arcade Top-10 Persistence via native XFcFile (arcade_scores.dat)
 * ========================================================================== */
static void build_score_path(char *buf, uint32_t max_len) {
    buf[0] = '\0';
    void *sm = FN_GET_SAVEMGR();
    const char *dir = sm ? FN_SAVE_DIR(sm) : (const char *)0;
    if (dir && dir[0]) {
        str_copy(buf, dir, max_len);
    }
    str_cat(buf, "arcade_scores.dat", max_len);
}

static void scores_load(NgageArcadeState *a) {
    char path[128];
    build_score_path(path, sizeof(path));
    void *fp = FN_FILE_OPEN(path, "rb", 0u);
    if (!fp) return;
    void *vt = (void *)RD32(fp, 0x10u);
    typedef uint32_t (*fn_read_t)(void *, void *, uint32_t, uint32_t);
    typedef void (*fn_close_t)(void *);
    fn_read_t  fread_fn  = (fn_read_t)RD32(vt, 0x1Cu);
    fn_close_t fclose_fn = (fn_close_t)RD32(vt, 0x24u);
    uint32_t hdr[2] = { 0u, 0u };
    if (fread_fn(fp, hdr, 4u, 2u) == 2u && hdr[0] == ARC_SCORE_MAGIC && hdr[1] <= ARC_MAX_SCORES) {
        a->score_count = hdr[1];
        if (a->score_count > 0u) {
            fread_fn(fp, a->scores, sizeof(NgageScoreEntry), a->score_count);
        }
    }
    fclose_fn(fp);
}

static void scores_save(const NgageArcadeState *a) {
    char path[128];
    build_score_path(path, sizeof(path));
    void *fp = FN_FILE_OPEN(path, "wb", 0u);
    if (!fp) return;
    void *vt = (void *)RD32(fp, 0x10u);
    typedef uint32_t (*fn_write_t)(void *, const void *, uint32_t, uint32_t);
    typedef void (*fn_close_t)(void *);
    fn_write_t fwrite_fn = (fn_write_t)RD32(vt, 0x20u);
    fn_close_t fclose_fn = (fn_close_t)RD32(vt, 0x24u);
    uint32_t hdr[2] = { ARC_SCORE_MAGIC, a->score_count };
    fwrite_fn(fp, hdr, 4u, 2u);
    if (a->score_count > 0u) {
        fwrite_fn(fp, a->scores, sizeof(NgageScoreEntry), a->score_count);
    }
    fclose_fn(fp);
}

/* ============================================================================
 * Arcade Ruleset, Stages, Scoring, AI Spawning & Restorations
 * ========================================================================== */
static uint32_t stage_level_id(uint8_t is_alien, int32_t stage_idx) {
    static const uint8_t k_army[4]  = { 5u, 6u, 4u, 7u };
    static const uint8_t k_alien[4] = { 7u, 6u, 4u, 5u };
    uint32_t slot = (uint32_t)stage_idx & 3u;
    return is_alien ? (uint32_t)k_alien[slot] : (uint32_t)k_army[slot];
}

static uint32_t mission_idx_for_level(uint32_t lid) {
    if (lid == 7u || lid == 3u) return 0u;
    if (lid == 6u || lid == 2u) return 1u;
    if (lid == 4u || lid == 0u) return 2u;
    return 3u;
}

static void sync_gstate_for_stage(void *gstate, uint8_t is_alien, int32_t stage_idx) {
    if (!gstate) return;
    uint32_t lid = stage_level_id(is_alien, stage_idx);
    WR32(gstate, 0x04u,  lid);
    WR32(gstate, 0x4B8u, mission_idx_for_level(lid));
    WR32(gstate, 0xB0u,  1u);
    WR32(gstate, 0xA4u,  99u);
}

static void set_banner(NgageArcadeState *a, const char *txt, uint32_t ms) {
    str_copy(a->banner_text, txt, sizeof(a->banner_text));
    a->banner_ms = ms;
}

static void ensure_extra_voices(NgageArcadeState *a) {
    if (a->extra_voices_loaded) return;
    void *snd = FN_GET_SOUNDMGR();
    if (!snd) return;
    a->extra_voices_loaded = 1u;
    static const char *const k_voices[8] = {
        "sounds/a_kill01.wav",
        "sounds/h_hit_02.wav",
        "sounds/h_mission_obj.wav",
        "sounds/h_misson_obj2.wav",
        "sounds/a_hit02.wav",
        "sounds/a_mission_obj.wav",
        "sounds/h_kill04.wav",
        "sounds/h_kill_03.wav"
    };
    for (uint32_t i = 0; i < 8u; ++i) {
        FN_SOUND_REG(snd, 0x19u + i, k_voices[i], 0u);
    }
}

static void compute_results(NgageArcadeState *a) {
    a->stage_bonus   = (uint32_t)a->stages_cleared * 2000u;
    a->death_penalty = a->deaths * 250u;
    uint32_t sum = a->combat_score + a->stage_bonus;
    a->gross_score = (sum > a->death_penalty) ? (sum - a->death_penalty) : 0u;
    uint32_t div = (uint32_t)(a->continues_used + 1);
    a->final_score = u32_divmod(a->gross_score, div, (uint32_t *)0);
    if (a->final_score >= 30000u && a->continues_used == 0) a->final_rank = 'S';
    else if (a->final_score >= 16000u) a->final_rank = 'A';
    else if (a->final_score >= 6000u)  a->final_rank = 'B';
    else a->final_rank = 'C';
}

static int qualifies_top10(const NgageArcadeState *a) {
    if (a->final_score == 0u) return 0;
    if (a->score_count < ARC_MAX_SCORES) return 1;
    return a->final_score > a->scores[a->score_count - 1u].score;
}

static void insert_score(NgageArcadeState *a) {
    NgageScoreEntry e;
    mem_zero(&e, sizeof(e));
    e.score          = a->final_score;
    e.kills          = (uint16_t)(a->kills > 65535u ? 65535u : a->kills);
    e.stages_cleared = (uint8_t)(a->stages_cleared > 255 ? 255 : a->stages_cleared);
    e.faction        = a->is_alien;
    e.deaths         = (uint8_t)(a->deaths > 255u ? 255u : a->deaths);
    e.continues      = (uint8_t)(a->continues_used > 255 ? 255 : a->continues_used);
    e.rank           = a->final_rank;
    e.initials[0]    = a->entry_initials[0];
    e.initials[1]    = a->entry_initials[1];
    e.initials[2]    = a->entry_initials[2];
    e.initials[3]    = '\0';

    uint32_t pos = a->score_count;
    for (uint32_t i = 0; i < a->score_count; ++i) {
        if (e.score > a->scores[i].score) { pos = i; break; }
    }
    if (pos >= ARC_MAX_SCORES) { a->saved_row_idx = -1; return; }
    if (a->score_count < ARC_MAX_SCORES) a->score_count++;
    for (uint32_t i = a->score_count - 1u; i > pos; --i) {
        a->scores[i] = a->scores[i - 1u];
    }
    a->scores[pos] = e;
    a->saved_row_idx = (int8_t)pos;
    scores_save(a);
}

static void free_arena_ai(NgageArcadeState *a) {
    for (int i = 0; i < ARC_MAX_AI; ++i) {
        void *veh  = a->ai_vehs[i];
        void *ctrl = a->ai_ctrls[i];
        if (veh) {
            FN_VEH_SET_CTRL(veh, (void *)0);
        }
        if (ctrl) {
            void *vt = (void *)RD32(ctrl, 0x04u);
            if (vt) {
                typedef void (*fn_dtor_t)(void *, uint32_t);
                fn_dtor_t dtor = (fn_dtor_t)RD32(vt, 0x08u);
                if (dtor) dtor(ctrl, 3u);
            }
        }
        a->ai_vehs[i] = (void *)0;
        a->ai_ctrls[i] = (void *)0;
    }
    a->ai_count = 0u;
    a->enemies_spawned = 0u;
}

static void spawn_arena_enemies(NgageArcadeState *a, void *gs) {
    if (a->enemies_spawned || !gs) return;
    a->enemies_spawned = 1u;
    a->ai_count = 0u;

    void *scene     = (void *)RD32(gs, 0x14u);
    void *lmgr      = (void *)RD32(gs, 0x24u);
    void *spawn_tbl = (void *)RD32(gs, 0x34u);
    if (!scene || !lmgr || !spawn_tbl) return;

    /* Position player at own faction spawn */
    uint32_t p_nid = RD32(gs, 0x70u);
    uint32_t cap   = RD32(scene, 0x08u);
    void    *nodes = (void *)RD32(scene, 0x0Cu);
    if (nodes && p_nid < cap) {
        void *pveh = (void *)RD32(nodes, p_nid << 2u);
        if (pveh) {
            a->player_veh = pveh;
            FN_SPAWN_NEXT_PT(spawn_tbl, a->is_alien ? 0u : 1u, (void *)((uintptr_t)pveh + 0x1B0u));
        }
    }

    static const uint16_t k_alien_ids[6] = { 0x0BBCu, 0x0BBDu, 0x0BBEu, 0x0BBCu, 0x0BBDu, 0x0BBEu };
    static const uint16_t k_human_ids[6] = { 0x0BC3u, 0x0BC4u, 0x0BC5u, 0x0BC3u, 0x0BC4u, 0x0BC5u };
    uint32_t ekind = a->is_alien ? 1u : 0u;

    int spawned = 0;
    for (int i = 0; i < ARC_MAX_AI; ++i) {
        uint32_t rid = a->is_alien ? (uint32_t)k_human_ids[i] : (uint32_t)k_alien_ids[i];
        void *veh = FN_LMGR_SPAWN_VEH(lmgr, rid);
        if (!veh) continue;

        uint32_t nid = FN_NODE_GET_ID(veh);
        if (a->is_alien) FN_LMGR_ADD_TEAM0(lmgr, nid);
        else             FN_LMGR_ADD_TEAM1(lmgr, nid);

        void *vt = (void *)RD32(veh, 0x24u);
        if (vt) {
            typedef void (*fn_rst_t)(void *);
            fn_rst_t rst = (fn_rst_t)RD32(vt, 0xF0u);
            if (rst) rst(veh);
        }

        FN_SPAWN_NEXT_PT(spawn_tbl, ekind, (void *)((uintptr_t)veh + 0x1B0u));
        WR32(veh, 0x228u, 0x00400000u);

        void *ctrl = (void *)0;
        int ak = i & 3;
        if (ak == 0) {
            ctrl = FN_OP_NEW(0x14u);
            if (ctrl) ctrl = FN_AI_CHASE_CTOR(ctrl);
        } else if (ak == 1) {
            ctrl = FN_OP_NEW(0x2Cu);
            if (ctrl) ctrl = FN_AI_DODGE_CTOR(ctrl, (void *)0);
        } else if (ak == 2) {
            void *sub = FN_OP_NEW(0x14u);
            if (sub) sub = FN_AI_CHASE_CTOR(sub);
            ctrl = FN_OP_NEW(0x2Cu);
            if (ctrl) ctrl = FN_AI_DODGE_CTOR(ctrl, sub);
        } else {
            ctrl = FN_OP_NEW(0x14u);
            if (ctrl) ctrl = FN_AI_RANGED_CTOR(ctrl);
        }
        if (ctrl) {
            WR32(ctrl, 0x0Cu, RD32(veh, 0x1B0u));
            WR32(ctrl, 0x10u, RD32(veh, 0x1B4u));
            FN_VEH_SET_CTRL(veh, ctrl);
        }

        a->ai_vehs[spawned]  = veh;
        a->ai_ctrls[spawned] = ctrl;
        spawned++;
    }
    a->ai_count = (uint8_t)spawned;
}

static void trigger_stage_clear(NgageArcadeState *a) {
    a->stages_cleared++;
    a->timer_ms += ARC_CLEAR_BONUS_MS; /* Uncapped +30s bonus */
    a->phase = PHASE_STAGE_CLEAR;
    a->stage_clear_ms = 2400u;
    set_banner(a, "STAGE CLEAR! +30S", 2400u);
    void *snd = FN_GET_SOUNDMGR();
    if (snd) FN_SOUND_PLAY(snd, a->is_alien ? 0x05u : 0x06u, 0x8000u, 0u);
}

static void do_stage_advance(NgageArcadeState *a) {
    a->pending_stage_advance = 0u;
    a->stage_idx++;
    void *gstate = FN_GET_GAMESTATE();
    sync_gstate_for_stage(gstate, a->is_alien, a->stage_idx);

    void *app  = FN_GET_APP();
    void *smgr = app ? (void *)RD32(app, 0x2Cu) : (void *)0;
    void *gs   = a->game_screen;
    if (smgr) {
        void *gs2 = (void *)RD32(smgr, 0x44u);
        if (gs2) gs = gs2;
    }
    if (gs) {
        free_arena_ai(a);
        FN_FINISH_LEVEL(gs);
    }
    void *scene = smgr ? (void *)RD32(smgr, 0x00u) : FN_GET_SCENE();
    if (scene) FN_SCENE_CLEAR(scene);
    a->player_veh = (void *)0;
    a->ground_patched = (void *)0;
    if (smgr) FN_SCREEN_EVENT(smgr, 0u, 0x0Au); /* -> AfoLoadLevelScreen */
}

static void do_return_menu(NgageArcadeState *a) {
    a->pending_return_menu = 0u;
    a->active = 0u;
    a->in_gameplay = 0u;
    a->phase = PHASE_NONE;
    a->player_veh = (void *)0;
    a->ground_patched = (void *)0;
    void *app  = FN_GET_APP();
    void *smgr = app ? (void *)RD32(app, 0x2Cu) : (void *)0;
    if (smgr) FN_SCREEN_EVENT(smgr, 0u, 0x12u); /* Cleanup -> Main Menu */
}

/* ============================================================================
 * Baked 176x208 Arcade UI Rendering (Identical Look to PC Edition)
 * ========================================================================== */
static NOINLINE void render_mission_card(NgageArcadeState *a, uint16_t *fb, int fw, int fh) {
    static const char *const k_army_n[4]  = { "ALIEN CAVE", "BEACHHEAD", "CITY CENTER", "ARMY BASE" };
    static const char *const k_alien_n[4] = { "ARMY BASE", "BEACHHEAD", "CITY CENTER", "ALIEN CAVE" };
    static const char *const k_army_l1[4] = {
        "ASSAULT THE ALIEN BASE!", "HALT THE ALIEN ADVANCE!", "RETAKE THE CITY!", "DEFEND THE AIRBASE!"
    };
    static const char *const k_alien_l1[4] = {
        "THE ARMY IS ATTACKING!", "CAPTURE THE BEACHHEAD!", "COMPLETE THE INFESTATION!", "DEFEND THE HIVE!"
    };
    static const char *const k_army_l3[4] = {
        "TO CAPTURE THE BASE!", "TO STOP THE ADVANCE!", "TO RETAKE THE CITY!", "TO SECURE THE BASE!"
    };
    static const char *const k_alien_l3[4] = {
        "TO WIN THE BATTLE!", "TO CRUSH DEFENDERS!", "TO TAKE THE CITY!", "TO PURGE INVADERS!"
    };

    uint32_t slot = (uint32_t)a->stage_idx & 3u;
    int px = (fw - 166) >> 1;
    int py = ((fh - 60) >> 1) - 12;
    blit_surf_full(a->is_alien ? a->surf_card_alien : a->surf_card_army, fb, fw, fh, px, py, 1);

    char title[36], nbuf[8];
    str_copy(title, "STAGE ", sizeof(title));
    fmt_u32(nbuf, (uint32_t)(a->stage_idx + 1), 1);
    str_cat(title, nbuf, sizeof(title));
    str_cat(title, ": ", sizeof(title));
    str_cat(title, a->is_alien ? k_alien_n[slot] : k_army_n[slot], sizeof(title));

    int cx = fw >> 1;
    draw_text_c(&a->font_small, fb, fw, fh, cx, py + 8,  title, a->is_alien ? 0x07FFu : 0xFFE0u, 1);
    draw_text_c(&a->font_small, fb, fw, fh, cx, py + 23, a->is_alien ? k_alien_l1[slot] : k_army_l1[slot], 0xFFFFu, 1);
    draw_text_c(&a->font_small, fb, fw, fh, cx, py + 35,
                a->is_alien ? "DESTROY 15 EARTH TANKS" : "DESTROY 15 ALIEN UNITS", 0xFFE0u, 1);
    draw_text_c(&a->font_small, fb, fw, fh, cx, py + 46, a->is_alien ? k_alien_l3[slot] : k_army_l3[slot], 0xBDF7u, 1);
}

static NOINLINE void render_continue_screen(NgageArcadeState *a, uint16_t *fb, int fw, int fh) {
    blit_surf_full(a->surf_continue_bg, fb, fw, fh, 0, 0, 0);
    int cx = fw >> 1;
    draw_text_c(&a->font_big, fb, fw, fh, cx, 6, "CONTINUE?", 0xFFE0u, 1);

    int secs = (a->continue_ms + 999);
    secs = (secs > 0) ? (int)u32_divmod((uint32_t)secs, 1000u, (uint32_t *)0) : 0;
    if (secs > 9) secs = 9;
    char d[2] = { (char)('0' + secs), '\0' };
    draw_text_c(&a->font_big, fb, fw, fh, cx, 50, d, (secs <= 3) ? 0xF986u : 0xFFFFu, 2);

    char line[36], nb[8];
    str_copy(line, "CONT:", sizeof(line));
    fmt_u32(nb, (uint32_t)a->continues_used, 1);
    str_cat(line, nb, sizeof(line));
    str_cat(line, "   NEXT DIV /", sizeof(line));
    fmt_u32(nb, (uint32_t)(a->continues_used + 2), 1);
    str_cat(line, nb, sizeof(line));
    draw_text_c(&a->font_small, fb, fw, fh, cx, 135, line, 0x07FFu, 1);

    if (((FN_GET_TICK() >> 8) & 1u) == 0u) {
        draw_text_c(&a->font_small, fb, fw, fh, cx, 150, "PRESS OK / 5: PLAY", 0x3FE0u, 1);
    }
    draw_text_c(&a->font_small, fb, fw, fh, cx, 165, "BACK / 7: END RUN", 0xCE79u, 1);
}

typedef struct {
    uint16_t *fb;
    int       fw;
    int       fh;
} NgageFb;

static NOINLINE void draw_text_fb(const NgageFont *f, const NgageFb *dst,
                                  int xy_packed, const char *s, uint32_t tint_sc) {
    if (!f || !f->ready || !dst || !dst->fb || !s) return;
    int x = (int)(int16_t)(xy_packed & 0xFFFF);
    int y = (int)(int16_t)((xy_packed >> 16) & 0xFFFF);
    uint16_t tint = (uint16_t)(tint_sc & 0xFFFFu);
    int sc = (int)(tint_sc >> 16);
    if (sc < 1) sc = 1;
    draw_text(f, dst->fb, dst->fw, dst->fh, x, y, s, tint, sc);
}

static NOINLINE void draw_text_fb_c(const NgageFont *f, const NgageFb *dst,
                                    int cx_y_packed, const char *s, uint32_t tint_sc) {
    if (!f || !f->ready || !dst || !dst->fb || !s) return;
    int cx = (int)(int16_t)(cx_y_packed & 0xFFFF);
    int y  = (int)(int16_t)((cx_y_packed >> 16) & 0xFFFF);
    uint16_t tint = (uint16_t)(tint_sc & 0xFFFFu);
    int sc = (int)(tint_sc >> 16);
    if (sc < 1) sc = 1;
    draw_text_c(f, dst->fb, dst->fw, dst->fh, cx, y, s, tint, sc);
}

#define PACK_XY(x, y) (((int)(y) << 16) | ((int)(x) & 0xFFFF))
#define PACK_TS(t, s) (((uint32_t)(s) << 16) | (uint32_t)(t))

static NOINLINE void draw_res_row(const NgageFont *f, const NgageFb *dst, int y,
                                  const char *lbl, uint32_t lval, char sign, uint32_t rval, uint16_t col) {
    char lbuf[20], rbuf[20], nb[12];
    str_copy(lbuf, lbl, sizeof(lbuf));
    if (lval != 0xFFFFFFFFu) {
        fmt_u32(nb, lval, 1);
        str_cat(lbuf, nb, sizeof(lbuf));
    }
    rbuf[0] = '\0';
    if (sign == '/') {
        str_copy(rbuf, "DIV /", sizeof(rbuf));
    } else if (sign != '\0') {
        rbuf[0] = sign; rbuf[1] = '\0';
    }
    fmt_u32(nb, rval, 1);
    str_cat(rbuf, nb, sizeof(rbuf));
    draw_text_fb(f, dst, PACK_XY(19, y), lbuf, PACK_TS(col, 1));
    draw_text_fb(f, dst, PACK_XY(156 - text_width(f, rbuf, 1), y), rbuf, PACK_TS(col, 1));
}

static NOINLINE void render_results_screen(NgageArcadeState *a, uint16_t *fb, int fw, int fh) {
    NgageFb dst = { fb, fw, fh };
    blit_surf_full(a->surf_results_bg, fb, fw, fh, 0, 0, 0);
    int cx = fw >> 1;
    draw_text_fb_c(&a->font_big, &dst, PACK_XY(cx, 20), "RESULTS", PACK_TS(0xFFE0u, 1));

    draw_res_row(&a->font_small, &dst, 56,  "KILLS: ",  a->kills, '+', a->combat_score, 0xFFFFu);
    draw_res_row(&a->font_small, &dst, 67,  "STAGES: ", (uint32_t)a->stages_cleared, '+', a->stage_bonus, 0xFFFFu);
    draw_res_row(&a->font_small, &dst, 78,  "DEATHS: ", a->deaths, '-', a->death_penalty, 0xFBE0u);
    draw_res_row(&a->font_small, &dst, 89,  "GROSS",    0xFFFFFFFFu, '\0', a->gross_score, 0x07FFu);
    draw_res_row(&a->font_small, &dst, 100, "CONT: ",   (uint32_t)a->continues_used, '/', (uint32_t)(a->continues_used + 1),
                 (a->continues_used > 0) ? 0xFBE0u : 0x3FE0u);

    fb_fill(fb, fw, fh, 18, 114, 140, 1, 0x366Au);
    draw_text_fb(&a->font_small, &dst, PACK_XY(20, 121), "FINAL SCORE", PACK_TS(0x07FFu, 1));
    char fbuf[12];
    fmt_u32(fbuf, a->final_score, 6);
    draw_text_fb(&a->font_big, &dst, PACK_XY(19, 132), fbuf, PACK_TS(0xFFE0u, 1));

    int ridx = (a->final_rank == 'S') ? 0 : (a->final_rank == 'A') ? 1 : (a->final_rank == 'B') ? 2 : 3;
    blit_surf_sub(a->surf_ranks, ridx * 32, 0, 32, 32, fb, fw, fh, 122, 119, 1);

    draw_text_fb_c(&a->font_small, &dst, PACK_XY(cx, 168), "PRESS OK / 5: NEXT", PACK_TS(0x3FE0u, 1));
}

static NOINLINE void render_initials_screen(NgageArcadeState *a, uint16_t *fb, int fw, int fh) {
    blit_surf_full(a->surf_enterscore_bg, fb, fw, fh, 0, 0, 0);
    int cx = fw >> 1;
    draw_text_c(&a->font_big, fb, fw, fh, cx, 20, "HIGH SCORE", 0xFFE0u, 1);

    char line[32], nb[12];
    str_copy(line, "SCORE ", sizeof(line));
    fmt_u32(nb, a->final_score, 6);
    str_cat(line, nb, sizeof(line));
    str_cat(line, "  RANK ", sizeof(line));
    char rk[2] = { a->final_rank, '\0' };
    str_cat(line, rk, sizeof(line));
    draw_text_c(&a->font_small, fb, fw, fh, cx, 54, line, 0xFFFFu, 1);
    draw_text_c(&a->font_small, fb, fw, fh, cx, 76, "ENTER YOUR INITIALS", 0x07FFu, 1);

    int blink = ((FN_GET_TICK() >> 8) & 1u) != 0u;
    for (int i = 0; i < 3; ++i) {
        int bx0 = 32 + i * 40;
        int by0 = 96;
        int sel = (i == (int)a->entry_slot);
        if (sel) {
            uint16_t hi = blink ? 0xFFE0u : 0x3FE0u;
            fb_fill(fb, fw, fh, bx0 + 1, by0 + 1, 30, 1, hi);
            fb_fill(fb, fw, fh, bx0 + 1, by0 + 32, 30, 1, hi);
            fb_fill(fb, fw, fh, bx0 + 1, by0 + 1, 1, 32, hi);
            fb_fill(fb, fw, fh, bx0 + 30, by0 + 1, 1, 32, hi);
            draw_text_c(&a->font_small, fb, fw, fh, bx0 + 16, by0 - 9, "^", hi, 1);
        }
        char ch[2] = { a->entry_initials[i], '\0' };
        uint16_t col = sel ? (blink ? 0xFFE0u : 0xFFFFu) : 0xCE79u;
        draw_text_c(&a->font_big, fb, fw, fh, bx0 + 16, by0 + 9, ch, col, 1);
    }

    draw_text_c(&a->font_small, fb, fw, fh, cx, 140, "UP/DN:CHAR  L/R:SLOT", 0xBDF7u, 1);
    draw_text_c(&a->font_small, fb, fw, fh, cx, 168, "PRESS OK / 5: SAVE", 0x3FE0u, 1);
}

static NOINLINE void render_top10_screen(NgageArcadeState *a, uint16_t *fb, int fw, int fh, const char *footer) {
    blit_surf_full(a->surf_highscore_bg, fb, fw, fh, 0, 0, 0);
    int cx = fw >> 1;
    draw_text_c(&a->font_big, fb, fw, fh, cx, 13, "TOP 10", 0xFFE0u, 1);
    draw_text(&a->font_small, fb, fw, fh, 15, 44, "NO NAME SCORE  SIDE R", 0x07FFu, 1);

    if (a->score_count == 0u) {
        draw_text_c(&a->font_small, fb, fw, fh, cx, 96,  "NO ARCADE SCORES YET", 0xCE79u, 1);
        draw_text_c(&a->font_small, fb, fw, fh, cx, 112, "PLAY ARCADE MODE!", 0xFFE0u, 1);
    } else {
        for (uint32_t i = 0; i < a->score_count && i < ARC_MAX_SCORES; ++i) {
            const NgageScoreEntry *e = &a->scores[i];
            int ry = 61 + (int)i * 11;
            int hi = ((int)i == (int)a->saved_row_idx);
            if (hi) fb_fill(fb, fw, fh, 13, ry - 1, 150, 10, 0x1A86u);
            char row[40], nb[12];
            row[0] = '\0';
            if (i + 1u < 10u) str_cat(row, " ", sizeof(row));
            fmt_u32(nb, i + 1u, 1); str_cat(row, nb, sizeof(row));
            str_cat(row, " ", sizeof(row));
            char ini[4] = { e->initials[0] ? e->initials[0] : 'A',
                            e->initials[1] ? e->initials[1] : 'A',
                            e->initials[2] ? e->initials[2] : 'A', '\0' };
            str_cat(row, ini, sizeof(row));
            str_cat(row, "  ", sizeof(row));
            fmt_u32(nb, e->score, 6); str_cat(row, nb, sizeof(row));
            str_cat(row, e->faction ? " ALN " : " ARM ", sizeof(row));
            char rk[2] = { e->rank ? e->rank : 'C', '\0' };
            str_cat(row, rk, sizeof(row));
            draw_text(&a->font_small, fb, fw, fh, 15, ry, row, (hi || i == 0u) ? 0xFFE0u : 0xFFFFu, 1);
        }
    }
    draw_text_c(&a->font_small, fb, fw, fh, cx, 196, footer, 0xFFFFu, 1);
}

/* ============================================================================
 * Hook Entry Points (Patched via 4-byte BL/B/vtable swaps in tools/ngage_patcher.py)
 * ========================================================================== */

/* Entry 0 at 0x100079C8: replaces AfoArenaScreen::ctor (called at 0x10012CE4) */
__attribute__((section(".text.ngage_arcade_init")))
void *ngage_arcade_init(void *mem) {
    if (!mem) return mem;
    mem_zero(mem, 0xBF8u);
    NgageArcadeState *a = (NgageArcadeState *)mem;
    a->magic = 0x41464152u;
    a->saved_row_idx = -1;
    a->entry_initials[0] = 'A';
    a->entry_initials[1] = 'A';
    a->entry_initials[2] = 'A';
    a->entry_initials[3] = '\0';
    scores_load(a);
    return mem;
}

/* Hook 1: AfoSoundManager::ctor (called at 0x1000022C) -> expand WAV slots 0x19 -> 0x21 */
void *ngage_sound_mgr_ctor(void *self, uint32_t a1, uint32_t max_sfx) {
    if (max_sfx == 0x19u) max_sfx = 0x21u;
    return FN_SOUNDMGR_CTOR(self, a1, max_sfx);
}

/* Hook 2: Skip Campaign Briefing (ev=0x09 -> sync Stage 1 Arcade gstate -> ev=0x0A) */
void ngage_load_level_init(void *scr) {
    NgageArcadeState *a = get_arc();
    if (scr && a) {
        void *gstate = (void *)RD32(scr, 0x3Cu);
        if (gstate && RD32(gstate, 0xACu) == 0u) {
            uint8_t alien = (RD32(gstate, 0x08u) != 0u) ? 1u : 0u;
            int32_t sidx = (a->active && a->phase != PHASE_NONE) ? a->stage_idx : 0;
            sync_gstate_for_stage(gstate, alien, sidx);
        }
    }
    FN_LOAD_LEVEL_INIT(scr);
}

/* Hook 3: AfoGame::startLevel (called at 0x10015DB8) */
void ngage_start_level(void *game) {
    NgageArcadeState *a = get_arc();
    if (a && game) {
        ensure_gfx_loaded(a);
        ensure_extra_voices(a);
        a->game_screen = game;
        a->player_veh = (void *)0;
        a->ground_patched = (void *)0;
        a->cmap_welded = (void *)0;
        a->ai_check_acc_ms = 0u;
        for (int i = 0; i < ARC_MAX_AI; ++i) {
            a->ai_anchor_x[i] = 0;
            a->ai_anchor_z[i] = 0;
            a->ai_stuck_ms[i] = 0u;
        }
        a->mp_last_local_kills = 0u;
        a->mp_last_remote_kills = 0u;
        a->mp_match_ending = 0u;
        a->mp_end_won = 0u;

        void *gstate = (void *)RD32(game, 0x40u);
        uint32_t mode = gstate ? RD32(gstate, 0xACu) : 1u;
        uint8_t alien = (gstate && RD32(gstate, 0x08u) != 0u) ? 1u : 0u;
        a->is_alien = alien;

        if (mode == 0u) {
            int fresh = (!a->active || a->phase == PHASE_NONE || a->phase >= PHASE_RESULTS);
            if (fresh) {
                a->active         = 1u;
                a->stage_idx      = 0;
                a->stages_cleared = 0;
                a->timer_ms       = ARC_START_MS;
                a->continues_used = 0;
                a->kills          = 0u;
                a->deaths         = 0u;
                a->combat_score   = 0u;
                a->stage_bonus    = 0u;
                a->death_penalty  = 0u;
                a->gross_score    = 0u;
                a->final_score    = 0u;
                a->final_rank     = 'C';
                a->combo          = 0u;
                a->combo_decay_ms = 0u;
                a->medbot_rng     = 0xA510BEEFu ^ FN_GET_TICK();
                a->entry_initials[0] = 'A';
                a->entry_initials[1] = 'A';
                a->entry_initials[2] = 'A';
                a->entry_initials[3] = '\0';
                a->entry_slot     = 0;
                a->saved_row_idx  = -1;
            }
            a->in_gameplay           = 1u;
            a->phase                 = PHASE_PLAYING;
            a->stage_kills           = 0;
            a->stage_quota           = ARC_QUOTA;
            a->mission_card_ms       = 3200u;
            a->stage_clear_ms        = 0u;
            a->invuln_ms             = 1500u;
            a->pending_stage_advance = 0u;
            a->pending_return_menu   = 0u;
            a->enemies_spawned       = 0u;
            a->ai_count              = 0u;
            a->banner_ms             = 0u;
            a->last_tick_ms          = FN_GET_TICK();
            sync_gstate_for_stage(gstate, alien, a->stage_idx);
        } else {
            a->active = 0u;
            a->in_gameplay = 0u;
            a->phase = PHASE_NONE;
        }
    }
    FN_START_LEVEL(game);
}

/* Hook 4: AfoGame::finishLevel (called at 0x1001333C & 0x10013C0C) */
void ngage_finish_level(void *game) {
    NgageArcadeState *a = get_arc();
    if (a) {
        free_arena_ai(a);
        a->player_veh = (void *)0;
        a->ground_patched = (void *)0;
        a->cmap_welded = (void *)0;
        a->ai_check_acc_ms = 0u;
        if (a->active && a->phase != PHASE_STAGE_CLEAR) {
            a->active = 0u;
            a->in_gameplay = 0u;
            a->phase = PHASE_NONE;
        }
    }
    FN_FINISH_LEVEL(game);
}

/* Hook 5: AfoGameScreen::onControlDown (vtable 0x100E9090) */
static char step_char(char c, int dir) {
    static const char k_alpha[37] = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789";
    int idx = 0;
    for (int i = 0; i < 36; ++i) {
        if (k_alpha[i] == c) { idx = i; break; }
    }
    idx += dir;
    if (idx < 0) idx = 35;
    if (idx >= 36) idx = 0;
    return k_alpha[idx];
}

void ngage_gamescreen_onkey(void *gs, uint32_t key) {
    NgageArcadeState *a = get_arc();
    if (a && a->active && a->phase >= PHASE_CONTINUE) {
        int confirm = (key == KEY_OK || key == KEY_LSK || key == KEY_5);
        int back    = (key == KEY_RSK || key == KEY_7);
        if (a->phase == PHASE_CONTINUE) {
            if (confirm) {
                a->continues_used++;
                a->timer_ms = ARC_CONT_REFILL_MS;
                a->invuln_ms = 2500u;
                a->combo = 0u;
                a->phase = PHASE_PLAYING;
                a->last_tick_ms = FN_GET_TICK();
                if (a->player_veh) WR32(a->player_veh, 0x1F8u, 100u);
                set_banner(a, "CONTINUE! +180S", 2200u);
            } else if (back) {
                a->continue_ms = 0;
                compute_results(a);
                a->phase = PHASE_RESULTS;
            }
        } else if (a->phase == PHASE_RESULTS) {
            if (confirm || back) {
                if (qualifies_top10(a)) {
                    a->entry_slot = 0;
                    a->phase = PHASE_INITIALS;
                } else {
                    a->saved_row_idx = -1;
                    a->phase = PHASE_TOP10;
                }
            }
        } else if (a->phase == PHASE_INITIALS) {
            if (key == KEY_UP) {
                a->entry_initials[a->entry_slot] = step_char(a->entry_initials[a->entry_slot], 1);
            } else if (key == KEY_DOWN) {
                a->entry_initials[a->entry_slot] = step_char(a->entry_initials[a->entry_slot], -1);
            } else if (key == KEY_LEFT || back) {
                if (a->entry_slot > 0) a->entry_slot--;
            } else if (key == KEY_RIGHT) {
                if (a->entry_slot < 2) a->entry_slot++;
            } else if (confirm) {
                if (a->entry_slot < 2) a->entry_slot++;
                else {
                    insert_score(a);
                    a->phase = PHASE_TOP10;
                }
            }
        } else if (a->phase == PHASE_TOP10) {
            if (confirm || back) a->pending_return_menu = 1u;
        }
        return;
    }
    FN_GS_ONKEY(gs, key);
}

static inline int64_t ng_cross2d(int32_t ox, int32_t oz,
                                 int32_t ax, int32_t az,
                                 int32_t bx, int32_t bz) {
    return (int64_t)(ax - ox) * (int64_t)(bz - oz) -
           (int64_t)(az - oz) * (int64_t)(bx - ox);
}

static NOINLINE int ng_seg_crosses_wall(void *cmap,
                                        int32_t p0x, int32_t p0z,
                                        int32_t p1x, int32_t p1z) {
    if (!cmap || (p0x == p1x && p0z == p1z)) return 0;
    void *plist = (void *)RD32(cmap, 0x04u);
    if (!plist) return 0;
    void **pdata = (void **)RD32(plist, 0x00u);
    uint32_t pcount = RD32(plist, 0x04u);
    if (!pdata || pcount == 0u || pcount > 128u) return 0;

    int32_t mnx = (p0x < p1x) ? p0x : p1x;
    int32_t mxx = (p0x > p1x) ? p0x : p1x;
    int32_t mnz = (p0z < p1z) ? p0z : p1z;
    int32_t mxz = (p0z > p1z) ? p0z : p1z;

    for (uint32_t p = 0u; p < pcount; ++p) {
        void *poly = pdata[p];
        if (!poly) continue;
        int32_t bminx = (int32_t)RD32(poly, 0x40u);
        int32_t bminz = (int32_t)RD32(poly, 0x44u);
        int32_t bmaxx = (int32_t)RD32(poly, 0x48u);
        int32_t bmaxz = (int32_t)RD32(poly, 0x4Cu);
        if (mxx < bminx || mnx > bmaxx || mxz < bminz || mnz > bmaxz) continue;

        int32_t *verts = (int32_t *)RD32(poly, 0x00u);
        uint32_t vcount = RD32(poly, 0x04u);
        if (!verts || vcount < 2u || vcount > 512u) continue;
        int32_t ax = verts[0];
        int32_t az = verts[1];
        for (uint32_t i = 1u; i < vcount; ++i) {
            int32_t bx = verts[i * 2u + 0u];
            int32_t bz = verts[i * 2u + 1u];
            int32_t enx = (ax < bx) ? ax : bx;
            int32_t exx = (ax > bx) ? ax : bx;
            int32_t enz = (az < bz) ? az : bz;
            int32_t exz = (az > bz) ? az : bz;
            if (!(mxx < enx || mnx > exx || mxz < enz || mnz > exz)) {
                int64_t d1 = ng_cross2d(ax, az, bx, bz, p0x, p0z);
                int64_t d2 = ng_cross2d(ax, az, bx, bz, p1x, p1z);
                if (!((d1 > 0 && d2 > 0) || (d1 < 0 && d2 < 0))) {
                    int64_t d3 = ng_cross2d(p0x, p0z, p1x, p1z, ax, az);
                    int64_t d4 = ng_cross2d(p0x, p0z, p1x, p1z, bx, bz);
                    if (!((d3 > 0 && d4 > 0) || (d3 < 0 && d4 < 0))) {
                        if (d1 != 0 || d2 == 0) return 1;
                    }
                }
            }
            ax = bx;
            az = bz;
        }
    }
    return 0;
}

static NOINLINE void ng_push_bridge_poly(void *cmap, int32_t x1, int32_t z1, int32_t x2, int32_t z2) {
    void *plist = (void *)RD32(cmap, 0x04u);
    if (!plist) return;
    void *poly = FN_OP_NEW(0x5Cu);
    if (!poly) return;
    FN_CPOLY_CTOR(poly);
    FN_CPOLY_ADD_PT(poly, x1, z1);
    FN_CPOLY_ADD_PT(poly, x2, z2);

    void **data = (void **)RD32(plist, 0x00u);
    uint32_t count = RD32(plist, 0x04u);
    uint32_t cap = RD32(plist, 0x08u);
    if (count >= cap) {
        uint32_t ncap = (cap > 0u) ? (cap << 1u) : 8u;
        void **nbuf = (void **)FN_OP_NEW_ARR(ncap << 2u);
        if (!nbuf) return;
        if (data && count > 0u) FN_MEMCPY(nbuf, data, count << 2u);
        if (data) FN_OP_DEL_ARR(data);
        WR32(plist, 0x00u, (uint32_t)(uintptr_t)nbuf);
        WR32(plist, 0x08u, ncap);
        data = nbuf;
    }
    data[count] = poly;
    WR32(plist, 0x04u, count + 1u);
}

static NOINLINE void ng_weld_arena_walls(NgageArcadeState *a, void *cmap) {
    if (!a || !cmap || cmap == a->cmap_welded) return;
    void *plist = (void *)RD32(cmap, 0x04u);
    if (!plist) return;
    void **pdata = (void **)RD32(plist, 0x00u);
    uint32_t pcount = RD32(plist, 0x04u);
    if (!pdata || pcount == 0u || pcount > 64u) return;

    a->cmap_welded = cmap;
    int32_t gminx = 0x7FFFFFFF, gminz = 0x7FFFFFFF;
    int32_t gmaxx = -0x7FFFFFFF, gmaxz = -0x7FFFFFFF;

    void   *orig_polys[64];
    uint8_t closed[64];

    const int64_t eps2   = (int64_t)0x1999 * (int64_t)0x1999;
    const int64_t self2  = (int64_t)(4 << 16) * (int64_t)(4 << 16);
    const int64_t seam2a = (int64_t)(4 << 16) * (int64_t)(4 << 16);
    const int64_t seam2b = (int64_t)884736 * (int64_t)884736; /* (13.5u)^2 */

    for (uint32_t p = 0u; p < pcount; ++p) {
        orig_polys[p] = pdata[p];
        closed[p] = 0u;
        void *poly = orig_polys[p];
        if (!poly) continue;
        int32_t *verts = (int32_t *)RD32(poly, 0x00u);
        uint32_t vcount = RD32(poly, 0x04u);
        if (!verts || vcount < 2u || vcount > 512u) continue;
        int32_t bminx = (int32_t)RD32(poly, 0x40u);
        int32_t bminz = (int32_t)RD32(poly, 0x44u);
        int32_t bmaxx = (int32_t)RD32(poly, 0x48u);
        int32_t bmaxz = (int32_t)RD32(poly, 0x4Cu);
        if (bminx < gminx) gminx = bminx;
        if (bminz < gminz) gminz = bminz;
        if (bmaxx > gmaxx) gmaxx = bmaxx;
        if (bmaxz > gmaxz) gmaxz = bmaxz;

        if (vcount >= 3u) {
            int32_t x0 = verts[0], z0 = verts[1];
            int32_t x1 = verts[(vcount - 1u) * 2u + 0u];
            int32_t z1 = verts[(vcount - 1u) * 2u + 1u];
            int32_t dx = x0 - x1, dz = z0 - z1;
            int64_t d2 = (int64_t)dx * (int64_t)dx + (int64_t)dz * (int64_t)dz;
            if (d2 <= eps2) {
                closed[p] = 1u;
            } else if (d2 < self2) {
                FN_CPOLY_ADD_PT(poly, x0, z0);
                closed[p] = 1u;
            }
        }
    }
    a->cmap_min_x = gminx;
    a->cmap_min_z = gminz;
    a->cmap_max_x = gmaxx;
    a->cmap_max_z = gmaxz;

    struct { uint32_t pidx; int32_t x; int32_t z; uint8_t used; } ends[64];
    int ecnt = 0;
    for (uint32_t p = 0u; p < pcount && ecnt + 2 <= 64; ++p) {
        if (closed[p]) continue;
        void *poly = orig_polys[p];
        if (!poly) continue;
        int32_t *verts = (int32_t *)RD32(poly, 0x00u);
        uint32_t vcount = RD32(poly, 0x04u);
        if (!verts || vcount < 3u || vcount > 512u) continue;
        ends[ecnt].pidx = p; ends[ecnt].x = verts[0]; ends[ecnt].z = verts[1]; ends[ecnt].used = 0u; ecnt++;
        ends[ecnt].pidx = p; ends[ecnt].x = verts[(vcount - 1u) * 2u]; ends[ecnt].z = verts[(vcount - 1u) * 2u + 1u]; ends[ecnt].used = 0u; ecnt++;
    }

    int64_t passes[2];
    passes[0] = seam2a;
    passes[1] = seam2b;
    for (int pass = 0; pass < 2; ++pass) {
        int64_t lim2 = passes[pass];
        for (int iter = 0; iter < ecnt; ++iter) {
            int bi = -1, bj = -1;
            int64_t bd2 = lim2;
            for (int i = 0; i < ecnt; ++i) {
                if (ends[i].used) continue;
                int nj = -1;
                int64_t nd2 = lim2;
                for (int j = 0; j < ecnt; ++j) {
                    if (i == j || ends[j].used || ends[i].pidx == ends[j].pidx) continue;
                    int32_t dx = ends[i].x - ends[j].x, dz = ends[i].z - ends[j].z;
                    int64_t d2 = (int64_t)dx * (int64_t)dx + (int64_t)dz * (int64_t)dz;
                    if (d2 < nd2) { nd2 = d2; nj = j; }
                }
                if (nj < 0) continue;
                int rk = -1;
                int64_t rd2 = lim2;
                for (int k = 0; k < ecnt; ++k) {
                    if (k == nj || ends[k].used || ends[k].pidx == ends[nj].pidx) continue;
                    int32_t dx = ends[nj].x - ends[k].x, dz = ends[nj].z - ends[k].z;
                    int64_t d2 = (int64_t)dx * (int64_t)dx + (int64_t)dz * (int64_t)dz;
                    if (d2 < rd2) { rd2 = d2; rk = k; }
                }
                if (rk == i && nd2 < bd2) { bd2 = nd2; bi = i; bj = nj; }
            }
            if (bi < 0) break;
            ends[bi].used = 1u;
            ends[bj].used = 1u;
            if (bd2 > eps2) ng_push_bridge_poly(cmap, ends[bi].x, ends[bi].z, ends[bj].x, ends[bj].z);
        }
    }
}

static NOINLINE void ng_relocate_stuck_ai(NgageArcadeState *a, int ai_idx, void *spawn_tbl) {
    void *veh = a->ai_vehs[ai_idx];
    void *ctrl = a->ai_ctrls[ai_idx];
    if (!veh || !spawn_tbl) return;
    uint32_t kind = a->is_alien ? 1u : 0u;
    void *hdr = (void *)RD32(spawn_tbl, kind << 2u);
    if (!hdr) return;
    int32_t *coords = (int32_t *)RD32(hdr, 0x00u);
    uint32_t count = RD32(hdr, 0x04u);
    if (!coords || count == 0u || count > 64u) return;

    int32_t cur_x = (int32_t)RD32(veh, 0x1B0u);
    int32_t cur_z = (int32_t)RD32(veh, 0x1B4u);
    int32_t px = a->player_veh ? (int32_t)RD32(a->player_veh, 0x1B0u) : cur_x;
    int32_t pz = a->player_veh ? (int32_t)RD32(a->player_veh, 0x1B4u) : cur_z;

    const int64_t occ2  = (int64_t)(4 << 16) * (int64_t)(4 << 16);
    const int64_t same2 = (int64_t)(10 << 16) * (int64_t)(10 << 16);
    int best_free = -1, best_any = 0;
    int64_t best_free_d2 = -1, best_any_d2 = -1;

    for (uint32_t i = 0u; i < count; ++i) {
        int32_t sx = coords[i * 2u + 0u];
        int32_t sz = coords[i * 2u + 1u];
        int32_t pdx = sx - px, pdz = sz - pz;
        int64_t pd2 = (int64_t)pdx * (int64_t)pdx + (int64_t)pdz * (int64_t)pdz;
        int32_t cdx = sx - cur_x, cdz = sz - cur_z;
        int64_t cd2 = (int64_t)cdx * (int64_t)cdx + (int64_t)cdz * (int64_t)cdz;

        if (pd2 > best_any_d2) { best_any_d2 = pd2; best_any = (int)i; }
        int occupied = (cd2 < same2);
        for (int k = 0; !occupied && k < (int)a->ai_count && k < ARC_MAX_AI; ++k) {
            if (k == ai_idx) continue;
            void *av = a->ai_vehs[k];
            if (!av || RD32(av, 0x1F8u) == 0u) continue;
            int32_t adx = sx - (int32_t)RD32(av, 0x1B0u);
            int32_t adz = sz - (int32_t)RD32(av, 0x1B4u);
            if ((int64_t)adx * (int64_t)adx + (int64_t)adz * (int64_t)adz < occ2) occupied = 1;
        }
        if (!occupied && pd2 > best_free_d2) { best_free_d2 = pd2; best_free = (int)i; }
    }

    int pick = (best_free >= 0) ? best_free : best_any;
    int32_t bx = coords[(uint32_t)pick * 2u + 0u];
    int32_t bz = coords[(uint32_t)pick * 2u + 1u];
    WR32(veh, 0x1B0u, (uint32_t)bx);
    WR32(veh, 0x1B4u, (uint32_t)bz);
    WR32(veh, 0x204u, 0u);
    WR32(veh, 0x208u, 0u);
    WR32(veh, 0x20Cu, 0u);
    if (ctrl) {
        WR32(ctrl, 0x0Cu, (uint32_t)bx);
        WR32(ctrl, 0x10u, (uint32_t)bz);
    }
    a->ai_anchor_x[ai_idx] = bx;
    a->ai_anchor_z[ai_idx] = bz;
    a->ai_stuck_ms[ai_idx] = 0u;
}

static NOINLINE void ng_monitor_stuck_ai(NgageArcadeState *a, void *gs, uint32_t dt) {
    a->ai_check_acc_ms += dt;
    if (a->ai_check_acc_ms < 500u) return;
    uint32_t step = a->ai_check_acc_ms;
    a->ai_check_acc_ms = 0u;
    void *spawn_tbl = (void *)RD32(gs, 0x34u);
    if (!spawn_tbl) return;

    int have_p = (a->player_veh != (void *)0);
    int32_t px = have_p ? (int32_t)RD32(a->player_veh, 0x1B0u) : 0;
    int32_t pz = have_p ? (int32_t)RD32(a->player_veh, 0x1B4u) : 0;

    for (int i = 0; i < (int)a->ai_count && i < ARC_MAX_AI; ++i) {
        void *veh = a->ai_vehs[i];
        if (!veh) continue;
        if (RD32(veh, 0x1F8u) == 0u) {
            a->ai_anchor_x[i] = 0;
            a->ai_anchor_z[i] = 0;
            a->ai_stuck_ms[i] = 0u;
            continue;
        }
        void *cmap = (void *)RD32(veh, 0x1D0u);
        if (cmap) ng_weld_arena_walls(a, cmap);

        int32_t ax = (int32_t)RD32(veh, 0x1B0u);
        int32_t az = (int32_t)RD32(veh, 0x1B4u);
        if (a->cmap_welded &&
            (ax < a->cmap_min_x || ax > a->cmap_max_x ||
             az < a->cmap_min_z || az > a->cmap_max_z)) {
            ng_relocate_stuck_ai(a, i, spawn_tbl);
            continue;
        }
        if (a->ai_anchor_x[i] == 0 && a->ai_anchor_z[i] == 0) {
            a->ai_anchor_x[i] = ax;
            a->ai_anchor_z[i] = az;
            a->ai_stuck_ms[i] = 0u;
            continue;
        }
        int32_t dx = ax - a->ai_anchor_x[i]; if (dx < 0) dx = -dx;
        int32_t dz = az - a->ai_anchor_z[i]; if (dz < 0) dz = -dz;
        if (dx > (2 << 16) || dz > (2 << 16)) {
            a->ai_anchor_x[i] = ax;
            a->ai_anchor_z[i] = az;
            a->ai_stuck_ms[i] = 0u;
        } else {
            a->ai_stuck_ms[i] += step;
            if (a->ai_stuck_ms[i] >= 6500u) {
                if (have_p && cmap && ng_seg_crosses_wall(cmap, ax, az, px, pz)) {
                    ng_relocate_stuck_ai(a, i, spawn_tbl);
                } else {
                    a->ai_stuck_ms[i] = 3000u;
                }
            }
        }
    }
}

/* Hook 15: AfoVehicle::update vtable[0xE8] (0x1000DC08) anti-wall-tunnel guard */
void ngage_veh_collide_step(void *veh) {
    if (!veh) return;
    void *vt = (void *)RD32(veh, 0x24u);
    void (*orig)(void *) = vt ? (void (*)(void *))RD32(vt, 0xE8u) : (void (*)(void *))0;
    if (!orig) return;

    void *cmap = (void *)RD32(veh, 0x1D0u);
    NgageArcadeState *a = get_arc();
    if (a && cmap && cmap != a->cmap_welded) {
        ng_weld_arena_walls(a, cmap);
    }

    int32_t old_x = (int32_t)RD32(veh, 0x1B0u);
    int32_t old_z = (int32_t)RD32(veh, 0x1B4u);
    orig(veh);
    if (!cmap) return;

    int32_t new_x = (int32_t)RD32(veh, 0x1B0u);
    int32_t new_z = (int32_t)RD32(veh, 0x1B4u);
    if (ng_seg_crosses_wall(cmap, old_x, old_z, new_x, new_z)) {
        WR32(veh, 0x1B0u, (uint32_t)old_x);
        WR32(veh, 0x1B4u, (uint32_t)old_z);
        int32_t push[2] = { 0, 0 };
        uint32_t (*rad_fn)(void *) = (uint32_t (*)(void *))RD32(vt, 0x104u);
        uint32_t rad = rad_fn ? rad_fn(veh) : 0x00030000u;
        if (FN_CMAP_COLLIDE(cmap, (void *)((uintptr_t)veh + 0x1B0u), rad, push) != 0u) {
            int32_t px = old_x + push[0];
            int32_t pz = old_z + push[1];
            if (!ng_seg_crosses_wall(cmap, old_x, old_z, px, pz)) {
                WR32(veh, 0x1B0u, (uint32_t)px);
                WR32(veh, 0x1B4u, (uint32_t)pz);
            }
        }
    }
}

/* Hook 16: AfoVehicle::update vtable[0xFC] (0x1000DC1C) anti-wall-tunnel guard */
void ngage_veh_move_step(void *veh) {
    if (!veh) return;
    void *vt = (void *)RD32(veh, 0x24u);
    void (*orig)(void *) = vt ? (void (*)(void *))RD32(vt, 0xFCu) : (void (*)(void *))0;
    if (!orig) return;

    void *cmap = (void *)RD32(veh, 0x1D0u);
    int32_t old_x = (int32_t)RD32(veh, 0x1B0u);
    int32_t old_z = (int32_t)RD32(veh, 0x1B4u);
    orig(veh);
    if (!cmap) return;

    int32_t new_x = (int32_t)RD32(veh, 0x1B0u);
    int32_t new_z = (int32_t)RD32(veh, 0x1B4u);
    if (ng_seg_crosses_wall(cmap, old_x, old_z, new_x, new_z)) {
        if (!ng_seg_crosses_wall(cmap, old_x, old_z, new_x, old_z)) {
            WR32(veh, 0x1B0u, (uint32_t)new_x);
            WR32(veh, 0x1B4u, (uint32_t)old_z);
        } else if (!ng_seg_crosses_wall(cmap, old_x, old_z, old_x, new_z)) {
            WR32(veh, 0x1B0u, (uint32_t)old_x);
            WR32(veh, 0x1B4u, (uint32_t)new_z);
        } else {
            WR32(veh, 0x1B0u, (uint32_t)old_x);
            WR32(veh, 0x1B4u, (uint32_t)old_z);
            WR32(veh, 0x204u, 0u);
            WR32(veh, 0x208u, 0u);
        }
    }
}

/* Hook 6: AfoGameScreen::onTick (vtable 0x100E90B4) */
void ngage_gamescreen_ontick(void *gs) {
    NgageArcadeState *a = get_arc();
    if (!a || !gs) { FN_GS_ONTICK(gs); return; }

    /* Compute bounded dt_ms from XFcCore::getTick() */
    uint32_t now = FN_GET_TICK();
    uint32_t dt = (a->last_tick_ms != 0u && now >= a->last_tick_ms) ? (now - a->last_tick_ms) : 33u;
    if (dt == 0u) dt = 33u;
    if (dt > 100u) dt = 100u;
    a->last_tick_ms = now;

    /* Deferred safe transitions */
    if (a->pending_stage_advance) { do_stage_advance(a); return; }
    if (a->pending_return_menu)   { do_return_menu(a); return; }

    /* Frozen modal phase (Continue / Results / Initials / Top 10) */
    if (a->active && a->phase >= PHASE_CONTINUE) {
        if (a->phase == PHASE_CONTINUE) {
            a->continue_ms -= (int32_t)dt;
            if (a->continue_ms <= 0) {
                a->continue_ms = 0;
                compute_results(a);
                a->phase = PHASE_RESULTS;
            }
        }
        return;
    }

    /* 1v1 Multiplayer authoritative end-of-match guard */
    void *gstate = (void *)RD32(gs, 0x40u);
    if (gstate && RD32(gstate, 0xACu) == 2u) {
        void *scene = (void *)RD32(gs, 0x14u);
        uint32_t p_nid = RD32(gs, 0x70u);
        void *lctrl = (void *)RD32(gs, 0x58u);
        void *mstate = (void *)RD32(gs, 0x6Cu);
        uint32_t gs_st = RD32(gs, 0x08u);
        void *lveh = (void *)0, *rveh = (void *)0;
        if (scene) {
            uint32_t cap = RD32(scene, 0x08u);
            void *nodes = (void *)RD32(scene, 0x0Cu);
            if (nodes && p_nid < cap) lveh = (void *)RD32(nodes, p_nid << 2u);
        }
        if (lctrl) rveh = (void *)RD32(lctrl, 0x2B4u);
        if (lveh && rveh && mstate) {
            uint32_t lk = RD32(lveh, 0x210u);
            uint32_t rk = RD32(rveh, 0x210u);
            uint32_t klim = RD32(mstate, 0x34u);
            a->mp_last_local_kills = lk;
            a->mp_last_remote_kills = rk;
            if (klim > 0u && (lk >= klim || rk >= klim)) {
                WR32(lctrl, 0x2B0u, 0u);
                a->mp_match_ending = 1u;
            }
            if (gs_st == 4u || gs_st == 5u || gs_st == 6u) {
                a->mp_match_ending = 1u;
                if (lk > rk) { a->mp_end_won = 1u; if (gs_st == 5u) WR32(gs, 0x08u, 4u); }
                else if (lk < rk) { a->mp_end_won = 0u; if (gs_st == 4u) WR32(gs, 0x08u, 5u); }
            }
        }
    }

    if (a->active && a->in_gameplay) {
        void *mstate = (void *)RD32(gs, 0x6Cu);
        if (mstate) {
            WR32(mstate, 0x24u, 0u);
            WR32(mstate, 0x18u, 0u);
            WR32(mstate, 0x28u, 0u);
        }
        if (!a->enemies_spawned && RD32(gs, 0x74u) != 0u) {
            spawn_arena_enemies(a, gs);
        } else if (a->phase == PHASE_PLAYING && a->enemies_spawned) {
            ng_monitor_stuck_ai(a, gs, dt);
        }
        if (a->player_veh && a->invuln_ms > 0u) {
            WR32(a->player_veh, 0x1F8u, 100u);
        }
        if (a->phase == PHASE_PLAYING) {
            a->timer_ms -= (int32_t)dt;
            if (a->timer_ms <= 0) {
                a->timer_ms = 0;
                a->continue_ms = ARC_CONT_COUNTDOWN;
                a->phase = PHASE_CONTINUE;
                return;
            }
            if (a->combo > 0u) {
                if (a->combo_decay_ms > dt) a->combo_decay_ms -= dt;
                else { a->combo_decay_ms = 0u; a->combo = 0u; }
            }
            if (a->invuln_ms > dt) a->invuln_ms -= dt; else a->invuln_ms = 0u;
            if (a->mission_card_ms > dt) a->mission_card_ms -= dt; else a->mission_card_ms = 0u;
            if (a->banner_ms > dt) a->banner_ms -= dt; else a->banner_ms = 0u;
        } else if (a->phase == PHASE_STAGE_CLEAR) {
            if (a->stage_clear_ms > dt) a->stage_clear_ms -= dt;
            else { a->stage_clear_ms = 0u; a->pending_stage_advance = 1u; }
        }
    }
    FN_GS_ONTICK(gs);
}

/* Hook 7: AfoGameScreen::render thunk (vtable 0x100E90C0, r0 = this + 4) */
void ngage_gamescreen_render(void *gs_plus4) {
    NgageArcadeState *a = get_arc();
    if (!a || !a->active) {
        FN_GS_RENDER_THUNK(gs_plus4);
        return;
    }

    int fw = 0, fh = 0;
    if (a->phase >= PHASE_CONTINUE) {
        uint16_t *fb = get_backbuffer(&fw, &fh);
        if (fb && fw >= 176 && fh >= 208) {
            if (a->phase == PHASE_CONTINUE)      render_continue_screen(a, fb, fw, fh);
            else if (a->phase == PHASE_RESULTS)  render_results_screen(a, fb, fw, fh);
            else if (a->phase == PHASE_INITIALS) render_initials_screen(a, fb, fw, fh);
            else if (a->phase == PHASE_TOP10)    render_top10_screen(a, fb, fw, fh, "OK / BACK: MAIN MENU");
        }
        return;
    }

    /* Run native 3D scene + HUD render first */
    FN_GS_RENDER_THUNK(gs_plus4);

    if (!a->in_gameplay) return;
    uint16_t *fb = get_backbuffer(&fw, &fh);
    if (!fb || fw < 176 || fh < 208) return;

    /* 1. Render baked 3-digit (or 2-digit) LED/plasma timer in native TIME cavity (138, 6) */
    int secs = (a->timer_ms + 999);
    secs = (secs > 0) ? (int)u32_divmod((uint32_t)secs, 1000u, (uint32_t *)0) : 0;
    int flash = (secs <= 15 && secs > 0 && ((FN_GET_TICK() >> 8) & 1u));
    fb_fill(fb, fw, fh, 138, 6, 30, 13, 0x0000u);
    if (!flash) {
        if (secs > 99) {
            if (secs > 999) secs = 999;
            uint32_t r1 = 0u, r2 = 0u;
            uint32_t d0 = u32_divmod((uint32_t)secs, 100u, &r1);
            uint32_t d1 = u32_divmod(r1, 10u, &r2);
            void *s3 = a->is_alien ? a->surf_time3_alien : a->surf_time3_army;
            blit_surf_sub(s3, (int)d0 * 9, 0, 9, 13, fb, fw, fh, 139, 6, 1);
            blit_surf_sub(s3, (int)d1 * 9, 0, 9, 13, fb, fw, fh, 148, 6, 1);
            blit_surf_sub(s3, (int)r2 * 9, 0, 9, 13, fb, fw, fh, 157, 6, 1);
        } else {
            uint32_t d1 = 0u;
            uint32_t d0 = u32_divmod((uint32_t)secs, 10u, &d1);
            void *s2 = a->is_alien ? a->surf_time2_alien : a->surf_time2_army;
            blit_surf_sub(s2, (int)d0 * 14, 0, 14, 13, fb, fw, fh, 139, 6, 1);
            blit_surf_sub(s2, (int)d1 * 14, 0, 14, 13, fb, fw, fh, 153, 6, 1);
        }
    }

    /* 2. Beveled bottom Arcade HUD strip (176x12 at y=196) */
    blit_surf_full(a->is_alien ? a->surf_bar_alien : a->surf_bar_army, fb, fw, fh, 0, fh - 12, 0);
    int rem = a->stage_quota - a->stage_kills;
    if (rem < 0) rem = 0;
    int loop_num = (a->stage_idx >> 2) + 1;
    char b1[16], b2[16], b3[16], nb[8];
    str_copy(b1, "S", sizeof(b1)); fmt_u32(nb, (uint32_t)(a->stage_idx + 1), 1); str_cat(b1, nb, sizeof(b1));
    str_cat(b1, " L", sizeof(b1)); fmt_u32(nb, (uint32_t)loop_num, 1); str_cat(b1, nb, sizeof(b1));
    fmt_u32(b2, a->combat_score, 6);
    if (a->combo > 1u) {
        str_copy(b3, "X", sizeof(b3)); fmt_u32(nb, a->combo, 1); str_cat(b3, nb, sizeof(b3));
        str_cat(b3, " L:", sizeof(b3)); fmt_u32(nb, (uint32_t)rem, 2); str_cat(b3, nb, sizeof(b3));
    } else {
        str_copy(b3, "L:", sizeof(b3)); fmt_u32(nb, (uint32_t)rem, 2); str_cat(b3, nb, sizeof(b3));
        str_cat(b3, " /", sizeof(b3)); fmt_u32(nb, (uint32_t)(a->continues_used + 1), 1); str_cat(b3, nb, sizeof(b3));
    }
    int ty = fh - 10;
    draw_text_c(&a->font_small, fb, fw, fh, 29,  ty, b1, a->is_alien ? 0x07FFu : 0x3FE0u, 1);
    draw_text_c(&a->font_small, fb, fw, fh, 91,  ty, b2, 0xFFE0u, 1);
    draw_text_c(&a->font_small, fb, fw, fh, 149, ty, b3, 0xFFFFu, 1);

    /* 3. Mission Card (first 3.2s) */
    if (a->mission_card_ms > 0u && a->phase == PHASE_PLAYING) {
        render_mission_card(a, fb, fw, fh);
    }

    /* 4. Beveled Event Banner */
    if (a->banner_ms > 0u && a->banner_text[0]) {
        int bx = (fw - 168) >> 1;
        int by = fh - 30;
        blit_surf_full(a->surf_banner, fb, fw, fh, bx, by, 1);
        draw_text_c(&a->font_small, fb, fw, fh, fw >> 1, by + 4, a->banner_text, 0xFFE0u, 1);
    }
}

/* Hook 8: Enemy kill HUD message (called at 0x1000E1E0) */
void ngage_hud_kill_msg(void *hud, const char *msg, uint32_t a2, uint32_t a3) {
    NgageArcadeState *a = get_arc();
    if (a) {
        ensure_extra_voices(a);
        void *snd = FN_GET_SOUNDMGR();
        if (snd) {
            if (a->is_alien) {
                static const uint8_t k_ac[3] = { 0x19u, 0x1Du, 0x1Eu };
                uint32_t rem = 0u;
                u32_divmod(a->alien_voice_rr++, 3u, &rem);
                FN_SOUND_PLAY(snd, k_ac[rem], 0x8000u, 0u);
            } else {
                static const uint8_t k_hc[5] = { 0x1Au, 0x20u, 0x1Fu, 0x1Bu, 0x1Cu };
                uint32_t rem = 0u;
                u32_divmod(a->human_voice_rr++, 5u, &rem);
                FN_SOUND_PLAY(snd, k_hc[rem], 0x8000u, 0u);
            }
        }
        if (a->active && a->in_gameplay && a->phase == PHASE_PLAYING) {
            a->kills++;
            a->stage_kills++;
            if (a->combo < 8u) a->combo++;
            a->combo_decay_ms = 5500u;
            uint32_t pts = 500u + (a->combo > 1u ? (uint32_t)(a->combo - 1u) * 250u : 0u);
            a->combat_score += pts;

            a->medbot_rng = a->medbot_rng * 1664525u + 1013904223u;
            uint32_t r100 = 0u;
            u32_divmod(a->medbot_rng >> 16, 100u, &r100);
            if (r100 < 30u && a->player_veh) {
                uint32_t hp = RD32(a->player_veh, 0x1F8u);
                hp += 34u;
                if (hp > 100u) hp = 100u;
                WR32(a->player_veh, 0x1F8u, hp);
                set_banner(a, "MED-BOT! +34% REPAIR", 1400u);
            }
            if (a->stage_kills >= a->stage_quota) {
                trigger_stage_clear(a);
            }
            return; /* Suppress overlapping campaign HUD string */
        }
    }
    FN_HUD_MSG(hud, msg, a2, a3);
}

/* Hook 9: Open-arena enemy auto-respawn (called at 0x1000DE2C) */
uint32_t ngage_veh_is_friendly(void *veh) {
    NgageArcadeState *a = get_arc();
    if (a && a->active && a->in_gameplay && a->phase == PHASE_PLAYING) {
        return 1u;
    }
    return FN_VEH_IS_FRIENDLY(veh);
}

/* Hook 10: Furthest-from-player enemy respawn (called at 0x1000DE74) */
void ngage_spawn_furthest(void *tbl, uint32_t kind, void *out_pos) {
    NgageArcadeState *a = get_arc();
    if (a && a->active && a->in_gameplay && a->player_veh && tbl && out_pos && kind <= 5u) {
        void *lhdr = (void *)RD32(tbl, kind << 2u);
        if (lhdr) {
            void *coords = (void *)RD32(lhdr, 0x00u);
            uint32_t cnt = RD32(lhdr, 0x04u);
            if (coords && cnt > 0u && cnt <= 64u) {
                /* Shift right by 12 so squared distance fits cleanly in uint32_t (no 64-bit mul) */
                int32_t px = ((int32_t)RD32(a->player_veh, 0x1B0u)) >> 12;
                int32_t pz = ((int32_t)RD32(a->player_veh, 0x1B4u)) >> 12;
                int best_any = 0, best_free = -1;
                uint32_t best_any_d2 = 0u, best_free_d2 = 0u;
                for (uint32_t i = 0; i < cnt; ++i) {
                    int32_t sx = ((int32_t)RD32(coords, (i << 3u) + 0u)) >> 12;
                    int32_t sz = ((int32_t)RD32(coords, (i << 3u) + 4u)) >> 12;
                    int32_t dx = sx - px, dz = sz - pz;
                    uint32_t d2 = (uint32_t)(dx * dx + dz * dz);
                    if (d2 >= best_any_d2) { best_any_d2 = d2; best_any = (int)i; }
                    int occ = 0;
                    for (int k = 0; k < (int)a->ai_count && k < ARC_MAX_AI; ++k) {
                        void *av = a->ai_vehs[k];
                        if (!av || RD32(av, 0x1F8u) == 0u) continue;
                        int32_t ax = ((int32_t)RD32(av, 0x1B0u)) >> 12;
                        int32_t az = ((int32_t)RD32(av, 0x1B4u)) >> 12;
                        int32_t adx = sx - ax, adz = sz - az;
                        if ((uint32_t)(adx * adx + adz * adz) < (64u * 64u)) { occ = 1; break; }
                    }
                    if (!occ && d2 >= best_free_d2) { best_free_d2 = d2; best_free = (int)i; }
                }
                uint32_t pick = (uint32_t)((best_free >= 0) ? best_free : best_any);
                WR32(out_pos, 0u, RD32(coords, (pick << 3u) + 0u));
                WR32(out_pos, 4u, RD32(coords, (pick << 3u) + 4u));
                return;
            }
        }
    }
    FN_SPAWN_NEXT_PT(tbl, kind, out_pos);
}

/* Hook 11: Player Arcade respawn on lethal hit while timer > 0 (called at 0x1000C908) */
void ngage_veh_take_damage(void *veh, void *attacker, uint32_t dmg, uint32_t a3) {
    NgageArcadeState *a = get_arc();
    if (a && a->active && a->in_gameplay && a->phase == PHASE_PLAYING && a->timer_ms > 0 && veh) {
        int is_p = (veh == a->player_veh) || (FN_VEH_IS_PLAYER(veh) != 0u);
        if (is_p) {
            a->player_veh = veh;
            if (a->invuln_ms > 0u) return;
            uint32_t cur_hp = RD32(veh, 0x1F8u);
            FN_VEH_CALC_DMG(veh, dmg);
            uint32_t new_hp = RD32(veh, 0x1F8u);
            if (new_hp > 0u) {
                WR32(veh, 0x1F8u, cur_hp);
                FN_VEH_TAKE_DMG(veh, attacker, dmg, a3);
                return;
            }
            /* Lethal hit: respawn player cleanly */
            WR32(veh, 0x1F8u, 100u);
            a->deaths++;
            a->combo = 0u;
            a->invuln_ms = 2500u;
            void *snd = FN_GET_SOUNDMGR();
            if (snd) FN_SOUND_PLAY(snd, 0x10u, 0x8000u, 0u);
            void *stbl = (void *)RD32(veh, 0x1ECu);
            if (stbl) FN_SPAWN_NEXT_PT(stbl, a->is_alien ? 0u : 1u, (void *)((uintptr_t)veh + 0x1B0u));
            set_banner(a, "VEHICLE DESTROYED! RESPAWN", 1800u);
            return;
        }
    }
    FN_VEH_TAKE_DMG(veh, attacker, dmg, a3);
}

/* Hook 12: In-place O(N) AfoGroundPlane tile-hole flood-fill (called at 0x10016D6C) */
void ngage_ground_render(void *ground, void *a1, void *a2) {
    NgageArcadeState *a = get_arc();
    if (a && ground && ground != a->ground_patched) {
        a->ground_patched = ground;
        volatile uint32_t *ids = (volatile uint32_t *)((uintptr_t)ground + 0x000Cu);
        volatile uint32_t *pxs = (volatile uint32_t *)((uintptr_t)ground + 0x240Cu);
        uint32_t fb_id = 0u, fb_px = 0u;
        for (int i = 0; i < 48 * 48; ++i) {
            if (ids[i] != 0u && pxs[i] != 0u) { fb_id = ids[i]; fb_px = pxs[i]; break; }
        }
        if (fb_px != 0u) {
            /* Forward sweep (propagate from top & left neighbors) */
            for (int tx = 0; tx < 48; ++tx) {
                for (int tz = 0; tz < 48; ++tz) {
                    int idx = tx * 48 + tz;
                    if (ids[idx] != 0u && pxs[idx] != 0u) continue;
                    if (tz > 0 && ids[idx - 1] != 0u && pxs[idx - 1] != 0u) {
                        ids[idx] = ids[idx - 1]; pxs[idx] = pxs[idx - 1];
                    } else if (tx > 0 && ids[idx - 48] != 0u && pxs[idx - 48] != 0u) {
                        ids[idx] = ids[idx - 48]; pxs[idx] = pxs[idx - 48];
                    }
                }
            }
            /* Backward sweep (propagate from bottom & right neighbors, fallback for corners) */
            for (int tx = 47; tx >= 0; --tx) {
                for (int tz = 47; tz >= 0; --tz) {
                    int idx = tx * 48 + tz;
                    if (ids[idx] != 0u && pxs[idx] != 0u) continue;
                    if (tz < 47 && ids[idx + 1] != 0u && pxs[idx + 1] != 0u) {
                        ids[idx] = ids[idx + 1]; pxs[idx] = pxs[idx + 1];
                    } else if (tx < 47 && ids[idx + 48] != 0u && pxs[idx + 48] != 0u) {
                        ids[idx] = ids[idx + 48]; pxs[idx] = pxs[idx + 48];
                    } else {
                        ids[idx] = fb_id; pxs[idx] = fb_px;
                    }
                }
            }
        }
    }
    FN_GROUND_RENDER(ground, a1, a2);
}

/* Hook 13: Feed ENEMIES LEFT (15 -> 0) into native top-left KILLS box (called at 0x10024344) */
void ngage_hud_kills_digits(void *self, void *surf, int32_t x, int32_t y, uint32_t val) {
    NgageArcadeState *a = get_arc();
    if (a && a->active && a->in_gameplay) {
        int32_t rem = a->stage_quota - a->stage_kills;
        val = (rem > 0) ? (uint32_t)rem : 0u;
    }
    FN_HUD_DIGITS(self, surf, x, y, val);
}

/* Hook 14: OPTIONS -> High Scores renders baked Arcade Top 10 (called from 0x100DAC04) */
void ngage_rankings_render(void *self) {
    (void)self;
    NgageArcadeState *a = get_arc();
    if (!a) return;
    ensure_gfx_loaded(a);
    int fw = 0, fh = 0;
    uint16_t *fb = get_backbuffer(&fw, &fh);
    if (fb && fw >= 176 && fh >= 208) {
        render_top10_screen(a, fb, fw, fh, "BACK: OPTIONS MENU");
    }
}

/* Hook 15: MP 1v1 end-of-match disconnect & winner fix */
void ngage_net_disconnect(void *net) {
    NgageArcadeState *a = get_arc();
    if (a && a->mp_match_ending) return;
    FN_NET_DISCONNECT(net);
}

void ngage_end_screen_init(void *end_scr) {
    NgageArcadeState *a = get_arc();
    if (a && end_scr) {
        void *gstate = FN_GET_GAMESTATE();
        if (gstate && RD32(gstate, 0xACu) == 2u) {
            void *mstate = (void *)RD32(end_scr, 0x20u);
            if (mstate) {
                if (a->mp_last_local_kills > a->mp_last_remote_kills) WR32(mstate, 0x18u, 1u);
                else if (a->mp_last_local_kills < a->mp_last_remote_kills) WR32(mstate, 0x18u, 0u);
            }
            a->mp_match_ending = 0u;
        }
    }
    FN_ENDSCR_INIT(end_scr);
}

/* Hook 16: Sanitize AfoResourceManager pool free-list after XFcScene::clear (for endless stages) */
void *ngage_res_load(void *self, uint32_t id) {
    if (self) {
        void *scene = (void *)RD32(self, 0x00u);
        if (scene) {
            uint32_t cap = RD32(scene, 0x08u);
            void *nodes  = (void *)RD32(scene, 0x0Cu);
            void *entry  = FN_RES_FIND(self, id);
            if (entry && nodes && cap > 0u) {
                void *list = (void *)((uintptr_t)entry + 0x24u);
                for (int guard = 0; guard < 64; ++guard) {
                    void *iter = FN_LIST_BEGIN(list);
                    if (!iter) break;
                    void *it_slot = iter;
                    if (FN_ITER_VALID(&it_slot) == 0u) break;
                    void *ent = FN_ITER_GET(&it_slot);
                    int valid = 0;
                    if (ent) {
                        uint32_t nid = RD32(ent, 0x04u);
                        if (nid < cap && (void *)RD32(nodes, nid << 2u) == ent) valid = 1;
                    }
                    if (valid) break;
                    FN_LIST_ERASE(list, &it_slot, 1u);
                }
            }
        }
    }
    return FN_RES_LOAD(self, id);
}

/* Hook 17: No-op helper for disabling Campaign rankings.dat / autosave.dat */
uint32_t ngage_noop_ret0(void) {
    return 0u;
}

/* Hook 18: AfoScreenMgr::onEvent ev=0x09 (skip Campaign Briefing -> sync Stage 1 -> LoadLevel) */
__attribute__((naked))
void ngage_on_event_09_asm(void) {
    /* Runs inside AfoScreenMgr::onEvent stack frame; r5=smgr, r4=ev=9.
     * Branch directly to ev=0x0A (0x100131E4 AfoLoadLevelScreen); our ngage_load_level_init
     * hook initializes gstate (level_id, mission_idx, ready=1, lives=99) before loading .xff! */
    __asm__ volatile("b 0x100131E4");
}
