from core.models import GameState, Player, Equipment, Campaign
from data.master import CAMPAIGNS

def create_new_game(player_name: str = "カイン") -> GameState:
    """
    貧しい農民出身の徴募兵（二等槍兵・武功0pt・識字0・部下0名）からゲームを開始する。
    """
    player = Player(
        name=player_name,
        age=17,
        rank=1,
        merit=0,
        literacy=0,
        stats={"白兵": 0, "射撃": 0, "指揮": 0, "知略": 0, "耐久": 1, "交渉": 0},
        exp={"白兵": 0, "射撃": 0, "指揮": 0, "知略": 0, "耐久": 0, "交渉": 0},
        status="健康",
        fatigue=0,
        money_copper=5,  # 村を出る時に親から渡された銅貨5枚のみ
        equipment={
            "長槍": Equipment(name="支給品・木柄の徴募兵用長槍", wear=15, broken=False),
            "盾": Equipment(name="支給品・粗末な木製丸盾", wear=20, broken=False),
            "兜": Equipment(name="錆びた中古鉄兜", wear=25, broken=False),
            "鎧": Equipment(name="薄手の布製ギャンベゾン", wear=20, broken=False),
            "副武装": Equipment(name="農作業用の小刀", wear=10, broken=False),
        },
        items={
            "食糧(日分)": 2.0,
            "水筒(%)": 100,
            "包帯(回)": 1,
            "薬草酒(本)": 0,
            "軟膏(個)": 0,
            "火打石": 1,
        },
    )

    first_camp = CAMPAIGNS[0]
    campaign = Campaign(
        name=first_camp["name"],
        day=1,
        turn=1,
        ally_gauge=first_camp["ally_gauge"],
        enemy_defense_mod=first_camp["enemy_defense_mod"],
        phase="battle",
    )

    # 二等槍兵の間は直属の部下なし（squad = []）
    return GameState(player=player, squad=[], campaign=campaign)

