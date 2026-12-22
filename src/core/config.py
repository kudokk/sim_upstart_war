from dataclasses import dataclass
from typing import Any
from core.enums import EquipSlot, StatType


@dataclass(frozen=True)
class RankSpec:
    rank_id: int
    name: str
    req_merit: int
    req_literacy: int
    req_desc: str
    squad_max: int
    war_cap: float


RANK_SPECS: dict[int, RankSpec] = {
    1: RankSpec(1, "二等槍兵", 0, 0, "なし", 0, 1.0),
    2: RankSpec(2, "一等槍兵", 20, 1, "識字1以上", 0, 2.0),
    3: RankSpec(3, "伍長（分隊長）", 50, 1, "識字1以上", 10, 3.5),
    4: RankSpec(4, "軍曹（小隊長）", 120, 2, "識字2以上 & (指揮2 or 知略2)", 30, 6.0),
    5: RankSpec(5, "曹長（小隊長補佐/先任）", 220, 2, "識字2以上 & 指揮2以上", 40, 8.0),
    6: RankSpec(6, "少尉（中隊長代理）", 350, 3, "識字3以上 & 指揮3 & 知略2", 100, 15.0),
}


def meets_rank_stat_requirement(rank_id: int, stats: dict[StatType, int]) -> bool:
    if rank_id == 4:
        return stats[StatType.COMMAND] >= 2 or stats[StatType.TACTICS] >= 2
    if rank_id == 5:
        return stats[StatType.COMMAND] >= 2
    if rank_id == 6:
        return stats[StatType.COMMAND] >= 3 and stats[StatType.TACTICS] >= 2
    return True


@dataclass(frozen=True)
class BattleConstants:
    friction_threshold: int = 25
    critical_death_roll: int = 1
    base_danger_limit: int = 5
    broken_shield_danger_add: int = 3
    high_fatigue_threshold: int = 80
    high_fatigue_danger_add: int = 2
    intermission_days: int = 3


BATTLE_CFG = BattleConstants()

CAMPAIGNS: list[dict[str, Any]] = [
    {"name": "第一次戦役【国境の村・小規模遭遇戦】", "ally_gauge": 48.0, "enemy_defense_mod": 0},
    {"name": "第二次戦役【黒鉄の砦・防衛戦】", "ally_gauge": 45.0, "enemy_defense_mod": -2},
    {"name": "第三次戦役【アルダリア大平原・六万大会戦】", "ally_gauge": 46.0, "enemy_defense_mod": -3},
    {"name": "第四次戦役【帝国最終防衛線『ヴァル・カザフ要塞』総攻撃】", "ally_gauge": 52.0, "enemy_defense_mod": -4},
]

CAMPAIGN_REWARD_COPPER: dict[int, int] = {
    1: 12,
    2: 20,
    3: 45,
    4: 80,
    5: 130,
    6: 220,
}

SHOP_ITEMS: list[dict[str, Any]] = [
    {"id": "1", "category": "equip", "slot": EquipSlot.MAIN_WEAPON, "name": "鋼鉄製スパイク付き長槍(3.2m)", "price": 18, "desc": "白兵・対騎兵の主力武器"},
    {"id": "2", "category": "equip", "slot": EquipSlot.SHIELD, "name": "王国軍制式 大型鉄張り丸盾", "price": 15, "desc": "矢と剣撃を防ぐ頑丈な大盾"},
    {"id": "3", "category": "equip", "slot": EquipSlot.ARMOR, "name": "革補強ギャンベゾン", "price": 10, "desc": "軽装兵向けの厚手綿入れ防具"},
    {"id": "4", "category": "equip", "slot": EquipSlot.ARMOR, "name": "下士官用 軽鎖帷子＋ギャンベゾン", "price": 24, "desc": "斬撃に強い二重装甲"},
    {"id": "5", "category": "item", "key": "包帯(回)", "amount": 1, "name": "清潔な麻布包帯(1回分)", "price": 2, "desc": "軽傷の応急処置に使用"},
    {"id": "6", "category": "item", "key": "軟膏(個)", "amount": 1, "name": "薬草の傷軟膏(1個)", "price": 3, "desc": "包帯と併用して軽傷を回復"},
    {"id": "7", "category": "item", "key": "薬草酒(本)", "amount": 1, "name": "上等な薬草酒(1本)", "price": 4, "desc": "戦間期の休養回復量を増加"},
    {"id": "8", "category": "item", "key": "火打石", "amount": 1, "name": "火打石セット", "price": 2, "desc": "火攻め・野営工作に使用"},
]
