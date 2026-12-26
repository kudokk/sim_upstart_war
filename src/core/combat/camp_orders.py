from __future__ import annotations

from core.config import get_next_rank_requirement
from core.dice import DiceRoller
from core.enums import NpcRole, OrderType
from core.models import DomainEvent, GameState


def roll_next_turn_order(roller: DiceRoller, state: GameState, events: list[DomainEvent]) -> None:
    p = state.player
    noble = next((n for n in state.npcs if n.role == NpcRole.NOBLE_OFFICER), None)
    sergeant = next((n for n in state.npcs if n.role == NpcRole.SERGEANT), None)

    state.active_order.order_type = OrderType.NONE
    state.active_order.issuer_name = ""
    state.active_order.description = ""
    state.active_order.dc_penalty = 0

    roll = roller.d100()
    if p.rank <= 2 and roll <= 22 and noble:
        state.active_order.order_type = OrderType.RECKLESS_CHARGE
        state.active_order.issuer_name = noble.name
        state.active_order.description = "「平民兵ども、足を止めるな！盾を捨ててでも前の敵列へ突っ込め！」（攻撃・突破の目標DC+2）"
        state.active_order.dc_penalty = 2
        events.append(DomainEvent("ORDER_ISSUED", {"officer": noble.name, "order": state.active_order.order_type.value}))
    elif roll <= 38 and sergeant:
        state.active_order.order_type = OrderType.HOLD_THE_LINE
        state.active_order.issuer_name = sergeant.name
        state.active_order.description = "「隊列を乱すな！次のターンは一歩も引かず盾壁を固めろ！」（目標DC+1）"
        state.active_order.dc_penalty = 1
        events.append(DomainEvent("ORDER_ISSUED", {"officer": sergeant.name, "order": state.active_order.order_type.value}))


def check_and_apply_promotion(state: GameState, events: list[DomainEvent]) -> None:
    p = state.player
    while True:
        req = get_next_rank_requirement(p.rank)
        if req is None:
            break
        if p.merit < req.min_merit:
            break
        if p.literacy < req.min_literacy:
            events.append(
                DomainEvent(
                    "PROMOTION_BLOCKED_LITERACY",
                    {"next_rank": req.name, "req_lit": req.min_literacy, "cur_lit": p.literacy},
                )
            )
            break
        stat_ok = all(p.stats.get(st, 0) >= val for st, val in req.min_stats.items())
        if not stat_ok:
            events.append(DomainEvent("PROMOTION_BLOCKED_STATS", {"next_rank": req.name}))
            break
        p.rank = req.rank
        events.append(DomainEvent("PROMOTED", {"rank_name": req.name}))
