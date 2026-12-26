import random
from ai.action_parser import parse_player_action
from core.config import BATTLE_CFG
from core.enums import EquipSlot, HealthStatus, StatType
from core.models import GameState, Player, RollBreakdown, SubActionPlan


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


_COUNTER_PATTERNS: tuple[tuple[tuple[str, ...], tuple[str, ...], str], ...] = (
    (
        ("振りかぶり", "大上段", "叩き割"),
        ("懐", "潜り", "脇", "踏み込", "下から", "胴"),
        "振りかぶりの隙を突く懐潜り(DC-2)",
    ),
    (
        ("足元", "低く", "下段", "腰を落として"),
        ("押し下げ", "踏みつけ", "上から", "上段", "頭", "兜", "叩き落"),
        "前傾姿勢の頭上・槍先制圧(DC-2)",
    ),
    (
        ("投槍", "担ぎ"),
        ("詰め", "踏み込", "潰", "突っ込", "距離"),
        "投擲前の無防備な間合い詰め(DC-2)",
    ),
    (
        ("押し割", "体重を浴びせ", "踏み込"),
        ("受け流", "半身", "いな", "ずらし", "かわ"),
        "突進の勢いを利用する受け流し(DC-2)",
    ),
    (
        ("盾", "重ね", "固め"),
        ("弾", "叩き", "隙間", "外", "横", "牽制"),
        "盾の干渉・隙間を突く崩し(DC-2)",
    ),
)


def _eval_telegraph_counter(target: EnemySoldier, action_text: str) -> tuple[int, str]:
    """敵の予備動作や負傷部位に噛み合ったカウンター行動ならDC軽減と理由を返す"""
    # 1. 負傷部位（右足・左腕など）を直接狙った場合
    if target.status in (HealthStatus.LIGHT_INJURY, HealthStatus.HEAVY_INJURY) and target.injury_detail != "なし":
        part = target.injury_detail.replace("の負傷", "").replace("負傷", "")
        if (part and part in action_text) or any(k in action_text for k in ("傷口", "負傷", "怪我", "弱った", "庇")):
            return -2, f"負傷箇所（{target.injury_detail}）への追撃(DC-2)"

    # 2. 敵の予備動作に対するカウンター照合
    for move_keys, counter_keys, label in _COUNTER_PATTERNS:
        if any(mk in target.next_move for mk in move_keys) and any(ck in action_text for ck in counter_keys):
            return -2, label

    return 0, ""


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
    if target.off_balance:
        dc_mod -= 3  # 体勢崩れ中の敵は絶好の好機（DC-3）
    if "大盾" in target.weapon or "タワーシールド" in target.weapon:
        dc_mod += 1

    counter_mod, counter_note = _eval_telegraph_counter(target, plan.raw_text)
    dc_mod += counter_mod

    status_tags = [target.status.value]
    if target.off_balance:
        status_tags.append("体勢崩れ")
    if counter_note:
        status_tags.append(counter_note)
    unrealistic_str = f" / 無茶補正+{plan.enemy_dc_mod}" if plan.enemy_dc_mod > 0 else ""
    note = f"対峙:{target.label}（練度{target.skill}・{'/'.join(status_tags)}{unrealistic_str} / 目標DC{dc_mod:+d}）"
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


_ANTI_TACTIC_EXEMPT_TAGS: frozenset[str] = frozenset({
    "通常戦列維持", "盾壁防御", "持久防衛", "装備回収",
})


def _calc_condition_penalties(player: Player, morale: int) -> tuple[int, int, int]:
    """士気・疲労・負傷/体勢崩れによる各修正値を算出する"""
    if morale >= 75:
        morale_mod = 1
    elif morale <= 30:
        morale_mod = -2
    elif morale <= 45:
        morale_mod = -1
    else:
        morale_mod = 0

    fatigue_pen = -(player.fatigue // 30)

    injury_pen = 0
    if player.status == HealthStatus.LIGHT_INJURY:
        injury_pen -= 2
    elif player.status == HealthStatus.HEAVY_INJURY:
        injury_pen -= 5
    if player.off_balance:
        injury_pen -= 4

    return morale_mod, fatigue_pen, injury_pen


def _calc_equipment_penalty(player: Player) -> int:
    """盾・主武器の破損や重度損耗によるペナルティを算出する"""
    penalty = 0
    for slot in (EquipSlot.SHIELD, EquipSlot.MAIN_WEAPON):
        eq = player.equipment.get(slot)
        if eq and (eq.broken or eq.wear >= 85):
            penalty -= 2
    return penalty


def _calc_anti_tactic_penalty(used_tactics: list[str], tactic_tag: str) -> int:
    """直近2ターンで同じ戦術を繰り返した場合の対策ペナルティを算出する"""
    if tactic_tag in _ANTI_TACTIC_EXEMPT_TAGS:
        return 0
    recent_same = sum(1 for tag in used_tactics[-2:] if tag == tactic_tag)
    return min(2, recent_same * 2)


def _calc_observe_counter_bonus(player: Player, stat_used: StatType) -> int:
    """実効観察値に応じた予備動作察知・弱点看破ボーナスを算出する"""
    eff_observe = player.stats.get(StatType.OBSERVE, 0) + (2 if player.focused_observe else 0)
    if eff_observe >= 3 and stat_used in (StatType.SPEAR, StatType.SHIELD, StatType.TACTICS):
        return 2
    if eff_observe >= 1 and stat_used in (StatType.SHIELD, StatType.ENDURANCE):
        return 1
    return 0


def evaluate_sub_action(
    roller: DiceRoller,
    state: GameState,
    plan: SubActionPlan,
    order_dc_penalty: int = 0,
) -> RollBreakdown:
    """サブアクションのd20ロールと各種補正を計算し、判定結果の内訳を返す"""
    p = state.player
    c = state.campaign

    raw = roller.d20()
    stat_val = p.stats.get(plan.stat_used, 0)
    morale_mod, fatigue_pen, injury_pen = _calc_condition_penalties(p, c.morale)
    equip_pen = _calc_equipment_penalty(p)
    anti_tactic_pen = _calc_anti_tactic_penalty(c.used_tactics, plan.tactic_tag)
    observe_bonus = _calc_observe_counter_bonus(p, plan.stat_used)

    target_dc = BATTLE_CFG.base_dc + plan.enemy_dc_mod + order_dc_penalty + anti_tactic_pen
    total = (
        raw + stat_val + plan.squad_bonus + plan.tactic_bonus
        + observe_bonus + morale_mod + fatigue_pen + injury_pen + equip_pen
    )

    success = total >= target_dc
    friction = (target_dc - BATTLE_CFG.friction_band) <= total < (target_dc + 2)

    partner_note = plan.partner_note
    if observe_bonus > 0:
        obs_tag = f"観察看破(+{observe_bonus})"
        partner_note = f"{partner_note} / {obs_tag}" if partner_note else obs_tag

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
        partner_note=partner_note,
        enemy_note=plan.enemy_note,
    )
