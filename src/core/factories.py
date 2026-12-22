from core.config import CAMPAIGNS
from core.enums import EquipSlot, GamePhase, HealthStatus, StatType
from core.models import Campaign, Equipment, GameState, Player


def create_new_game(player_name: str = "カイン") -> GameState:
    player = Player(
        name=player_name,
        age=17,
        rank=1,
        merit=0,
        literacy=0,
        stats={
            StatType.MELEE: 0,
            StatType.RANGED: 0,
            StatType.COMMAND: 0,
            StatType.TACTICS: 0,
            StatType.ENDURANCE: 1,
            StatType.NEGOTIATION: 0,
        },
        exp={s: 0 for s in StatType},
        status=HealthStatus.HEALTHY,
        fatigue=0,
        money_copper=5,
        equipment={
            EquipSlot.MAIN_WEAPON: Equipment(name="支給品・木柄の徴募兵用長槍", wear=15),
            EquipSlot.SHIELD: Equipment(name="支給品・粗末な木製丸盾", wear=20),
            EquipSlot.HELMET: Equipment(name="錆びた中古鉄兜", wear=25),
            EquipSlot.ARMOR: Equipment(name="薄手の布製ギャンベゾン", wear=20),
            EquipSlot.SUB_WEAPON: Equipment(name="農作業用の小刀", wear=10),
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

    first = CAMPAIGNS[0]
    campaign = Campaign(
        name=first["name"],
        day=1,
        turn=1,
        ally_gauge=first["ally_gauge"],
        enemy_defense_mod=first["enemy_defense_mod"],
        phase=GamePhase.BATTLE,
    )

    return GameState(player=player, squad=[], campaign=campaign)
