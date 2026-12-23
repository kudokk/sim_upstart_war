import random
import re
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

ACTION_CATEGORIES: list[tuple[str, StatType, str, list[str]]] = [
    ("槍撃・白兵突破", StatType.SPEAR, "正面槍撃", ["突撃", "突き", "斬", "殴", "槍", "剣", "踏み込", "薙", "刺", "叩", "払"]),
    ("盾壁防御・隊列維持", StatType.SHIELD, "盾壁防御", ["盾", "防御", "守", "耐え", "固め", "受け", "弾", "壁", "防", "構え"]),
    ("持久戦・泥濘踏破", StatType.ENDURANCE, "持久粘り", ["踏ん張", "粘", "持久", "走", "退", "撤退", "息を整", "耐"]),
    ("戦場観察・弱点看破", StatType.OBSERVE, "弱点看破", ["観察", "見", "探", "隙", "様子", "警戒", "耳", "偵察", "狙"]),
    ("局地戦術・陽動連携", StatType.TACTICS, "陽動連携", ["側面", "陽動", "挟み", "誘導", "牽制", "連携", "罠", "フェイント", "回り込", "足元"]),
    ("分隊指揮・鼓舞統率", StatType.COMMAND, "鼓舞統率", ["指示", "命じ", "叫", "鼓舞", "号令", "合図", "まとめ", "隊列"]),
]

TACTICAL_KEYWORDS: list[tuple[str, int]] = [
    ("大盾", 1),
    ("重ね", 1),
    ("足元", 1),
    ("隙間", 1),
    ("低い姿勢", 1),
    ("陽動", 1),
    ("側面", 1),
    ("牽制", 1),
    ("引きつけ", 1),
    ("泥", 1),
    ("合図", 1),
    ("息を合わせ", 1),
]

def _classify_sub_action(text: str) -> tuple[StatType, str]:
    best_stat = StatType.SPEAR
    best_tag = "通常戦列維持"
    best_score = 0
    for _, stat, tag, keywords in ACTION_CATEGORIES:
        score = sum(1 for kw in keywords if kw in text)
        if score > best_score:
            best_score = score
            best_stat = stat
            best_tag = tag
    return best_stat, best_tag

def _evaluate_partner_contribution(state: GameState, text: str) -> tuple[int, str, str]:
    alive_mates = [m for m in state.squad if m.status != HealthStatus.DEAD]
    if not alive_mates:
        return -1, "", "分隊の仲間が全滅しており孤立している（-1）"

    named = [m for m in alive_mates if m.name in text]
    if named:
        m = named[0]
        if m.status == HealthStatus.HEAVY_INJURY:
            return -1, m.name, f"{m.name}は重傷で動けず連携が乱れた（-1）"
        bonus = m.skill + (1 if m.status == HealthStatus.HEALTHY else 0)
        if "鍛冶" in m.trait and ("盾" in text or "押し" in text or "叩" in text):
            bonus += 1
        elif "猟師" in m.trait and ("観察" in text or "狙" in text or "隙間" in text or "足元" in text):
            bonus += 1
        elif "古参" in m.trait and ("守" in text or "警戒" in text or "退" in text):
            bonus += 1
        elif "盾の扱い" in m.trait and ("盾" in text or "受け" in text):
            bonus += 1
        if m.weapon_wear >= 75:
            bonus = max(0, bonus - 1)
        bonus = min(3, bonus)
        return bonus, m.name, f"{m.name}（練度{m.skill}・{m.status.value}）と連携（+{bonus}）"

    if any(kw in text for kw in ["分隊", "仲間", "みんな", "全員", "左右", "隣"]):
        healthy_cnt = sum(1 for m in alive_mates if m.status == HealthStatus.HEALTHY)
        avg_skill = sum(m.skill for m in alive_mates) // len(alive_mates)
        bonus = min(2, avg_skill + (1 if healthy_cnt >= 3 else 0))
        return bonus, "分隊全体", f"分隊全体（健常{healthy_cnt}名）で連携（+{bonus}）"

    return 0, "", ""

def _evaluate_enemy_resistance(state: GameState, text: str) -> tuple[int, str]:
    alive_enemies = [e for e in state.campaign.sector.enemy_squad if e.status != HealthStatus.DEAD]
    if not alive_enemies:
        return 0, ""

    target = alive_enemies[0]
    for e in alive_enemies:
        arch_base = e.label.split("・")[-1].rstrip("0123456789")
        if arch_base and arch_base in text:
            target = e
            break

    dc_mod = target.skill
    if target.status == HealthStatus.HEAVY_INJURY:
        dc_mod -= 2
    elif target.status == HealthStatus.LIGHT_INJURY:
        dc_mod -= 1
    if "大盾" in target.weapon or "タワーシールド" in target.weapon:
        dc_mod += 1

    note = f"対峙:{target.label}（練度{target.skill}・{target.status.value} / 目標DC{dc_mod:+d}）"
    return dc_mod, note

def split_and_assess_actions(state: GameState, action_text: str) -> list[SubActionPlan]:
    cleaned = action_text.strip()
    if not cleaned:
        cleaned = "大盾を構えて戦列を維持する"

    parts = [p.strip() for p in re.split(r"[、。・]|それから|しつつ|ながら|および|かつ", cleaned) if p.strip()]
    if not parts:
        parts = [cleaned]
    parts = parts[:2]

    plans: list[SubActionPlan] = []
    for part in parts:
        stat_used, tactic_tag = _classify_sub_action(part)
        kw_hits = sum(bonus for kw, bonus in TACTICAL_KEYWORDS if kw in part)
        tactic_bonus = min(2, kw_hits)
        squad_bonus, partner_name, partner_note = _evaluate_partner_contribution(state, part)
        enemy_dc_mod, enemy_note = _evaluate_enemy_resistance(state, part)
        plans.append(
            SubActionPlan(
                raw_text=part,
                stat_used=stat_used,
                tactic_tag=tactic_tag,
                tactic_bonus=tactic_bonus,
                squad_bonus=squad_bonus,
                partner_name=partner_name,
                partner_note=partner_note,
                enemy_dc_mod=enemy_dc_mod,
                enemy_note=enemy_note,
            )
        )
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

    recent_same = sum(1 for tag in c.used_tactics[-4:] if tag == plan.tactic_tag and tag != "通常戦列維持")
    anti_tactic_pen = min(4, recent_same * 2)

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
