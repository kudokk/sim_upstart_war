from core.combat import grant_exp
from core.config import BATTLE_CFG, RANK_SPECS, SHOP_ITEMS
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, StatType
from core.generator import generate_battlefield, generate_squad
from core.models import DomainEvent, GameState

def perform_camp_activity(state: GameState, activity: str) -> list[DomainEvent]:
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    if activity == "rest_train":
        p.fatigue = max(0, p.fatigue - 35)
        p.off_balance = False
        c.morale = min(100, c.morale + 5)
        grant_exp(p, StatType.SPEAR, 15, events)
        grant_exp(p, StatType.SHIELD, 15, events)
        grant_exp(p, StatType.ENDURANCE, 15, events)
        events.append(DomainEvent("CAMP_REST_TRAIN", {"fatigue": p.fatigue, "morale": c.morale}))

    elif activity == "study":
        cost = 15
        if p.money_copper < cost:
            events.append(DomainEvent("CAMP_NO_MONEY", {"cost": cost}))
            return events
        p.money_copper -= cost
        p.literacy = min(100, p.literacy + 12)
        grant_exp(p, StatType.TACTICS, 15, events)
        events.append(DomainEvent("CAMP_STUDY", {"literacy": p.literacy, "cost": cost}))

    elif activity == "socialize":
        cost = 10
        if p.money_copper < cost:
            events.append(DomainEvent("CAMP_NO_MONEY", {"cost": cost}))
            return events
        p.money_copper -= cost
        c.morale = min(100, c.morale + 8)
        for n in state.npcs:
            if n.role in (NpcRole.SERGEANT, NpcRole.COMRADE) and n.status != HealthStatus.DEAD:
                n.trust = min(100, n.trust + 8)
        grant_exp(p, StatType.COMMAND, 15, events)
        events.append(DomainEvent("CAMP_SOCIALIZE", {"morale": c.morale, "cost": cost}))

    return events

def treat_injury_in_camp(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []
    cost = 20
    if p.status == HealthStatus.HEALTHY and not p.off_balance:
        events.append(DomainEvent("CAMP_HEAL_NOT_NEEDED", {}))
        return events
    if p.money_copper < cost:
        events.append(DomainEvent("CAMP_NO_MONEY", {"cost": cost}))
        return events

    p.money_copper -= cost
    p.off_balance = False
    if p.status == HealthStatus.HEAVY_INJURY:
        p.status = HealthStatus.LIGHT_INJURY
    elif p.status == HealthStatus.LIGHT_INJURY:
        p.status = HealthStatus.HEALTHY
    events.append(DomainEvent("CAMP_HEALED", {"status": p.status.value, "cost": cost}))
    return events

def buy_shop_item(state: GameState, item_name: str) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []
    price = SHOP_ITEMS.get(item_name)
    if price is None:
        return events
    if p.money_copper < price:
        events.append(DomainEvent("CAMP_NO_MONEY", {"cost": price}))
        return events

    p.money_copper -= price
    if item_name == "食糧(日分)":
        p.items[item_name] = round(p.items.get(item_name, 0) + 1.0, 1)
    else:
        p.items[item_name] = int(p.items.get(item_name, 0)) + 1
    events.append(DomainEvent("ITEM_BOUGHT", {"item": item_name, "price": price, "count": p.items[item_name]}))
    return events

def repair_equipment(state: GameState, slot: EquipSlot) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []
    eq = p.equipment.get(slot)
    if eq is None or (eq.wear == 0 and not eq.broken):
        return events

    cost = max(5, eq.wear // 4)
    if p.money_copper < cost:
        events.append(DomainEvent("CAMP_NO_MONEY", {"cost": cost}))
        return events

    p.money_copper -= cost
    eq.wear = 0
    eq.broken = False
    events.append(DomainEvent("EQUIPMENT_REPAIRED", {"slot": slot.value, "name": eq.name, "cost": cost}))
    return events

def recruit_squad_replacements(state: GameState) -> list[DomainEvent]:
    events: list[DomainEvent] = []
    alive = [m for m in state.squad if m.status != HealthStatus.DEAD]
    missing = 5 - len(alive)
    if missing <= 0:
        return events

    existing_names = {m.name for m in alive}
    new_members = [m for m in generate_squad(missing + 3) if m.name not in existing_names][:missing]
    state.squad = alive + new_members
    events.append(DomainEvent("SQUAD_REPLACED", {"count": len(new_members)}))
    return events

def deploy_next_campaign(state: GameState) -> list[DomainEvent]:
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    pay = RANK_SPECS[p.rank].daily_pay * BATTLE_CFG.intermission_days
    p.money_copper += pay
    p.fatigue = max(0, p.fatigue - 25)
    p.off_balance = False
    events.append(DomainEvent("CAMPAIGN_PAY_RECEIVED", {"pay": pay}))

    for m in state.squad:
        if m.status == HealthStatus.HEAVY_INJURY:
            m.status = HealthStatus.LIGHT_INJURY
            m.injury_detail = "古傷（回復中）"
        elif m.status == HealthStatus.LIGHT_INJURY:
            m.status = HealthStatus.HEALTHY
            m.injury_detail = "なし"
        m.weapon_wear = max(5, m.weapon_wear - 30)

    c.campaign_index += 1
    name, ally_gauge, enemy_def, sector = generate_battlefield(c.campaign_index)
    c.name = name
    c.day = 1
    c.turn = 1
    c.ally_gauge = ally_gauge
    c.enemy_defense_mod = enemy_def
    c.phase = GamePhase.BATTLE
    c.morale = min(100, max(55, c.morale + 10))
    c.used_tactics.clear()
    c.sector = sector

    state.active_order.order_type = OrderType.NONE
    state.active_order.issuer_name = ""
    state.active_order.description = ""
    state.active_order.dc_penalty = 0

    events.append(DomainEvent("NEXT_CAMPAIGN_DEPLOYED", {"name": c.name}))
    return events
