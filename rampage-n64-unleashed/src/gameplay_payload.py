"""Spec 3 + Spec 5 MIPS R4300i assembly payloads: Gameplay Modifiers.

Implements:
  - S5-H4: Cave_DamageScalingCurve (Arcade survival-timer curve: VANILLA/PER CITY/MILD/OFF @ 0x8004B7C8)
  - S5-H5: Cave_CityStartDmgReset  (Reset player+0x2C on every city start for PER CITY      @ 0x80039058)
  - H2:    Cave_PvpGround          (Damage Friends OFF: ground punch/grab                   @ 0x80048F98)
  - H3:    Cave_PvpAir             (Damage Friends OFF: air kick                            @ 0x8004992C)
  - H5:    Cave_PvpStomp           (Damage Friends OFF: stomp/head-bounce                   @ 0x8004C630)
  - H6:    Cave_PvpProjectile      (Damage Friends OFF: thrown projectile                   @ 0x800557F4)
  - H7:    Cave_PvpGrabEat         (Damage Friends OFF: grab/combo/eat                      @ 0x80057EE8)
  - H8:    Cave_PvpSpecial         (Damage Friends OFF: special/roar                        @ 0x800596D4)
"""

from __future__ import annotations

from .mips_asm import MipsAsm, split_hi_lo
from . import symbols as S


def emit_gameplay_modifier_routines(a: MipsAsm) -> None:
    """Emit all Spec 3 + Spec 5 gameplay modifier routines into `a`."""

    # =========================================================================
    # S5-H4 Target: Cave_DamageScalingCurve (hooked @ 0x8004B7C8 in FUN_8004b724)
    #   Entry: $v0 = *(s32*)(player + 0x2C) >= 0x13ED, $a0 = damage, $a2 = player*.
    #   Clobbers: $at, $t0, $t1, $a0 (output). Preserves $a2, $v0, $sp, $ra, $s*.
    #   Modes (OPT_OFF_DAMAGE_MOD): 0=VANILLA, 1=PER CITY, 2=MILD, 3=OFF.
    # =========================================================================
    a.align(16)
    a.label("Cave_DamageScalingCurve")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$t1", S.OPT_OFF_DAMAGE_MOD, "$t0")

    # 3 = OFF: skip all flat quarter-muncher bonuses -> join @ 0x8004B8B4
    a.addiu("$at", "$zero", 3)
    a.bne("$t1", "$at", "dsc_not_off")
    a.nop()
    a.j(0x8004B8B4)
    a.nop()

    a.label("dsc_not_off")
    # 2 = MILD: halve the 4 flat escalation bonuses
    a.addiu("$at", "$zero", 2)
    a.bne("$t1", "$at", "dsc_vanilla")
    a.nop()

    a.slti("$at", "$v0", 0x19C9)
    a.beqz("$at", "dsc_mild_t2")
    a.nop()
    a.ori("$at", "$zero", 0x4000)
    a.addu("$a0", "$a0", "$at")
    a.j(0x8004B8B4)
    a.nop()

    a.label("dsc_mild_t2")
    a.slti("$at", "$v0", 0x1FA5)
    a.beqz("$at", "dsc_mild_t3")
    a.nop()
    a.ori("$at", "$zero", 0x6000)
    a.addu("$a0", "$a0", "$at")
    a.j(0x8004B8B4)
    a.nop()

    a.label("dsc_mild_t3")
    a.slti("$at", "$v0", 0x26AD)
    a.beqz("$at", "dsc_mild_t4")
    a.nop()
    a.ori("$at", "$zero", 0x7F80)
    a.addu("$a0", "$a0", "$at")
    a.j(0x8004B8B4)
    a.nop()

    a.label("dsc_mild_t4")
    a.ori("$at", "$zero", 0x9800)
    a.addu("$a0", "$a0", "$at")
    a.j(0x8004B8B4)
    a.nop()

    # 0 = VANILLA / 1 = PER CITY (and fallback): replay displaced 0x8004B7C8..0x8004B7D4
    a.label("dsc_vanilla")
    a.slti("$at", "$v0", 0x19C9)
    a.beqz("$at", "dsc_van_hi")
    a.nop()
    a.ori("$at", "$zero", 0x8000)
    a.addu("$a0", "$a0", "$at")
    a.j(0x8004B8B4)
    a.nop()

    a.label("dsc_van_hi")
    a.j(0x8004B7D8)
    a.nop()

    # =========================================================================
    # S5-H5 Target: Cave_CityStartDmgReset (hooked @ 0x80039058 in FUN_80038c50)
    #   Entry: $ra already restored at 0x80039054; leaf tail-return.
    #   If dmg_scaling == 1 (PER CITY), resets *(u32*)(g_players[0..2] + 0x2C) = 0.
    #   Returns via displaced `jr $ra; addiu $sp, $sp, 0x18`.
    # =========================================================================
    a.align(16)
    a.label("Cave_CityStartDmgReset")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$t1", S.OPT_OFF_DAMAGE_MOD, "$t0")
    a.addiu("$at", "$zero", 1)
    a.bne("$t1", "$at", "csdr_ret")
    a.nop()

    a.la("$t0", S.RAM_PLAYERS)
    a.addiu("$t1", "$zero", 3)
    a.label("csdr_loop")
    a.sw("$zero", 0x2C, "$t0")
    a.addiu("$t0", "$t0", S.PLAYER_STRIDE)
    a.addiu("$t1", "$t1", -1)
    a.bnez("$t1", "csdr_loop")
    a.nop()

    a.label("csdr_ret")
    a.jr("$ra")
    a.addiu("$sp", "$sp", 0x18)

    # =========================================================================
    # H2 Target: Cave_PvpGround (hooked @ 0x80048F98 in FUN_80048f4c)
    #   If damage_friends == 0 (OFF, default): jump to 0x80049164 (building/enemy checks).
    #   Else (1 = ON): execute displaced `lhu $t7, 0($s1); sll $t8, $v0, 3` -> 0x80048FA0.
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpGround")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_gnd_on")
    a.nop()
    a.j(0x80049164)
    a.nop()
    a.label("pvp_gnd_on")
    a.lhu("$t7", 0, "$s1")
    a.sll("$t8", "$v0", 3)
    a.j(0x80048FA0)
    a.nop()

    # =========================================================================
    # H3 Target: Cave_PvpAir (hooked @ 0x8004992C in FUN_80049908)
    #   If damage_friends == 0 (OFF, default): jump to 0x80049AD4 (building/enemy checks).
    #   Else (1 = ON): execute displaced `lui $s2, 0x800E; addiu $s2, $s2, -0x4500` -> 0x80049934.
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpAir")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_air_on")
    a.nop()
    a.j(0x80049AD4)
    a.nop()
    a.label("pvp_air_on")
    a.lui("$s2", 0x800E)
    a.addiu("$s2", "$s2", -0x4500)
    a.j(0x80049934)
    a.nop()

    # =========================================================================
    # H5 Target: Cave_PvpStomp (hooked @ 0x8004C630 in FUN_8004c630)
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpStomp")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_stomp_on")
    a.nop()
    a.jr("$ra")
    a.nop()
    a.label("pvp_stomp_on")
    a.lui("$t6", 0x800E)
    a.lhu("$t6", -0x4878, "$t6")
    a.j(0x8004C638)
    a.nop()

    # =========================================================================
    # H6 Target: Cave_PvpProjectile (hooked @ 0x800557F4 in FUN_800557f4)
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpProjectile")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_proj_on")
    a.nop()
    a.jr("$ra")
    a.nop()
    a.label("pvp_proj_on")
    a.addiu("$sp", "$sp", -0x30)
    a.sw("$s4", 0x28, "$sp")
    a.j(0x800557FC)
    a.nop()

    # =========================================================================
    # H7 Target: Cave_PvpGrabEat (hooked @ 0x80057EE8 in FUN_80057ee8)
    #   Clears *(u16*)0x800DBB78 = 0 when returning early (matches vanilla no-hit).
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpGrabEat")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_grab_on")
    a.nop()
    hi_hf, lo_hf = split_hi_lo(S.RAM_PVP_HIT_FLAG)
    a.lui("$at", hi_hf)
    a.sh("$zero", lo_hf, "$at")
    a.jr("$ra")
    a.nop()
    a.label("pvp_grab_on")
    a.addiu("$sp", "$sp", -0x48)
    a.lui("$t6", 0x800E)
    a.j(0x80057EF0)
    a.nop()

    # =========================================================================
    # H8 Target: Cave_PvpSpecial (hooked @ 0x800596D4 in FUN_800596d4)
    # =========================================================================
    a.align(16)
    a.label("Cave_PvpSpecial")
    a.la("$t0", S.RAM_UNLEASHED_OPTS)
    a.lbu("$at", S.OPT_OFF_DMG_FRIENDS, "$t0")
    a.bnez("$at", "pvp_spec_on")
    a.nop()
    a.jr("$ra")
    a.nop()
    a.label("pvp_spec_on")
    a.addiu("$sp", "$sp", -0x38)
    a.sw("$s3", 0x20, "$sp")
    a.j(0x800596DC)
    a.nop()
