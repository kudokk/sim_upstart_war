from dataclasses import dataclass
from core.enums import EquipSlot, HealthStatus, StatType

@dataclass(frozen=True)
class RankSpec:
    rank: int
    name: str
    min_merit: int
    min_literacy: int
    min_stats: dict[StatType, int]
    war_cap: float
    daily_pay: int

RANK_SPECS: list[RankSpec] = [
    RankSpec(0, "二等徴募兵", 0, 0, {}, 0.1, 2),
    RankSpec(1, "一等槍兵", 15, 10, {StatType.SPEAR: 2}, 0.2, 4),
    RankSpec(2, "分隊長", 45, 25, {StatType.SPEAR: 3, StatType.TACTICS: 2}, 0.4, 8),
    RankSpec(3, "小隊長", 95, 45, {StatType.TACTICS: 4, StatType.COMMAND: 3}, 0.7, 15),
    RankSpec(4, "中隊長", 170, 65, {StatType.TACTICS: 6, StatType.COMMAND: 5}, 1.1, 30),
    RankSpec(5, "大隊長", 280, 80, {StatType.TACTICS: 8, StatType.COMMAND: 7}, 1.6, 60),
]

@dataclass(frozen=True)
class BattleConfig:
    base_dc: int = 12
    turns_per_day: int = 12
    intermission_days: int = 3
    friction_band: int = 3
    stat_cap: int = 12
    squad_size: int = 5

BATTLE_CFG = BattleConfig()

INITIAL_PLAYER = {
    "name": "カイル",
    "age": 18,
    "rank": 0,
    "merit": 0,
    "literacy": 0,
    "stats": {
        StatType.SPEAR.value: 0,
        StatType.SHIELD.value: 0,
        StatType.ENDURANCE.value: 1,
        StatType.OBSERVE.value: 0,
        StatType.TACTICS.value: 0,
        StatType.COMMAND.value: 0,
    },
    "exp": {st.value: 0 for st in StatType},
    "status": HealthStatus.HEALTHY.value,
    "fatigue": 10,
    "money_copper": 5,
    "equipment": {
        EquipSlot.MAIN_WEAPON.value: {"name": "支給の鉄穂槍", "wear": 10, "broken": False},
        EquipSlot.SHIELD.value: {"name": "鉄縁の木製大盾", "wear": 15, "broken": False},
        EquipSlot.ARMOR.value: {"name": "継ぎ接ぎの革胸当て", "wear": 12, "broken": False},
    },
    "items": {"包帯": 1, "食糧(日分)": 3},
}

INITIAL_CAMPAIGN = {
    "name": "第1次戦役：アッシュフォード大平原の会戦",
    "day": 1,
    "turn": 1,
    "ally_gauge": 45.0,
    "enemy_defense_mod": 0,
    "morale": 65,
}

SHOP_ITEMS: dict[str, int] = {
    "包帯": 8,
    "食糧(日分)": 5,
}

def get_next_rank_requirement(current_rank: int) -> RankSpec | None:
    if current_rank + 1 < len(RANK_SPECS):
        return RANK_SPECS[current_rank + 1]
    return None
