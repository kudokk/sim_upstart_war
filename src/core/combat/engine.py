from __future__ import annotations

from core.combat.camp_orders import check_and_apply_promotion, roll_next_turn_order
from core.combat.casualties import (
    apply_enemy_casualties,
    apply_equipment_wear,
    apply_merit_theft_if_any,
    apply_squad_casualties,
    get_comrade_assist_bonus,
    grant_exp,
    resolve_player_hit_check,
)
from core.combat.night_camp import process_nightfall_replenishment
from core.config import BATTLE_CFG, RANK_SPECS
from core.dice import DiceRoller, evaluate_sub_action, split_and_assess_actions
from core.enums import EquipSlot, HealthStatus, OrderType, OutcomeType, StatType
from core.generator import update_battlefield_sector, update_squad_quotes_and_wear
from core.models import DomainEvent, EnemySoldier, GameState, RollBreakdown, SquadMember, SubActionPlan, TurnResult

_SECOND_ROW_KEYWORDS: tuple[str, ...] = ("第2列", "後", "二列", "支援", "監督")


def _is_second_row_position(pos: str) -> bool:
    """位置文字列が第2列・後衛かどうかを判定する"""
    return any(k in pos for k in _SECOND_ROW_KEYWORDS)


def _rebalance_ally_frontline(squad: list[SquadMember], events: list[DomainEvent]) -> None:
    """自軍分隊の最前列（左隣・右隣）に空白があれば第2列から繰り上げる"""
    alive_mates = [m for m in squad[:5] if m.status != HealthStatus.DEAD]
    needed_slots = ["最前列・左隣", "最前列・右隣"]
    filled_slots: set[str] = set()

    for m in alive_mates:
        if not _is_second_row_position(m.position) and m.status != HealthStatus.HEAVY_INJURY:
            if "左" in m.position:
                filled_slots.add("最前列・左隣")
            elif "右" in m.position:
                filled_slots.add("最前列・右隣")

    missing_slots = [s for s in needed_slots if s not in filled_slots]
    if not missing_slots:
        return

    candidates = [
        m for m in alive_mates
        if _is_second_row_position(m.position) and m.status != HealthStatus.HEAVY_INJURY
    ]
    candidates.sort(key=lambda x: (x.status != HealthStatus.HEALTHY, -x.skill))
    for slot, m in zip(missing_slots, candidates):
        m.position = slot
        events.append(DomainEvent("ALLY_STEPPED_UP", {"name": m.name, "position": slot}))


def _rebalance_enemy_frontline(enemy_squad: list[EnemySoldier], events: list[DomainEvent]) -> None:
    """敵分隊の最前列（左・正面・右）に空白があれば第2列から繰り上げる"""
    alive_enemies = [e for e in enemy_squad if e.status != HealthStatus.DEAD]
    needed_slots = ["正面最前列", "前列・左寄り", "前列・右寄り"]
    filled_slots: set[str] = set()

    for e in alive_enemies:
        if not _is_second_row_position(e.position) and e.status != HealthStatus.HEAVY_INJURY:
            if "左" in e.position:
                filled_slots.add("前列・左寄り")
            elif "右" in e.position:
                filled_slots.add("前列・右寄り")
            else:
                filled_slots.add("正面最前列")

    missing_slots = [s for s in needed_slots if s not in filled_slots]
    if not missing_slots:
        return

    candidates = [
        e for e in alive_enemies
        if _is_second_row_position(e.position) and e.status != HealthStatus.HEAVY_INJURY
    ]
    candidates.sort(key=lambda x: (x.status != HealthStatus.HEALTHY, x.skill))
    for slot, e in zip(missing_slots, candidates):
        e.position = slot
        events.append(DomainEvent("ENEMY_STEPPED_UP", {"label": e.label, "position": slot}))


def _rebalance_frontline_formations(state: GameState, events: list[DomainEvent]) -> None:
    """最前列に空白（戦死・重傷離脱）ができた場合、第2列の兵が自動で前進して穴を埋める"""
    _rebalance_ally_frontline(state.squad, events)
    _rebalance_enemy_frontline(state.campaign.sector.enemy_squad, events)


def _try_reclaim_dead_mate_gear(
    state: GameState,
    plan: SubActionPlan,
    events: list[DomainEvent],
) -> None:
    """戦死した分隊員の武具または包帯を回収するギミック"""
    is_scavenge = (
        plan.tactic_tag == "装備回収"
        or any(k in plan.raw_text for k in ["拾う", "回収", "盾を拾", "槍を拾", "遺品"])
    )
    has_dead_mate = any(m.status == HealthStatus.DEAD for m in state.squad)
    if not (is_scavenge and has_dead_mate):
        return

    p = state.player
    for slot, eq in p.equipment.items():
        if eq.broken or eq.wear >= 60:
            eq.broken = False
            eq.wear = 45
            events.append(DomainEvent("EQUIPMENT_RECLAIMED", {"slot": slot.value, "name": eq.name}))
            return

    p.items["包帯"] = p.items.get("包帯", 0) + 1
    events.append(DomainEvent("SUPPLY_RECLAIMED", {"item": "包帯"}))


def _apply_sub_action_success_effects(
    state: GameState,
    plan: SubActionPlan,
    events: list[DomainEvent],
) -> None:
    """サブアクション成功時の付随効果（観察集中・敵体勢崩れ・遺品回収）を適用する"""
    p = state.player
    c = state.campaign

    if plan.stat_used == StatType.OBSERVE and any(k in plan.raw_text for k in ["観察", "見極", "様子", "隙", "窺"]):
        p.focused_observe = True
        events.append(DomainEvent("OBSERVE_FOCUS_GAINED", {}))

    if plan.stat_used in (StatType.SHIELD, StatType.TACTICS) or any(k in plan.raw_text for k in ["牽制", "弾"]):
        alive_enemies = [e for e in c.sector.enemy_squad if e.status != HealthStatus.DEAD]
        if alive_enemies and not alive_enemies[0].off_balance:
            alive_enemies[0].off_balance = True
            events.append(DomainEvent("ENEMY_OFF_BALANCE", {"label": alive_enemies[0].label}))

    _try_reclaim_dead_mate_gear(state, plan, events)


def _resolve_sub_actions(
    state: GameState,
    action_text: str,
    rng: DiceRoller,
    events: list[DomainEvent],
) -> tuple[list[RollBreakdown], str]:
    """行動分割から各サブアクションのダイス判定・コンボ・戦術履歴・トドメ役特定までを行う"""
    p = state.player
    c = state.campaign
    active_order = state.active_order

    comrade_bonus = get_comrade_assist_bonus(state)
    if comrade_bonus > 0:
        events.append(DomainEvent("COMRADE_ASSIST", {"bonus": comrade_bonus}))

    plans = split_and_assess_actions(state, action_text)
    sub_rolls: list[RollBreakdown] = []
    turn_tags: list[str] = []
    combo_bonus = 0

    for idx, plan in enumerate(plans):
        order_pen = active_order.dc_penalty if idx == 0 else 0
        partner_note = (
            f"{plan.partner_note} / 前段成功の流れ(+{combo_bonus})"
            if combo_bonus > 0 and plan.partner_note
            else (f"前段成功の流れ(+{combo_bonus})" if combo_bonus > 0 else plan.partner_note)
        )
        effective_plan = SubActionPlan(
            raw_text=plan.raw_text,
            stat_used=plan.stat_used,
            tactic_tag=plan.tactic_tag,
            tactic_bonus=plan.tactic_bonus + combo_bonus,
            squad_bonus=plan.squad_bonus,
            partner_name=plan.partner_name,
            partner_note=partner_note,
            enemy_dc_mod=plan.enemy_dc_mod,
            enemy_note=plan.enemy_note,
        )

        rb = evaluate_sub_action(rng, state, effective_plan, order_pen)
        sub_rolls.append(rb)

        if rb.success:
            combo_bonus = 2
            _apply_sub_action_success_effects(state, plan, events)
        else:
            combo_bonus = 0

        if rb.anti_tactic_pen > 0:
            events.append(DomainEvent("ANTI_TACTIC_TRIGGERED", {"tag": rb.tactic_tag, "pen": rb.anti_tactic_pen}))
        if plan.tactic_tag != "通常戦列維持":
            turn_tags.append(plan.tactic_tag)

    for tag in set(turn_tags):
        c.used_tactics.append(tag)
        if len(c.used_tactics) > 6:
            c.used_tactics.pop(0)

    killer_name = p.name
    for plan, rb in reversed(list(zip(plans, sub_rolls))):
        if rb.success and plan.stat_used in (StatType.SPEAR, StatType.TACTICS, StatType.COMMAND):
            if plan.partner_name and plan.stat_used in (StatType.COMMAND, StatType.TACTICS):
                killer_name = f"指示を受けた{plan.partner_name}ら"
            else:
                killer_name = p.name
            break

    return sub_rolls, killer_name


def _apply_turn_outcome_effects(
    state: GameState,
    sub_rolls: list[RollBreakdown],
    killer_name: str,
    rng: DiceRoller,
    events: list[DomainEvent],
) -> tuple[OutcomeType, int, float]:
    """ターンの勝敗判定と、戦功・士気・疲労・装備損耗・上官命令の適用を行う"""
    p = state.player
    c = state.campaign
    active_order = state.active_order

    for rb in sub_rolls:
        grant_exp(p, rb.stat_used, 6 if rb.success else 3, events)

    success_count = sum(1 for r in sub_rolls if r.success)
    friction_count = sum(1 for r in sub_rolls if r.friction)
    total_subs = len(sub_rolls)
    war_cap = RANK_SPECS[p.rank].war_cap
    raw_merit = 0
    local_impact = 0.0

    if success_count == total_subs and friction_count == 0:
        outcome = OutcomeType.CRITICAL_SUCCESS
        raw_merit = rng.randint(3, 5)
        local_impact = min(war_cap, round(rng.uniform(0.6, max(0.8, war_cap)), 1))
        c.morale = min(100, c.morale + 3)
        p.fatigue = min(100, p.fatigue + rng.randint(5, 8))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(4, 8), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(5, 10), events)
        apply_enemy_casualties(rng, c.sector.enemy_squad, 2, events, killer_name=killer_name)

    elif success_count > 0:
        outcome = OutcomeType.SUCCESS_WITH_FRICTION
        raw_merit = rng.randint(2, 3)
        local_impact = min(war_cap, round(rng.uniform(0.3, max(0.5, war_cap * 0.7)), 1))
        c.morale = max(0, min(100, c.morale + (1 if success_count == total_subs else -1)))
        p.fatigue = min(100, p.fatigue + rng.randint(7, 11))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(8, 14), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(10, 18), events)
        apply_enemy_casualties(rng, c.sector.enemy_squad, 1, events, killer_name=killer_name)
        if rng.d100() <= 45:
            apply_squad_casualties(rng, state.squad, 1, events)

    elif friction_count == 0:
        outcome = OutcomeType.STALEMATE
        c.morale = max(0, c.morale - 2)
        p.fatigue = min(100, p.fatigue + rng.randint(6, 10))
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(6, 12), events)

    else:
        outcome = OutcomeType.FAILURE_WITH_FRICTION
        grant_exp(p, StatType.ENDURANCE, 4, events)
        local_impact = -0.4
        c.morale = max(0, c.morale - 4)
        p.fatigue = min(100, p.fatigue + rng.randint(9, 14))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(10, 16), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(14, 24), events)
        if rng.d100() <= 65:
            apply_squad_casualties(rng, state.squad, 1, events)

    if active_order.order_type != OrderType.NONE:
        if success_count > 0:
            raw_merit += 2
            events.append(DomainEvent("ORDER_FULFILLED", {"officer": active_order.issuer_name}))
        else:
            c.morale = max(0, c.morale - 3)
            events.append(DomainEvent("ORDER_FAILED", {"officer": active_order.issuer_name}))

    merit_gain = apply_merit_theft_if_any(rng, state, raw_merit, events)
    p.merit += merit_gain
    resolve_player_hit_check(rng, p, outcome, events)

    return outcome, merit_gain, local_impact


def _resolve_macro_battlefield(
    state: GameState,
    local_impact: float,
    rng: DiceRoller,
    events: list[DomainEvent],
) -> tuple[int, int, float, str]:
    """3合ごとの節目で戦線全体の押し引きを判定し、戦況ゲージと陣形を更新する"""
    c = state.campaign

    if c.turn % 3 == 0:
        macro_raw = rng.d50()
        macro_pen = c.sector.defense_penalty + c.enemy_defense_mod
        macro_total = macro_raw + macro_pen

        if macro_total >= 39:
            macro_delta = round(rng.uniform(3.2, 4.2), 1)
            macro_code = "MACRO_BREAKTHROUGH"
        elif macro_total >= 26:
            macro_delta = round(rng.uniform(1.2, 2.6), 1)
            macro_code = "MACRO_ADVANCE"
        elif macro_total >= 14:
            macro_delta = round(rng.uniform(-2.4, -1.0), 1)
            macro_code = "MACRO_PUSHED_BACK"
        else:
            macro_delta = round(rng.uniform(-3.8, -2.8), 1)
            macro_code = "MACRO_COLLAPSE"
            c.morale = max(0, c.morale - 4)
    else:
        macro_raw = 0
        macro_pen = 0
        macro_delta = 0.0
        macro_code = "MACRO_HOLD"

    total_delta = round(local_impact + macro_delta, 1)
    c.ally_gauge = max(0.0, min(100.0, round(c.ally_gauge + total_delta, 1)))

    wave_notes = update_battlefield_sector(c.sector, c.ally_gauge, macro_code, c.campaign_index, rng=rng._rng)
    for note in wave_notes:
        events.append(DomainEvent("ENEMY_WAVE_SHIFT", {"note": note}))

    update_squad_quotes_and_wear(state.squad, c.ally_gauge, c.morale, rng=rng._rng)
    _rebalance_frontline_formations(state, events)

    return macro_raw, macro_pen, macro_delta, macro_code


def step_battle_turn(
    state: GameState,
    action_text: str,
    roller: DiceRoller | None = None,
) -> TurnResult:
    """戦闘ターンの進行を統括するオーケストレーター"""
    rng = roller or DiceRoller()
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    p.focused_observe = False
    sub_rolls, killer_name = _resolve_sub_actions(state, action_text, rng, events)
    outcome, merit_gain, local_impact = _apply_turn_outcome_effects(state, sub_rolls, killer_name, rng, events)
    macro_raw, macro_pen, macro_delta, macro_code = _resolve_macro_battlefield(state, local_impact, rng, events)

    newly_unbalanced = {ev.params["label"] for ev in events if ev.code == "ENEMY_OFF_BALANCE"}
    for e in c.sector.enemy_squad:
        if e.off_balance and e.label not in newly_unbalanced:
            e.off_balance = False

    is_nightfall = (
        c.turn % BATTLE_CFG.turns_per_day == 0
        and 0.0 < c.ally_gauge < 100.0
        and p.status != HealthStatus.DEAD
    )
    if is_nightfall:
        process_nightfall_replenishment(state, rng, events)

    check_and_apply_promotion(state, events)
    if p.status != HealthStatus.DEAD and 0.0 < c.ally_gauge < 100.0:
        roll_next_turn_order(rng, state, events)

    result = TurnResult(
        turn_number=c.turn,
        day_number=c.day,
        action_text=action_text,
        sub_rolls=sub_rolls,
        outcome=outcome,
        merit_gained=merit_gain,
        local_war_impact=local_impact,
        macro_roll=macro_raw,
        macro_penalty=macro_pen,
        macro_delta=macro_delta,
        macro_code=macro_code,
        new_ally_gauge=c.ally_gauge,
        new_morale=c.morale,
        events=events,
    )
    c.turn += 1
    return result
