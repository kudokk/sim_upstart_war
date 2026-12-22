from core.dice import DiceRoller
from core.enums import HealthStatus, NpcRole, OrderType, StatType
from core.models import ActiveOrder, DomainEvent, GameState, Npc
from core.progression import grant_exp

def get_npc_by_role(state: GameState, role: NpcRole) -> Npc | None:
    for npc in state.npcs:
        if npc.role == role and npc.status != HealthStatus.DEAD:
            return npc
    return None

def get_comrade_assist_bonus(state: GameState) -> int:
    """信頼度が高い生存戦友がいれば判定に+1援護"""
    comrade = get_npc_by_role(state, NpcRole.COMRADE)
    if comrade and comrade.status == HealthStatus.HEALTHY and comrade.trust >= 30:
        return 1
    return 0

def apply_merit_theft_if_any(
    roller: DiceRoller, state: GameState, raw_merit: int, events: list[DomainEvent]
) -> int:
    """貴族上官による功績の横取り判定（交渉能力と信頼度で軽減可能）"""
    if raw_merit <= 1:
        return raw_merit

    noble = get_npc_by_role(state, NpcRole.NOBLE_OFFICER)
    if not noble or noble.trust >= 40:
        return raw_merit

    # 信頼が低いほど横取り発生率が高い（最大60%）
    theft_chance = max(10, min(60, (noble.greed * 6) - (noble.trust // 2)))
    if roller.randint(1, 100) <= theft_chance:
        neg_val = state.player.stats.get(StatType.NEGOTIATION, 0)
        if neg_val >= 2 and roller.randint(1, 10) <= neg_val * 3:
            events.append(
                DomainEvent(
                    "MERIT_THEFT_DEFENDED",
                    {"officer": noble.name, "merit": raw_merit},
                )
            )
            return raw_merit

        stolen = max(1, raw_merit // 2)
        actual = raw_merit - stolen
        events.append(
            DomainEvent(
                "MERIT_STOLEN",
                {"officer": noble.name, "stolen": stolen, "actual": actual},
            )
        )
        return actual
    return raw_merit

def roll_next_turn_order(
    roller: DiceRoller, state: GameState, events: list[DomainEvent]
) -> None:
    """次ターン開始前に上官から理不尽な強制命令が下るか判定する"""
    state.active_order = ActiveOrder()
    noble = get_npc_by_role(state, NpcRole.NOBLE_OFFICER)
    if not noble:
        return

    # 35%の確率で貴族上官から無茶な命令が飛んでくる
    if roller.randint(1, 100) <= 35:
        if state.campaign.ally_gauge < 45.0:
            state.active_order = ActiveOrder(
                order_type=OrderType.SUICIDAL_REARGUARD,
                issuer_name=noble.name,
                description="「貴様らの分隊で敵の追撃を食い止めろ！一歩でも引けば軍法会議だ！」（DC+2 / 達成時武功+2）",
                dc_penalty=2,
            )
        else:
            state.active_order = ActiveOrder(
                order_type=OrderType.RECKLESS_CHARGE,
                issuer_name=noble.name,
                description="「平民ども、遮蔽など気にするな！正面の敵陣へ即座に突撃しろ！」（DC+2 / 達成時武功+2）",
                dc_penalty=2,
            )
        events.append(
            DomainEvent(
                "UNREASONABLE_ORDER_ISSUED",
                {"officer": noble.name, "desc": state.active_order.description},
            )
        )

def interact_with_comrade(state: GameState) -> list[DomainEvent]:
    """戦間期：戦友と焚き火を囲んで語らう（信頼度UP・疲労軽減）"""
    events: list[DomainEvent] = []
    comrade = get_npc_by_role(state, NpcRole.COMRADE)
    if not comrade:
        return [DomainEvent("NPC_NOT_AVAILABLE", {"role": "戦友"})]

    comrade.trust = min(100, comrade.trust + 15)
    state.player.fatigue = max(0, state.player.fatigue - 15)
    grant_exp(state.player, StatType.NEGOTIATION, 15, events)
    events.append(
        DomainEvent(
            "COMRADE_TALKED",
            {"name": comrade.name, "trust": comrade.trust, "fatigue": state.player.fatigue},
        )
    )
    state.campaign.day -= 1
    return events

def lobby_noble_officer(state: GameState) -> list[DomainEvent]:
    """戦間期：上官へ戦功報告と付け届け（銅貨3枚消費・信頼度UP・交渉経験値）"""
    events: list[DomainEvent] = []
    noble = get_npc_by_role(state, NpcRole.NOBLE_OFFICER)
    if not noble:
        return [DomainEvent("NPC_NOT_AVAILABLE", {"role": "貴族上官"})]

    cost = 3
    if state.player.money_copper < cost:
        return [
            DomainEvent(
                "INSUFFICIENT_FUNDS",
                {"required": cost, "current": state.player.money_copper},
            )
        ]

    state.player.money_copper -= cost
    neg_bonus = state.player.stats.get(StatType.NEGOTIATION, 0) * 4
    gain = 12 + neg_bonus
    noble.trust = min(100, noble.trust + gain)
    grant_exp(state.player, StatType.NEGOTIATION, 25, events)
    events.append(
        DomainEvent(
            "OFFICER_LOBBIED",
            {
                "name": noble.name,
                "cost": cost,
                "trust": noble.trust,
                "money": state.player.money_copper,
            },
        )
    )
    state.campaign.day -= 1
    return events
