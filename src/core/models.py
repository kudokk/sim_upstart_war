from dataclasses import dataclass, field
from typing import Any
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, OutcomeType, StatType

@dataclass
class Equipment:
    name: str
    wear: int = 0
    broken: bool = False

@dataclass
class SquadMember:
    name: str
    status: HealthStatus = HealthStatus.HEALTHY
    skill: int = 0
    rank_title: str = "二等槍兵"
    trait: str = "元農民の徴募兵"
    weapon_wear: int = 15
    injury_detail: str = "なし"
    position: str = "最前列・右隣"
    current_action: str = "大盾を構えて槍衾の隙間を塞いでいる"
    quote: str = "「……生き残るしかない」"

@dataclass
class EnemySoldier:
    label: str
    weapon: str
    position: str
    skill: int = 0
    status: HealthStatus = HealthStatus.HEALTHY
    injury_detail: str = "なし"
    next_move: str = "大盾を構え、槍先を低くして踏み込もうとしている"
    off_balance: bool = False          # 追加：体勢崩れ状態（次の合でDC-3・狙い目）
    weakness_hint: str = ""            # 追加：観察能力が高い時に看破できる具体的な隙・弱点

@dataclass
class BattlefieldSector:
    terrain: str = "ぬかるんだ大平原"
    weather: str = "曇天・冷たい小雨"
    left_flank: str = "左翼（第1小隊・48名）：膠着状態（盾壁を維持）"
    right_flank: str = "右翼（第3小隊・44名）：一進一退の激しい槍撃戦"
    enemy_unit: str = "帝国軍・第4徴募歩兵連隊（約3,500名）"
    frontline_note: str = "数千の槍衾がぶつかり合い、見渡す限りの戦列で怒号と金属音が響いている。"
    defense_penalty: int = -2
    engagement_range: str = "至近距離（槍先1.5m・穂先が交錯する間合い）"
    enemy_immediate_move: str = "敵前列が盾を並べ、槍の穂先を揃えて圧力をかけてきている。"
    enemy_squad: list[EnemySoldier] = field(default_factory=list)
    enemy_wave: int = 1
    ally_total_initial: int = 3500
    enemy_total_initial: int = 3800
    ally_total_alive: int = 3500
    enemy_total_alive: int = 3800
    left_flank_men: int = 48
    right_flank_men: int = 44

@dataclass
class Npc:
    npc_id: str
    name: str
    title: str
    role: NpcRole
    trust: int = 0
    greed: int = 20
    status: HealthStatus = HealthStatus.HEALTHY
    note: str = ""

@dataclass
class ActiveOrder:
    order_type: OrderType = OrderType.NONE
    issuer_name: str = ""
    description: str = ""
    dc_penalty: int = 0

    def reset(self) -> None:
        self.order_type = OrderType.NONE
        self.issuer_name = ""
        self.description = ""
        self.dc_penalty = 0

@dataclass
class Player:
    name: str
    age: int
    rank: int = 0
    merit: int = 0
    literacy: int = 15
    stats: dict[StatType, int] = field(default_factory=dict)
    exp: dict[StatType, int] = field(default_factory=dict)
    status: HealthStatus = HealthStatus.HEALTHY
    fatigue: int = 0
    money_copper: int = 20
    equipment: dict[EquipSlot, Equipment] = field(default_factory=dict)
    items: dict[str, int | float] = field(default_factory=dict)
    off_balance: bool = False
    focused_observe: bool = False      # 追加：「観察する」行動をとった次のターンのみ観察眼+2扱い

@dataclass
class Campaign:
    name: str
    day: int = 1
    turn: int = 1
    ally_gauge: float = 45.0
    enemy_defense_mod: int = 0
    phase: GamePhase = GamePhase.BATTLE
    campaign_index: int = 0
    morale: int = 65
    used_tactics: list[str] = field(default_factory=list)
    sector: BattlefieldSector = field(default_factory=BattlefieldSector)

@dataclass
class GameState:
    player: Player
    squad: list[SquadMember]
    campaign: Campaign
    npcs: list[Npc]
    active_order: ActiveOrder = field(default_factory=ActiveOrder)

@dataclass
class SubActionPlan:
    raw_text: str
    stat_used: StatType
    tactic_tag: str
    tactic_bonus: int
    squad_bonus: int
    partner_name: str = ""
    partner_note: str = ""
    enemy_dc_mod: int = 0
    enemy_note: str = ""

@dataclass
class RollBreakdown:
    sub_action: str
    stat_used: StatType
    tactic_tag: str
    raw: int
    stat: int
    squad: int
    tactic: int
    morale_mod: int
    fatigue: int
    injury: int
    shield: int
    anti_tactic_pen: int
    total: int
    target_dc: int
    success: bool
    friction: bool
    partner_note: str = ""
    enemy_note: str = ""

@dataclass
class DomainEvent:
    code: str
    params: dict[str, Any] = field(default_factory=dict)

@dataclass
class TurnResult:
    turn_number: int
    day_number: int
    action_text: str
    sub_rolls: list[RollBreakdown]
    outcome: OutcomeType
    merit_gained: int
    local_war_impact: float
    macro_roll: int
    macro_penalty: int
    macro_delta: float
    macro_code: str
    new_ally_gauge: float
    new_morale: int
    events: list[DomainEvent] = field(default_factory=list)
