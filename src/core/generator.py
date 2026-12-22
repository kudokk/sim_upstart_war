import random
from core.enums import HealthStatus
from core.models import BattlefieldSector, SquadMember

FIRST_NAMES = [
    "ガレン", "トーマス", "ハンス", "ロルフ", "ユリアン", "マルク",
    "ベネディクト", "クルト", "オットー", "レオ", "エリック", "ルーカス",
    "ヴィクトル", "ヨハン", "セバスチャン", "フリッツ", "ミハイル", "テオ",
]

SOLDIER_TRAITS = [
    ("一等槍兵", "元鍛冶屋見習い・腕力自慢", 1),
    ("一等槍兵", "古参の生き残り・冷静沈着", 1),
    ("二等槍兵", "元木こり・持久力がある", 0),
    ("二等槍兵", "隣村の農民・家族思い", 0),
    ("二等槍兵", "元猟師・目が利く", 0),
    ("二等槍兵", "元荷馬車引き・大柄", 0),
    ("二等槍兵", "新兵・怯えているが必死", 0),
]

BATTLE_PREFIXES = [
    "ヴァル川渡河", "灰の丘陵", "黒森の街道", "旧国境砦",
    "赤土の盆地", "霧の湿地帯", "石橋の要衝", "焼けた穀倉地帯",
]

BATTLE_SUFFIXES = [
    "遭遇戦", "防衛戦", "突破戦", "消耗戦", "包囲戦", "争奪戦",
]

TERRAINS = [
    "ぬかるんだ泥濘地（足場悪化・突撃困難）",
    "緩やかな丘陵と疎林（遮蔽物あり）",
    "燃える荷車と柵が散乱する街道",
    "浅瀬の川岸と低い石垣（防御有利）",
    "視界の開けた荒れ地（矢衾に注意）",
]

WEATHERS = [
    "冷たい小雨（視界やや不良・泥濘）",
    "厚い曇天・無風",
    "強い横風と砂塵（遠距離射撃に悪影響）",
    "朝霧が立ち込める薄暗い空",
    "晴天・乾いた風",
]

ENEMY_UNITS = [
    "ガレリア帝国・第4重装槍兵大隊",
    "ガレリア帝国・辺境徴募歩兵連隊",
    "ガレリア帝国・鉄兜突撃中隊",
    "ガレリア帝国・第2弓騎兵支援中隊",
    "ガレリア帝国・古参傭兵槍兵団",
]

FLANK_STATUSES = [
    "善戦・敵前衛を押し込み中",
    "膠着状態・盾壁を維持",
    "苦戦・敵の猛攻を受け後退気味",
    "混乱・指揮系統が乱れつつある",
    "再編中・負傷者を後送している",
]

def generate_random_soldier(
    rng: random.Random | None = None,
    used_names: set[str] | None = None,
    min_skill: int = 0,
) -> SquadMember:
    r = rng or random.Random()
    used = used_names or set()
    candidates = [n for n in FIRST_NAMES if n not in used] or FIRST_NAMES
    name = r.choice(candidates)
    rank_title, trait, base_skill = r.choice(SOLDIER_TRAITS)
    return SquadMember(
        name=name,
        status=HealthStatus.HEALTHY,
        skill=max(min_skill, base_skill),
        rank_title=rank_title,
        trait=trait,
    )

def generate_initial_squad(rng: random.Random | None = None) -> list[SquadMember]:
    """第2小隊・第1分隊の同僚兵士（初期3名）をランダム生成"""
    r = rng or random.Random()
    used: set[str] = set()
    members: list[SquadMember] = []
    for _ in range(3):
        m = generate_random_soldier(r, used)
        used.add(m.name)
        members.append(m)
    return members

def generate_battlefield(
    campaign_index: int,
    rng: random.Random | None = None,
) -> tuple[str, float, int, BattlefieldSector]:
    """大戦内の戦役名・初期ゲージ・敵防御修正・周辺戦況をランダム生成"""
    r = rng or random.Random()
    prefix = r.choice(BATTLE_PREFIXES)
    suffix = r.choice(BATTLE_SUFFIXES)
    name = f"第{campaign_index + 1}次戦役：{prefix}{suffix}"

    # 戦役が進むほど敵の防御・練度が上がる
    ally_gauge = round(r.uniform(43.0, 52.0), 1)
    enemy_defense_mod = -campaign_index

    sector = BattlefieldSector(
        terrain=r.choice(TERRAINS),
        weather=r.choice(WEATHERS),
        left_flank=f"左翼（第1小隊）：{r.choice(FLANK_STATUSES)}",
        right_flank=f"右翼（第3小隊）：{r.choice(FLANK_STATUSES)}",
        enemy_unit=r.choice(ENEMY_UNITS),
        frontline_note="両軍の槍衾が至近距離で睨み合い、怒号と金属音が響いている。",
    )
    return name, ally_gauge, enemy_defense_mod, sector

def update_battlefield_sector(
    sector: BattlefieldSector,
    ally_gauge: float,
    macro_code: str,
    rng: random.Random | None = None,
) -> None:
    """ターン経過に伴い左右翼や戦場の様子を動的に更新する"""
    r = rng or random.Random()
    if r.randint(1, 100) <= 55:
        sector.left_flank = f"左翼（第1小隊）：{r.choice(FLANK_STATUSES)}"
    if r.randint(1, 100) <= 55:
        sector.right_flank = f"右翼（第3小隊）：{r.choice(FLANK_STATUSES)}"

    if macro_code == "MACRO_BREAKTHROUGH":
        sector.frontline_note = "味方他部隊が敵戦線の一角を突破！敵陣に動揺が広がっている。"
    elif macro_code == "MACRO_COLLAPSE":
        sector.frontline_note = "味方隣接部隊が崩れ始め、側面からの包囲の危機が迫っている！"
    elif ally_gauge >= 70.0:
        sector.frontline_note = "敵軍の隊列が乱れ、後退の兆しが見え始めている。押し切る好機だ。"
    elif ally_gauge <= 30.0:
        sector.frontline_note = "自軍の損耗が激しく、陣形維持すら限界に近い防衛戦となっている。"
    else:
        sector.frontline_note = "一進一退の激しい消耗戦が続き、前線には負傷者の呻きと泥が満ちている。"
