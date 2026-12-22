from dataclasses import dataclass, field
from typing import Any
from core.enums import (
    EquipSlot,
    GamePhase,
    HealthStatus,
    OutcomeType,
    StatType,
)


@dataclass
class Equipment:
    name: str
    wear: int = 0
    broken: bool = False


@dataclass
class Player:
    name: str
    age: int
    rank: int
    merit: int
    literacy: int
    stats: dict[StatType, int]
    exp: dict[StatType, int]
    status: HealthStatus
    fatigue: int
    money_copper: int
    equipment: dict[EquipSlot, Equipment]
    items: dict[str, Any]


@dataclass
class SquadMember:
    name: str
    status: HealthStatus
    skill: int


@dataclass
class Campaign:
    name: str
    day: int
    turn: int
    ally_gauge: float
    enemy_defense_mod: int
    phase: GamePhase


@dataclass
class GameState:
    player: Player
    squad: list[SquadMember]
    campaign: Campaign


@dataclass(frozen=True)
class DomainEvent:
    code: str
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RollBreakdown:
    raw: int
    stat: int
    squad: int
    tactic: int
    fatigue: int
    injury: int
    shield: int
    total: int
    target_dc: int
    success: bool
    friction: bool


@dataclass(frozen=True)
class TurnResult:
    turn_number: int
    action_text: str
    stat_used: StatType
    roll: RollBreakdown
    outcome: OutcomeType
    merit_gained: int
    local_war_impact: float
    macro_roll: int
    macro_delta: float
    macro_code: str
    new_ally_gauge: float
    events: list[DomainEvent]
