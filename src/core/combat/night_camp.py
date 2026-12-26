from __future__ import annotations

from core.combat.casualties import grant_exp
from core.config import BATTLE_CFG
from core.dice import DiceRoller
from core.enums import GamePhase, HealthStatus, StatType
from core.generator import generate_enemy_squad, generate_squad
from core.models import DomainEvent, GameState


def use_field_first_aid(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []

    if p.items.get("包帯", 0) <= 0:
        events.append(DomainEvent("FIRST_AID_NO_ITEM", {}))
        return events
    if p.status == HealthStatus.HEALTHY and not p.off_balance:
        events.append(DomainEvent("FIRST_AID_NOT_NEEDED", {}))
        return events

    p.items["包帯"] -= 1
    p.off_balance = False

    if p.status == HealthStatus.HEAVY_INJURY:
        p.status = HealthStatus.LIGHT_INJURY
    elif p.status == HealthStatus.LIGHT_INJURY:
        p.status = HealthStatus.HEALTHY

    p.fatigue = min(100, p.fatigue + 4)
    events.append(DomainEvent("FIRST_AID_USED", {"status": p.status.value, "left": p.items["包帯"]}))
    return events


def process_nightfall_replenishment(
    state: GameState,
    rng: DiceRoller,
    events: list[DomainEvent],
) -> None:
    """日没時の夜営フェーズ移行および武具・自軍・敵軍の夜間補充を行う"""
    p = state.player
    c = state.campaign

    c.phase = GamePhase.NIGHT_CAMP
    c.sector.engagement_range = "夜営対峙（約80m・篝火を挟んだ監視距離）"
    c.sector.frontline_note = "日没の角笛とともに両軍は一時戦線を下げた。後方から輜重隊と補充兵が到着している。"
    c.sector.enemy_immediate_move = "敵前衛も盾を並べて夜営に入り、時折牽制の矢と斥候の気配だけが闇に漂っている。"
    events.append(DomainEvent("NIGHTFALL_REACHED", {"day": c.day}))

    for slot, eq in p.equipment.items():
        if eq.broken:
            eq.broken = False
            eq.wear = 65
            events.append(DomainEvent("NIGHT_EQUIPMENT_ISSUED", {"slot": slot.value, "name": eq.name}))

    alive_squad = [m for m in state.squad if m.status != HealthStatus.DEAD]
    missing = BATTLE_CFG.squad_size - len(alive_squad)
    if missing > 0 and c.ally_gauge >= 25.0:
        supply_cap = missing if c.ally_gauge >= 40.0 else 1
        existing_names = {m.name for m in alive_squad}
        replacements = [
            m for m in generate_squad(supply_cap + 3, rng=rng._rng)
            if m.name not in existing_names
        ][:supply_cap]
        if replacements:
            state.squad = alive_squad + replacements
            events.append(DomainEvent("NIGHT_SQUAD_REPLACED", {"count": len(replacements)}))

    alive_enemies = [e for e in c.sector.enemy_squad if e.status != HealthStatus.DEAD]
    enemy_missing = 5 - len(alive_enemies)
    if enemy_missing > 0 and c.ally_gauge < 85.0:
        enemy_supply_cap = 1 if c.ally_gauge > 60.0 else enemy_missing
        fresh_enemies = generate_enemy_squad(
            wave=c.sector.enemy_wave,
            campaign_index=c.campaign_index,
            rng=rng._rng,
        )
        next_idx = len(c.sector.enemy_squad) + 1
        added_enemies = []
        for fe in fresh_enemies[:enemy_supply_cap]:
            base_name = "".join(ch for ch in fe.label if not ch.isdigit())
            fe.label = f"{base_name}{next_idx}"
            next_idx += 1
            added_enemies.append(fe)

        c.sector.enemy_squad = alive_enemies + added_enemies
        if added_enemies:
            events.append(DomainEvent("NIGHT_ENEMY_REINFORCED", {"count": len(added_enemies)}))


def perform_night_action(state: GameState, action: str) -> list[DomainEvent]:
    """夜営フェーズ中の行動（1晩に1回実行可能）"""
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    if action == "rest":
        p.fatigue = max(0, p.fatigue - 25)
        p.off_balance = False
        events.append(DomainEvent("NIGHT_REST", {"fatigue": p.fatigue}))
    elif action == "treat":
        if p.items.get("包帯", 0) > 0 and p.status != HealthStatus.HEALTHY:
            return use_field_first_aid(state)
        p.fatigue = max(0, p.fatigue - 15)
        events.append(DomainEvent("NIGHT_REST", {"fatigue": p.fatigue}))
    elif action == "watch":
        grant_exp(p, StatType.OBSERVE, 20, events)
        c.morale = min(100, c.morale + 3)
        events.append(DomainEvent("NIGHT_WATCH", {"morale": c.morale}))
    elif action == "retreat":
        c.phase = GamePhase.INTERMISSION
        c.morale = max(0, c.morale - 15)
        events.append(DomainEvent("TACTICAL_RETREAT", {"day": c.day}))

    return events


def advance_to_next_day(state: GameState) -> list[DomainEvent]:
    """夜営を終えて食糧を消費し、翌朝の戦闘フェーズへ移行する（ここで日が跨ぐ）"""
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    c.day += 1
    if p.items.get("食糧(日分)", 0) >= 1.0:
        p.items["食糧(日分)"] = round(p.items["食糧(日分)"] - 1.0, 1)
        events.append(DomainEvent("DAY_PASSED_FED", {"day": c.day, "food": p.items["食糧(日分)"]}))
    else:
        c.morale = max(0, c.morale - 10)
        p.fatigue = min(100, p.fatigue + 10)
        events.append(DomainEvent("DAY_PASSED_STARVING", {"day": c.day, "morale": c.morale}))

    c.phase = GamePhase.BATTLE
    c.sector.engagement_range = "至近距離（槍先1.5m・穂先が交錯する間合い）"
    c.sector.frontline_note = f"第{c.day}日の夜明けとともに、再び開戦の角笛が鳴り響いた！"
    return events
