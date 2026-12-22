import random
from core.config import BATTLE_CFG
from core.enums import EquipSlot, HealthStatus, StatType
from core.models import Player, RollBreakdown, SquadMember


class DiceRoller:
    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()

    def d50(self) -> int:
        return self._rng.randint(1, 50)

    def randint(self, a: int, b: int) -> int:
        return self._rng.randint(a, b)

    def uniform(self, a: float, b: float) -> float:
        return self._rng.uniform(a, b)

    def choice(self, seq: list[SquadMember]) -> SquadMember:
        return self._rng.choice(seq)


def calc_fatigue_penalty(fatigue: int) -> int:
    if fatigue >= 85:
        return -4
    if fatigue >= 70:
        return -3
    if fatigue >= 50:
        return -2
    if fatigue >= 30:
        return -1
    return 0


def calc_injury_penalty(status: HealthStatus) -> int:
    if status == HealthStatus.LIGHT_INJURY:
        return -2
    if status == HealthStatus.HEAVY_INJURY:
        return -5
    return 0


def calc_squad_bonus(squad: list[SquadMember]) -> int:
    healthy = sum(1 for m in squad if m.status == HealthStatus.HEALTHY)
    active = sum(1 for m in squad if m.status in (HealthStatus.HEALTHY, HealthStatus.LIGHT_INJURY))
    if healthy >= 7:
        return 3
    if active >= 5:
        return 2
    if active >= 3:
        return 1
    return 0


def evaluate_action(
    roller: DiceRoller,
    player: Player,
    squad: list[SquadMember],
    stat_key: StatType,
    target_dc: int,
    tactic_bonus: int,
) -> RollBreakdown:
    raw = roller.d50()
    stat_val = player.stats.get(stat_key, 0)
    sq_bonus = calc_squad_bonus(squad)
    fat_pen = calc_fatigue_penalty(player.fatigue)
    inj_pen = calc_injury_penalty(player.status)
    shd_pen = -2 if player.equipment[EquipSlot.SHIELD].broken else 0

    total = raw + stat_val + sq_bonus + tactic_bonus + fat_pen + inj_pen + shd_pen
    return RollBreakdown(
        raw=raw,
        stat=stat_val,
        squad=sq_bonus,
        tactic=tactic_bonus,
        fatigue=fat_pen,
        injury=inj_pen,
        shield=shd_pen,
        total=total,
        target_dc=target_dc,
        success=total >= target_dc,
        friction=raw <= BATTLE_CFG.friction_threshold,
    )
