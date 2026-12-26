from __future__ import annotations

from core.config import BATTLE_CFG
from core.dice import DiceRoller
from core.enums import EquipSlot, HealthStatus, NpcRole, OutcomeType, StatType
from core.models import DomainEvent, EnemySoldier, GameState, Player, SquadMember

INJURY_PARTS = ["左肩", "右前腕", "太腿", "脇腹", "額", "左膝"]

# (負傷確率上限%, 負傷理由, 体勢崩れ確率上限%)
_STANDARD_HIT_TABLES: dict[OutcomeType, tuple[int, str, int]] = {
    OutcomeType.CRITICAL_SUCCESS: (4, "不意の流れ矢", 0),
    OutcomeType.SUCCESS_WITH_FRICTION: (10, "相打ちの死角攻撃", 28),
    OutcomeType.STALEMATE: (8, "膠着中の不意の突き", 33),
}


def grant_exp(player: Player, stat: StatType, amount: int, events: list[DomainEvent]) -> None:
    if amount <= 0:
        return
    cur_stat = player.stats.get(stat, 0)
    if cur_stat >= BATTLE_CFG.stat_cap:
        return

    cur = player.exp.get(stat, 0) + amount
    while cur >= 100 and player.stats.get(stat, 0) < BATTLE_CFG.stat_cap:
        cur -= 100
        player.stats[stat] = player.stats.get(stat, 0) + 1
        events.append(DomainEvent("STAT_LEVEL_UP", {"stat": stat.value, "value": player.stats[stat]}))
    player.exp[stat] = 0 if player.stats.get(stat, 0) >= BATTLE_CFG.stat_cap else cur


def apply_equipment_wear(
    player: Player,
    slot: EquipSlot,
    wear_delta: int,
    events: list[DomainEvent],
) -> None:
    eq = player.equipment.get(slot)
    if eq is None or eq.broken:
        return
    eq.wear = min(100, eq.wear + wear_delta)
    if eq.wear >= 100:
        eq.broken = True
        events.append(DomainEvent("EQUIPMENT_BROKEN", {"slot": slot.value, "name": eq.name}))


def apply_squad_casualties(
    roller: DiceRoller,
    squad: list[SquadMember],
    hits: int,
    events: list[DomainEvent],
) -> None:
    alive = [m for m in squad if m.status != HealthStatus.DEAD]
    if not alive or hits <= 0:
        return
    targets = roller._rng.sample(alive, k=min(hits, len(alive)))
    for m in targets:
        part = roller._rng.choice(INJURY_PARTS)
        if m.status == HealthStatus.HEAVY_INJURY or roller.randint(1, 10) <= 3:
            m.status = HealthStatus.DEAD
            m.injury_detail = f"致命傷（{part}）"
            events.append(DomainEvent("SQUAD_MEMBER_KILLED", {"name": m.name, "part": part}))
        elif m.status == HealthStatus.LIGHT_INJURY:
            m.status = HealthStatus.HEAVY_INJURY
            m.injury_detail = f"重傷・{part}"
            events.append(DomainEvent("SQUAD_MEMBER_INJURED", {"name": m.name, "status": m.status.value, "part": part}))
        else:
            m.status = HealthStatus.LIGHT_INJURY
            m.injury_detail = f"軽傷・{part}"
            events.append(DomainEvent("SQUAD_MEMBER_INJURED", {"name": m.name, "status": m.status.value, "part": part}))


def _select_enemy_target(alive_enemies: list[EnemySoldier]) -> EnemySoldier:
    """生存している敵から攻撃対象を選定する（前衛の体勢崩れ敵を最優先）"""
    front = [e for e in alive_enemies if "前列" in e.position]
    pool = front if front else alive_enemies
    unbalanced = [e for e in pool if e.off_balance]
    return unbalanced[0] if unbalanced else pool[0]


def _damage_single_enemy(
    roller: DiceRoller,
    target: EnemySoldier,
    events: list[DomainEvent],
    killer_name: str,
) -> bool:
    """敵兵1体に負傷または致命傷を適用し、撃破（DEAD）になった場合は True を返す"""
    part = roller._rng.choice(INJURY_PARTS)
    lethal_threshold = 8 if target.off_balance else 5

    if target.status == HealthStatus.HEAVY_INJURY or roller.randint(1, 10) <= lethal_threshold:
        target.status = HealthStatus.DEAD
        target.off_balance = False
        target.injury_detail = f"致命傷（{part}貫通）"
        events.append(
            DomainEvent(
                "ENEMY_KILLED",
                {"name": target.label, "weapon": target.weapon, "part": part, "killer": killer_name},
            )
        )
        return True

    next_status = (
        HealthStatus.HEAVY_INJURY
        if target.status == HealthStatus.LIGHT_INJURY
        else HealthStatus.LIGHT_INJURY
    )
    target.status = next_status
    target.off_balance = False
    target.injury_detail = f"{next_status.value}・{part}"
    events.append(
        DomainEvent(
            "ENEMY_INJURED",
            {"name": target.label, "status": next_status.value, "part": part, "killer": killer_name},
        )
    )
    return False


def apply_enemy_casualties(
    roller: DiceRoller,
    enemy_squad: list[EnemySoldier],
    hits: int,
    events: list[DomainEvent],
    killer_name: str = "主人公",
) -> None:
    """敵分隊に指定ヒット数分の損害（負傷・撃破）を適用する"""
    alive = [e for e in enemy_squad if e.status != HealthStatus.DEAD]
    if not alive or hits <= 0:
        return

    for _ in range(min(hits, len(alive))):
        target = _select_enemy_target(alive)
        if _damage_single_enemy(roller, target, events, killer_name):
            alive.remove(target)


def _inflict_direct_player_wound(
    roller: DiceRoller,
    player: Player,
    events: list[DomainEvent],
    reason: str = "",
) -> None:
    part = roller._rng.choice(INJURY_PARTS)
    if player.status == HealthStatus.HEALTHY:
        player.status = HealthStatus.LIGHT_INJURY
        events.append(DomainEvent("PLAYER_INJURED", {"status": player.status.value, "part": part, "reason": reason}))
    elif player.status == HealthStatus.LIGHT_INJURY:
        player.status = HealthStatus.HEAVY_INJURY
        events.append(DomainEvent("PLAYER_INJURED", {"status": player.status.value, "part": part, "reason": reason}))
    else:
        player.status = HealthStatus.DEAD
        events.append(DomainEvent("PLAYER_KILLED", {"part": part}))


def _recover_player_stance_if_needed(player: Player, events: list[DomainEvent]) -> None:
    """行動成功時に体勢崩れ状態であれば体勢を立て直す"""
    if player.off_balance:
        player.off_balance = False
        events.append(DomainEvent("STANCE_RECOVERED", {}))


def _resolve_failure_hit_check(
    roller: DiceRoller,
    player: Player,
    events: list[DomainEvent],
) -> None:
    """行動失敗時の被弾・体勢崩れ判定を行う（体勢崩れ中は追撃リスク増大）"""
    if player.off_balance:
        if roller.d100() <= 60:
            player.off_balance = False
            _inflict_direct_player_wound(roller, player, events, reason="体勢崩れへの追撃")
        else:
            events.append(DomainEvent("NARROW_ESCAPE", {}))
        return

    roll = roller.d100()
    if roll <= 18:
        _inflict_direct_player_wound(roller, player, events, reason="防御をすり抜けた不意の一撃")
    elif roll <= 83:
        player.off_balance = True
        events.append(DomainEvent("STANCE_BROKEN", {}))
    else:
        events.append(DomainEvent("NARROW_ESCAPE", {}))


def resolve_player_hit_check(
    roller: DiceRoller,
    player: Player,
    outcome: OutcomeType,
    events: list[DomainEvent],
) -> None:
    """ターンの勝敗結果に応じて主人公への被弾・体勢崩れを判定する"""
    if outcome in (OutcomeType.CRITICAL_SUCCESS, OutcomeType.SUCCESS_WITH_FRICTION):
        _recover_player_stance_if_needed(player, events)

    if outcome == OutcomeType.FAILURE_WITH_FRICTION:
        _resolve_failure_hit_check(roller, player, events)
        return

    wound_cap, wound_reason, stance_cap = _STANDARD_HIT_TABLES[outcome]
    roll = roller.d100()
    if roll <= wound_cap:
        _inflict_direct_player_wound(roller, player, events, reason=wound_reason)
    elif roll <= stance_cap and not player.off_balance:
        player.off_balance = True
        events.append(DomainEvent("STANCE_BROKEN", {}))


def get_comrade_assist_bonus(state: GameState) -> int:
    comrade = next((n for n in state.npcs if n.role == NpcRole.COMRADE and n.status != HealthStatus.DEAD), None)
    if comrade and comrade.trust >= 25:
        return 1
    return 0


def apply_merit_theft_if_any(
    roller: DiceRoller,
    state: GameState,
    raw_merit: int,
    events: list[DomainEvent],
) -> int:
    if raw_merit <= 0 or state.player.rank >= 4:
        return raw_merit
    noble = next(
        (n for n in state.npcs if n.role == NpcRole.NOBLE_OFFICER and n.status != HealthStatus.DEAD),
        None,
    )
    if noble is None:
        return raw_merit

    theft_chance = max(5, noble.greed - max(0, noble.trust))
    if roller.d100() <= theft_chance:
        stolen = max(1, raw_merit // 2)
        events.append(
            DomainEvent(
                "MERIT_STOLEN",
                {"officer": noble.name, "stolen": stolen, "kept": raw_merit - stolen},
            )
        )
        return raw_merit - stolen
    return raw_merit
