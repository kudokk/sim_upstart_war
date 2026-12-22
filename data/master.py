from typing import Dict, List, Any

RANKS: Dict[int, Dict[str, Any]] = {
    1: {"name": "二等槍兵", "req_merit": 0,   "req_stat": "なし", "squad_max": 0,   "war_cap": 1.0},
    2: {"name": "一等槍兵", "req_merit": 20,  "req_stat": "識字1以上", "squad_max": 0,   "war_cap": 2.0},
    3: {"name": "伍長（分隊長）", "req_merit": 50,  "req_stat": "識字1以上", "squad_max": 10,  "war_cap": 3.5},
    4: {"name": "軍曹（小隊長）", "req_merit": 120, "req_stat": "識字2以上 & (指揮2 or 知略2)", "squad_max": 30,  "war_cap": 6.0},
    5: {"name": "曹長（小隊長補佐/先任）", "req_merit": 220, "req_stat": "識字2以上 & 指揮2以上", "squad_max": 40,  "war_cap": 8.0},
    6: {"name": "少尉（中隊長代理）", "req_merit": 350, "req_stat": "識字3以上 & 指揮3 & 知略2", "squad_max": 100, "war_cap": 15.0},
}

# 戦役シナリオ定義（第一次戦役から順に進む）
CAMPAIGNS: List[Dict[str, Any]] = [
    {"name": "第一次戦役【国境の村・小規模遭遇戦】", "ally_gauge": 48.0, "enemy_defense_mod": 0},
    {"name": "第二次戦役【黒鉄の砦・防衛戦】", "ally_gauge": 45.0, "enemy_defense_mod": -2},
    {"name": "第三次戦役【アルダリア大平原・六万大会戦】", "ally_gauge": 46.0, "enemy_defense_mod": -3},
    {"name": "第四次戦役【帝国最終防衛線『ヴァル・カザフ要塞』総攻撃】", "ally_gauge": 52.0, "enemy_defense_mod": -4},
]

FRICTION_THRESHOLD = 25
CRITICAL_DEATH_ROLL = 1

# 戦間期（陣中駐屯・再編期間）の設定
INTERMISSION_DAYS_DEFAULT = 3

# 戦役勝利時の階級別報奨金（銅貨換算）
CAMPAIGN_REWARD_COPPER: Dict[int, int] = {
    1: 12,  # 二等兵
    2: 20,  # 一等兵（銀貨1枚相当）
    3: 45,  # 伍長（銀貨2枚＋銅貨5枚相当）
    4: 80,  # 軍曹（銀貨4枚相当）
    5: 130, # 曹長
    6: 220, # 少尉
}

# 従軍鍛冶屋・商人ショップ品目
SHOP_ITEMS: List[Dict[str, Any]] = [
    {"id": "1", "category": "equip", "slot": "長槍", "name": "鋼鉄製スパイク付き長槍(3.2m)", "price": 18, "desc": "白兵・対騎兵の主力武器"},
    {"id": "2", "category": "equip", "slot": "盾",   "name": "王国軍制式 大型鉄張り丸盾",   "price": 15, "desc": "矢と剣撃を防ぐ頑丈な大盾"},
    {"id": "3", "category": "equip", "slot": "鎧",   "name": "革補強ギャンベゾン",           "price": 10, "desc": "軽装兵向けの厚手綿入れ防具"},
    {"id": "4", "category": "equip", "slot": "鎧",   "name": "下士官用 軽鎖帷子＋ギャンベゾン", "price": 24, "desc": "斬撃に強い二重装甲"},
    {"id": "5", "category": "item",  "key": "包帯(回)",   "amount": 1, "name": "清潔な麻布包帯(1回分)", "price": 2, "desc": "軽傷の応急処置に使用"},
    {"id": "6", "category": "item",  "key": "軟膏(個)",   "amount": 1, "name": "薬草の傷軟膏(1個)",     "price": 3, "desc": "包帯と併用して軽傷を回復"},
    {"id": "7", "category": "item",  "key": "薬草酒(本)", "amount": 1, "name": "上等な薬草酒(1本)",     "price": 4, "desc": "戦間期の休養回復量を増加"},
    {"id": "8", "category": "item",  "key": "火打石",     "amount": 1, "name": "火打石セット",           "price": 2, "desc": "火攻め・野営工作に使用"},
]