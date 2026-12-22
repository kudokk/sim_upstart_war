from dataclasses import dataclass, field
from typing import Dict, List, Any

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
    stats: Dict[str, int]
    exp: Dict[str, int]
    status: str  # "健康" | "軽傷" | "重傷" | "戦死"
    fatigue: int
    money_copper: int
    equipment: Dict[str, Equipment]
    items: Dict[str, Any]

@dataclass
class SquadMember:
    name: str
    status: str  # "健康" | "軽傷" | "重傷" | "戦死"
    skill: int

@dataclass
class Campaign:
    name: str
    day: int
    turn: int
    ally_gauge: float
    enemy_defense_mod: int
    phase: str

@dataclass
class GameState:
    player: Player
    squad: List[SquadMember]
    campaign: Campaign

@dataclass
class TurnResult:
    turn_number: int
    action_text: str
    stat_used: str
    roll_detail: Dict[str, int]
    outcome_label: str
    merit_gained: int
    local_war_impact: float
    macro_roll: int
    macro_delta: float
    macro_message: str
    new_ally_gauge: float
    events: List[str] = field(default_factory=list)
