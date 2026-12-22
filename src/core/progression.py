from core.config import RANK_SPECS, meets_rank_stat_requirement
from core.enums import StatType
from core.generator import generate_random_soldier
from core.models import DomainEvent, GameState, Player

def grant_exp(player: Player, stat_key: StatType, amount: int, events: list[DomainEvent]) -> None:
    player.exp[stat_key] = player.exp.get(stat_key, 0) + amount
    while player.exp[stat_key] >= 100:
        player.exp[stat_key] -= 100
        old_val = player.stats[stat_key]
        player.stats[stat_key] = old_val + 1
        events.append(
            DomainEvent(
                "STAT_UP",
                {"stat": stat_key.value, "old": old_val, "new": player.stats[stat_key]},
            )
        )

def replenish_squad_for_rank(state: GameState, events: list[DomainEvent]) -> None:
    spec = RANK_SPECS[state.player.rank]
    max_subordinates = max(0, spec.squad_max - 1)
    current_count = len(state.squad)
    if current_count < max_subordinates:
        added = max_subordinates - current_count
        used_names = {m.name for m in state.squad}
        new_names: list[str] = []
        for _ in range(added):
            soldier = generate_random_soldier(used_names=used_names)
            used_names.add(soldier.name)
            state.squad.append(soldier)
            new_names.append(f"{soldier.name}({soldier.rank_title})")
        events.append(
            DomainEvent(
                "SQUAD_REPLENISHED",
                {
                    "added": added,
                    "total": max_subordinates,
                    "names": "、".join(new_names),
                },
            )
        )

def check_and_apply_promotion(state: GameState, events: list[DomainEvent]) -> None:
    p = state.player
    next_rank = p.rank + 1
    if next_rank not in RANK_SPECS:
        return

    spec = RANK_SPECS[next_rank]
    if p.merit < spec.req_merit:
        return

    if p.literacy >= spec.req_literacy and meets_rank_stat_requirement(next_rank, p.stats):
        p.rank = next_rank
        events.append(
            DomainEvent(
                "RANK_UP",
                {"merit": p.merit, "rank_name": spec.name, "squad_max": spec.squad_max},
            )
        )
        replenish_squad_for_rank(state, events)
    else:
        events.append(
            DomainEvent(
                "RANK_HOLD",
                {"req_merit": spec.req_merit, "req_desc": spec.req_desc},
            )
        )
