import random
from core.models import GameState, Player, SquadMember
from core.dice import roll_d50
from data.master import CRITICAL_DEATH_ROLL

def apply_equipment_wear(player: Player, slot: str, amount: int, events: list[str]) -> None:
    eq = player.equipment[slot]
    if eq.broken:
        return
    eq.wear += amount
    if eq.wear >= 100:
        eq.wear = 100
        eq.broken = True
        events.append(f"【装備破壊】『{eq.name}』が限界を超えて破壊された！")

def apply_squad_casualties(squad: list[SquadMember], count: int, events: list[str]) -> None:
    candidates = [m for m in squad if m.status in ("健康", "軽傷")]
    if not candidates:
        return
    for _ in range(min(count, len(candidates))):
        victim = random.choice(candidates)
        candidates.remove(victim)
        r = random.randint(1, 10)
        if r <= 6:
            victim.status = "軽傷"
            events.append(f"【部下負傷】{victim.name} が『軽傷』を負った！")
        elif r <= 9:
            victim.status = "重傷"
            events.append(f"【部下重傷】{victim.name} が『重傷』を負い戦線離脱！")
        else:
            victim.status = "戦死"
            events.append(f"【部下戦死】{victim.name} が敵の攻撃を受け戦死した……。")

def resolve_player_hit_check(player: Player, events: list[str]) -> int:
    hit_roll = roll_d50()
    danger_limit = 5
    if player.equipment["盾"].broken:
        danger_limit += 3
    if player.fatigue >= 80:
        danger_limit += 2

    if hit_roll == CRITICAL_DEATH_ROLL:
        player.status = "戦死"
        events.append(f"【被弾致命傷(1d50={hit_roll})】急所を貫かれ、カインは戦場に散った……。")
    elif hit_roll <= danger_limit:
        if player.status == "健康":
            player.status = "軽傷"
            events.append(f"【被弾・軽傷(1d50={hit_roll}≦{danger_limit})】敵の攻撃を受け『軽傷』を負った！")
        elif player.status == "軽傷":
            player.status = "重傷"
            events.append(f"【被弾・重傷(1d50={hit_roll}≦{danger_limit})】傷口に追撃を受け『重傷』を負った！")
        else:
            player.status = "戦死"
            events.append(f"【力尽きる(1d50={hit_roll})】重傷の身に追撃を受け戦死した……。")
    else:
        events.append(f"【被弾回避(1d50={hit_roll}>{danger_limit})】直撃を防御・回避し無傷。")
    return hit_roll

def use_field_first_aid(state: GameState) -> list[str]:
    p = state.player
    logs = []
    if p.items.get("水筒(%)", 0) >= 25:
        p.items["水筒(%)"] -= 25
        p.fatigue = max(0, p.fatigue - 15)
        logs.append("真水を飲み、疲労が 15 回復した。")
    if p.status == "軽傷" and p.items.get("包帯(回)", 0) > 0 and p.items.get("軟膏(個)", 0) > 0:
        p.items["包帯(回)"] -= 1
        p.items["軟膏(個)"] -= 1
        p.status = "健康"
        logs.append("包帯と軟膏で応急処置を行い、『軽傷』が回復した！")
    if not logs:
        logs.append("使用できる応急処置物資がないか、処置の必要がありません。")
    return logs
