import random
from ai.action_parser import parse_player_action
from core.config import BATTLE_CFG
from core.enums import EquipSlot, HealthStatus, StatType
from core.models import GameState, RollBreakdown, SubActionPlan


class DiceRoller:
    def __init__(self, seed: int | None = None) -> None:
        self._rng = random.Random(seed)

    def d20(self) -> int:
        return self._rng.randint(1, 20)

    def d50(self) -> int:
        return self._rng.randint(1, 50)

    def d100(self) -> int:
        return self._rng.randint(1, 100)

    def randint(self, low: int, high: int) -> int:
        return self._rng.randint(low, high)

    def uniform(self, low: float, high: float) -> float:
        return self._rng.uniform(low, high)


def _evaluate_partner_contribution(state: GameState, plan: SubActionPlan) -> tuple[int, str]:
    alive_mates = [m for m in state.squad if m.status != HealthStatus.DEAD]
    if not alive_mates:
        return -1, "分隊員が全滅し孤立（-1）"

    rationale = f"[{plan.partner_note}] " if plan.partner_note else ""
    if plan.partner_name:
        matched = [m for m in alive_mates if m.name in plan.partner_name or plan.partner_name in m.name]
        if matched:
            m = matched[0]
            if m.status == HealthStatus.HEAVY_INJURY:
                return -1, f"{rationale}{m.name}は重傷で連携乱れ（-1）"
            # 指名連携の基本値を +1 底上げ（新兵でも健康なら +2、特性一致で最大 +4）
            bonus = m.skill + (2 if m.status == HealthStatus.HEALTHY else 1)
            if "鍛冶" in m.trait and plan.stat_used in (StatType.SHIELD, StatType.SPEAR):
                bonus += 1
            elif "猟師" in m.trait and plan.stat_used in (StatType.OBSERVE, StatType.TACTICS):
                bonus += 1
            elif "古参" in m.trait and plan.stat_used in (StatType.SHIELD, StatType.ENDURANCE, StatType.COMMAND):
                bonus += 1
            elif "盾の扱い" in m.trait and plan.stat_used == StatType.SHIELD:
                bonus += 1
            if m.weapon_wear >= 75:
                bonus = max(1, bonus - 1)
            bonus = min(4, bonus)
            return bonus, f"{rationale}{m.name}（練度{m.skill}・{m.status.value}）と連携（+{bonus}）"

    if any(kw in plan.raw_text for kw in ["分隊", "仲間", "みんな", "全員", "左右", "隣", "隊列"]):
        healthy_cnt = sum(1 for m in alive_mates if m.status == HealthStatus.HEALTHY)
        avg_skill = sum(m.skill for m in alive_mates) // len(alive_mates)
        bonus = min(3, avg_skill + (2 if healthy_cnt >= 3 else 1))
        return bonus, f"{rationale}分隊全体（健常{healthy_cnt}名）で連携（+{bonus}）"

    return 0, plan.partner_note


def _evaluate_enemy_resistance(state: GameState, plan: SubActionPlan) -> tuple[int, str]:
    alive_enemies = [e for e in state.campaign.sector.enemy_squad if e.status != HealthStatus.DEAD]
    if not alive_enemies:
        return plan.enemy_dc_mod, ""

    target = alive_enemies[0]
    if plan.enemy_note:
        for e in alive_enemies:
            if plan.enemy_note in e.label or e.label in plan.enemy_note:
                target = e
                break

    dc_mod = target.skill + plan.enemy_dc_mod
    if target.status == HealthStatus.HEAVY_INJURY:
        dc_mod -= 2
    elif target.status == HealthStatus.LIGHT_INJURY:
        dc_mod -= 1
    if "大盾" in target.weapon or "タワーシールド" in target.weapon:
        dc_mod += 1

    unrealistic_str = f" / 無茶補正+{plan.enemy_dc_mod}" if plan.enemy_dc_mod > 0 else ""
    note = f"対峙:{target.label}（練度{target.skill}・{target.status.value}{unrealistic_str} / 目標DC{dc_mod:+d}）"
    return dc_mod, note


def split_and_assess_actions(state: GameState, action_text: str) -> list[SubActionPlan]:
    plans = parse_player_action(state, action_text)
    for plan in plans:
        sq_bonus, p_note = _evaluate_partner_contribution(state, plan)
        en_mod, e_note = _evaluate_enemy_resistance(state, plan)
        plan.squad_bonus = sq_bonus
        plan.partner_note = p_note
        plan.enemy_dc_mod = en_mod
        plan.enemy_note = e_note
    return plans


def evaluate_sub_action(
    roller: DiceRoller,
    state: GameState,
    plan: SubActionPlan,
    order_dc_penalty: int = 0,
) -> RollBreakdown:
    p = state.player
    c = state.campaign

    raw = roller.d20()
    stat_val = p.stats.get(plan.stat_used, 0)

    morale_mod = 1 if c.morale >= 75 else (-2 if c.morale <= 30 else (-1 if c.morale <= 45 else 0))
    fatigue_pen = -(p.fatigue // 30)

    injury_pen = 0
    if p.status == HealthStatus.LIGHT_INJURY:
        injury_pen -= 2
    elif p.status == HealthStatus.HEAVY_INJURY:
        injury_pen -= 5
    if p.off_balance:
        injury_pen -= 4

    shield_eq = p.equipment.get(EquipSlot.SHIELD)
    weapon_eq = p.equipment.get(EquipSlot.MAIN_WEAPON)
    equip_pen = 0
    if shield_eq and (shield_eq.broken or shield_eq.wear >= 85):
        equip_pen -= 2
    if weapon_eq and (weapon_eq.broken or weapon_eq.wear >= 85):
        equip_pen -= 2

    # 敵の戦術対策は直近2ターンのタグのみ判定し、防御・装備回収は対策対象外にする
    exempt_tags = {"通常戦列維持", "盾壁防御", "持久防衛", "装備回収"}
    recent_same = sum(
        1 for tag in c.used_tactics[-2:] if tag == plan.tactic_tag and tag not in exempt_tags
    )
    anti_tactic_pen = min(2, recent_same * 2)

    target_dc = BATTLE_CFG.base_dc + plan.enemy_dc_mod + order_dc_penalty + anti_tactic_pen
    total = raw + stat_val + plan.squad_bonus + plan.tactic_bonus + morale_mod + fatigue_pen + injury_pen + equip_pen

    success = total >= target_dc
    friction = (target_dc - BATTLE_CFG.friction_band) <= total < (target_dc + 2)

    return RollBreakdown(
        sub_action=plan.raw_text,
        stat_used=plan.stat_used,
        tactic_tag=plan.tactic_tag,
        raw=raw,
        stat=stat_val,
        squad=plan.squad_bonus,
        tactic=plan.tactic_bonus,
        morale_mod=morale_mod,
        fatigue=fatigue_pen,
        injury=injury_pen,
        shield=equip_pen,
        anti_tactic_pen=anti_tactic_pen,
        total=total,
        target_dc=target_dc,
        success=success,
        friction=friction,
        partner_note=plan.partner_note,
        enemy_note=plan.enemy_note,
    )
