from core.config import BATTLE_CFG, RANK_SPECS
from core.dice import DiceRoller, evaluate_action
from core.enums import EquipSlot, HealthStatus, OrderType, OutcomeType, StatType
from core.generator import update_battlefield_sector
from core.models import DomainEvent, GameState, Player, SquadMember, TurnResult
from core.npc import (
    apply_merit_theft_if_any,
    get_comrade_assist_bonus,
    roll_next_turn_order,
)
from core.progression import check_and_apply_promotion, grant_exp

def apply_equipment_wear(
    player: Player, slot: EquipSlot, amount: int, events: list[DomainEvent]
) -> None:
    eq = player.equipment[slot]
    if eq.broken:
        return
    eq.wear += amount
    if eq.wear >= 100:
        eq.wear = 100
        eq.broken = True
        events.append(DomainEvent("EQUIP_BROKEN", {"slot": slot.value, "name": eq.name}))

def apply_squad_casualties(
    roller: DiceRoller, squad: list[SquadMember], count: int, events: list[DomainEvent]
) -> None:
    candidates = [m for m in squad if m.status in (HealthStatus.HEALTHY, HealthStatus.LIGHT_INJURY)]
    if not candidates:
        return
    for _ in range(min(count, len(candidates))):
        victim = roller.choice(candidates)
        candidates.remove(victim)
        r = roller.randint(1, 10)
        if r <= 6:
            victim.status = HealthStatus.LIGHT_INJURY
        elif r <= 9:
            victim.status = HealthStatus.HEAVY_INJURY
        else:
            victim.status = HealthStatus.DEAD
        events.append(
            DomainEvent(
                "SQUAD_CASUALTY",
                {"name": f"{victim.name}({victim.rank_title})", "status": victim.status.value},
            )
        )

def resolve_player_hit_check(
    roller: DiceRoller, player: Player, events: list[DomainEvent]
) -> None:
    hit_roll = roller.d50()
    danger_limit = BATTLE_CFG.base_danger_limit
    if player.equipment[EquipSlot.SHIELD].broken:
        danger_limit += BATTLE_CFG.broken_shield_danger_add
    if player.fatigue >= BATTLE_CFG.high_fatigue_threshold:
        danger_limit += BATTLE_CFG.high_fatigue_danger_add

    if hit_roll == BATTLE_CFG.critical_death_roll:
        player.status = HealthStatus.DEAD
        events.append(DomainEvent("PLAYER_DEAD", {"roll": hit_roll}))
    elif hit_roll <= danger_limit:
        if player.status == HealthStatus.HEALTHY:
            player.status = HealthStatus.LIGHT_INJURY
            events.append(
                DomainEvent("PLAYER_HIT", {"roll": hit_roll, "status": player.status.value})
            )
        elif player.status == HealthStatus.LIGHT_INJURY:
            player.status = HealthStatus.HEAVY_INJURY
            events.append(
                DomainEvent("PLAYER_HIT", {"roll": hit_roll, "status": player.status.value})
            )
        else:
            player.status = HealthStatus.DEAD
            events.append(DomainEvent("PLAYER_DEAD", {"roll": hit_roll}))
    else:
        events.append(DomainEvent("PLAYER_EVADED", {"roll": hit_roll}))

def use_field_first_aid(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []
    if p.items.get("水筒(%)", 0) >= 25:
        p.items["水筒(%)"] -= 25
        p.fatigue = max(0, p.fatigue - 15)
        events.append(DomainEvent("DRANK_WATER", {"fatigue": p.fatigue}))
    if (
        p.status == HealthStatus.LIGHT_INJURY
        and p.items.get("包帯(回)", 0) > 0
        and p.items.get("軟膏(個)", 0) > 0
    ):
        p.items["包帯(回)"] -= 1
        p.items["軟膏(個)"] -= 1
        p.status = HealthStatus.HEALTHY
        events.append(DomainEvent("TREATED_LIGHT_INJURY", {}))
    if not events:
        events.append(DomainEvent("NO_AID_AVAILABLE", {}))
    return events

def step_battle_turn(
    state: GameState,
    action_text: str,
    stat_key: StatType,
    target_dc: int,
    tactic_bonus: int = 0,
    roller: DiceRoller | None = None,
) -> TurnResult:
    rng = roller or DiceRoller()
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    active_order = state.active_order
    effective_dc = target_dc + active_order.dc_penalty
    comrade_bonus = get_comrade_assist_bonus(state)
    if comrade_bonus > 0:
        events.append(DomainEvent("COMRADE_ASSIST", {"bonus": comrade_bonus}))

    roll = evaluate_action(
        rng, p, state.squad, stat_key, effective_dc, tactic_bonus + comrade_bonus
    )
    war_cap = RANK_SPECS[p.rank].war_cap

    raw_merit = 0
    local_impact = 0.0

    if roll.success and not roll.friction:
        outcome = OutcomeType.CRITICAL_SUCCESS
        raw_merit = rng.randint(4, 6)
        grant_exp(p, stat_key, 15, events)
        local_impact = min(war_cap, round(rng.uniform(2.0, 3.5), 1))
        p.fatigue = min(100, p.fatigue + rng.randint(12, 18))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(5, 12), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(8, 15), events)

    elif roll.success and roll.friction:
        outcome = OutcomeType.SUCCESS_WITH_FRICTION
        raw_merit = rng.randint(3, 4)
        grant_exp(p, stat_key, 10, events)
        local_impact = min(war_cap, round(rng.uniform(1.0, 2.5), 1))
        p.fatigue = min(100, p.fatigue + rng.randint(18, 25))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(15, 25), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(20, 35), events)
        apply_squad_casualties(rng, state.squad, 1, events)

    elif not roll.success and not roll.friction:
        outcome = OutcomeType.STALEMATE
        grant_exp(p, stat_key, 5, events)
        p.fatigue = min(100, p.fatigue + rng.randint(15, 22))
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(10, 20), events)

    else:
        outcome = OutcomeType.FAILURE_WITH_FRICTION
        grant_exp(p, StatType.ENDURANCE, 8, events)
        local_impact = -0.5
        p.fatigue = min(100, p.fatigue + rng.randint(20, 28))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(15, 30), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(25, 45), events)
        apply_squad_casualties(rng, state.squad, rng.randint(1, 2), events)

    if active_order.order_type != OrderType.NONE:
        if roll.success:
            raw_merit += 2
            events.append(
                DomainEvent("ORDER_FULFILLED", {"officer": active_order.issuer_name})
            )
        else:
            events.append(
                DomainEvent("ORDER_FAILED", {"officer": active_order.issuer_name})
            )

    merit_gain = apply_merit_theft_if_any(rng, state, raw_merit, events)
    p.merit += merit_gain

    resolve_player_hit_check(rng, p, events)

    macro_raw = rng.d50()
    macro_total = macro_raw + c.enemy_defense_mod
    if macro_total >= 36:
        macro_delta = round(rng.uniform(4.0, 8.0), 1)
        macro_code = "MACRO_BREAKTHROUGH"
    elif macro_total >= 26:
        macro_delta = round(rng.uniform(1.0, 3.0), 1)
        macro_code = "MACRO_ADVANCE"
    elif macro_total >= 16:
        macro_delta = round(rng.uniform(-2.5, -0.5), 1)
        macro_code = "MACRO_PUSHED_BACK"
    else:
        macro_delta = round(rng.uniform(-6.0, -3.0), 1)
        macro_code = "MACRO_COLLAPSE"

    total_delta = round(local_impact + macro_delta, 1)
    c.ally_gauge = max(0.0, min(100.0, round(c.ally_gauge + total_delta, 1)))

    # 周辺戦況（左右翼・戦線の様子）を動的に更新
    update_battlefield_sector(c.sector, c.ally_gauge, macro_code)

    check_and_apply_promotion(state, events)

    if p.status != HealthStatus.DEAD and 0.0 < c.ally_gauge < 100.0:
        roll_next_turn_order(rng, state, events)

    result = TurnResult(
        turn_number=c.turn,
        action_text=action_text,
        stat_used=stat_key,
        roll=roll,
        outcome=outcome,
        merit_gained=merit_gain,
        local_war_impact=local_impact,
        macro_roll=macro_raw,
        macro_delta=macro_delta,
        macro_code=macro_code,
        new_ally_gauge=c.ally_gauge,
        events=events,
    )
    c.turn += 1
    return result
