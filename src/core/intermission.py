from core.config import (
    BATTLE_CFG,
    CAMPAIGNS,
    CAMPAIGN_REWARD_COPPER,
    SHOP_ITEMS,
)
from core.enums import EquipSlot, GamePhase, HealthStatus, StatType
from core.generator import generate_battlefield
from core.models import DomainEvent, Equipment, GameState
from core.progression import check_and_apply_promotion, grant_exp


def enter_intermission(state: GameState) -> list[DomainEvent]:
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    reward = CAMPAIGN_REWARD_COPPER.get(p.rank, 15)
    p.money_copper += reward
    p.items["水筒(%)"] = 100
    c.phase = GamePhase.INTERMISSION
    c.day = BATTLE_CFG.intermission_days

    events.append(
        DomainEvent(
            "CAMPAIGN_WON",
            {"name": c.name, "reward": reward, "money": p.money_copper, "days": c.day},
        )
    )
    check_and_apply_promotion(state, events)
    return events


def advance_to_next_campaign(state: GameState, next_campaign_index: int) -> list[DomainEvent]:
    events: list[DomainEvent] = []
    if next_campaign_index >= 5:
        state.campaign.phase = GamePhase.COMPLETED
        events.append(DomainEvent("ALL_CAMPAIGNS_COMPLETED", {}))
        return events

    camp_name, ally_gauge, enemy_mod, sector = generate_battlefield(next_campaign_index)
    state.campaign.name = camp_name
    state.campaign.day = 1
    state.campaign.turn = 1
    state.campaign.ally_gauge = ally_gauge
    state.campaign.enemy_defense_mod = enemy_mod
    state.campaign.phase = GamePhase.BATTLE
    state.campaign.sector = sector

    # 戦死・重傷の仲間を除外し、最小3名（または階級上限）まで新兵を補充
    state.squad = [
        m for m in state.squad if m.status in (HealthStatus.HEALTHY, HealthStatus.LIGHT_INJURY)
    ]
    for m in state.squad:
        m.status = HealthStatus.HEALTHY

    from core.progression import replenish_squad_for_rank
    replenish_squad_for_rank(state, events)

    events.append(DomainEvent("NEXT_CAMPAIGN_STARTED", {"name": camp_name}))
    return events


def action_rest_and_heal(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []

    wine_bonus = 0
    if p.items.get("薬草酒(本)", 0) > 0:
        p.items["薬草酒(本)"] -= 1
        wine_bonus = 20
        events.append(DomainEvent("USED_HERBAL_WINE", {}))

    old_f = p.fatigue
    p.fatigue = max(0, p.fatigue - (45 + wine_bonus))
    events.append(DomainEvent("RESTED", {"old_fatigue": old_f, "new_fatigue": p.fatigue}))

    if p.status == HealthStatus.HEAVY_INJURY:
        p.status = HealthStatus.LIGHT_INJURY
        events.append(DomainEvent("INJURY_RECOVERED", {"status": p.status.value}))
    elif p.status == HealthStatus.LIGHT_INJURY:
        p.status = HealthStatus.HEALTHY
        events.append(DomainEvent("INJURY_RECOVERED", {"status": p.status.value}))

    state.campaign.day -= 1
    return events


def action_study_literacy_and_tactics(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []

    if p.literacy < 2:
        p.literacy += 1
        events.append(
            DomainEvent("LITERACY_UP", {"old": p.literacy - 1, "new": p.literacy})
        )
    else:
        grant_exp(p, StatType.TACTICS, 35, events)
        events.append(DomainEvent("STUDIED_TACTICS", {"exp_gain": 35}))

    p.fatigue = min(100, p.fatigue + 10)
    check_and_apply_promotion(state, events)
    state.campaign.day -= 1
    return events


def action_train_combat_and_command(state: GameState, focus: str) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []

    if focus == "combat":
        grant_exp(p, StatType.MELEE, 25, events)
        grant_exp(p, StatType.ENDURANCE, 20, events)
        events.append(DomainEvent("TRAINED_COMBAT", {}))
    else:
        grant_exp(p, StatType.COMMAND, 30, events)
        for m in state.squad:
            if m.status == HealthStatus.HEALTHY:
                m.skill = min(3, m.skill + 1)
        events.append(DomainEvent("TRAINED_COMMAND", {}))

    p.fatigue = min(100, p.fatigue + 15)
    check_and_apply_promotion(state, events)
    state.campaign.day -= 1
    return events


def repair_all_equipment(state: GameState) -> list[DomainEvent]:
    p = state.player
    total_cost = 0
    targets: list[tuple[EquipSlot, Equipment, int]] = []

    for slot, eq in p.equipment.items():
        if eq.wear > 0 or eq.broken:
            cost = max(1, (eq.wear + 19) // 20) + (3 if eq.broken else 0)
            total_cost += cost
            targets.append((slot, eq, cost))

    if not targets:
        return [DomainEvent("NO_REPAIR_NEEDED", {})]
    if p.money_copper < total_cost:
        return [
            DomainEvent(
                "INSUFFICIENT_FUNDS", {"required": total_cost, "current": p.money_copper}
            )
        ]

    p.money_copper -= total_cost
    for _, eq, _ in targets:
        eq.wear = 0
        eq.broken = False

    return [
        DomainEvent(
            "ALL_EQUIP_REPAIRED",
            {"count": len(targets), "cost": total_cost, "money": p.money_copper},
        )
    ]


def buy_shop_item(state: GameState, item_id: str) -> list[DomainEvent]:
    p = state.player
    item = next((x for x in SHOP_ITEMS if x["id"] == item_id), None)
    if not item:
        return [DomainEvent("INVALID_SHOP_ITEM", {})]
    if p.money_copper < item["price"]:
        return [
            DomainEvent(
                "INSUFFICIENT_FUNDS", {"required": item["price"], "current": p.money_copper}
            )
        ]

    p.money_copper -= item["price"]
    if item["category"] == "equip":
        slot: EquipSlot = item["slot"]
        p.equipment[slot] = Equipment(name=item["name"], wear=0, broken=False)
        return [
            DomainEvent(
                "BOUGHT_EQUIP",
                {"name": item["name"], "slot": slot.value, "money": p.money_copper},
            )
        ]
    else:
        key: str = item["key"]
        p.items[key] = p.items.get(key, 0) + item["amount"]
        return [
            DomainEvent(
                "BOUGHT_ITEM",
                {"name": item["name"], "count": p.items[key], "money": p.money_copper},
            )
        ]

