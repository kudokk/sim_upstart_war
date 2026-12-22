from core.models import GameState, Player, SquadMember
from data.master import RANKS

def grant_exp(player: Player, stat_key: str, amount: int, events: list[str]) -> None:
    player.exp[stat_key] = player.exp.get(stat_key, 0) + amount
    while player.exp[stat_key] >= 100:
        player.exp[stat_key] -= 100
        player.stats[stat_key] += 1
        new_val = player.stats[stat_key]
        events.append(f"【能力成長】『{stat_key}』が {new_val - 1} → {new_val} に上昇！")

def replenish_squad_for_rank(state: GameState, events: list[str]) -> None:
    """階級に応じた直属部下（squad_max - 主人公1名）を補充・編成する"""
    max_subordinates = max(0, RANKS[state.player.rank]["squad_max"] - 1)
    current_count = len(state.squad)
    if current_count < max_subordinates:
        needed = max_subordinates - current_count
        for i in range(1, needed + 1):
            state.squad.append(
                SquadMember(name=f"補充兵#{current_count + i}", status="健康", skill=0)
            )
        events.append(f"【部隊編成】昇進に伴い、直属の部下 {needed}名 が新たに配属された（計 {max_subordinates}名指揮）！")

def check_and_apply_promotion(state: GameState, events: list[str]) -> None:
    p = state.player
    next_rank = p.rank + 1
    if next_rank not in RANKS:
        return

    req = RANKS[next_rank]
    if p.merit < req["req_merit"]:
        return

    eligible = True
    if next_rank in (2, 3):
        eligible = p.literacy >= 1
    elif next_rank == 4:
        eligible = p.literacy >= 2 and (p.stats["指揮"] >= 2 or p.stats["知略"] >= 2)
    elif next_rank == 5:
        eligible = p.literacy >= 2 and p.stats["指揮"] >= 2
    elif next_rank == 6:
        eligible = p.literacy >= 3 and p.stats["指揮"] >= 3 and p.stats["知略"] >= 2

    if eligible:
        p.rank = next_rank
        events.append(f"【昇進達成】累計武功 {p.merit}pt 到達！『{req['name']}』へ昇進（指揮規模 {req['squad_max']}名）！")
        replenish_squad_for_rank(state, events)
    else:
        events.append(f"【昇進保留】武功 {req['req_merit']}pt 到達も、条件（{req['req_stat']}）が未達成。")

