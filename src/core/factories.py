from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, StatType
from core.generator import generate_battlefield, generate_initial_squad
from core.models import ActiveOrder, Campaign, Equipment, GameState, Npc, Player

def create_initial_npcs() -> list[Npc]:
    return [
        Npc(
            npc_id="noble_valerius",
            name="ヴァレンティヌス子爵",
            title="第3中隊長・貴族将校",
            role=NpcRole.NOBLE_OFFICER,
            trust=-15,
            greed=8,
            note="平民兵を消耗品と見なし、無茶な命令と武功の横取りを行う。",
        ),
        Npc(
            npc_id="nco_darius",
            name="ダリウス軍曹",
            title="第2小隊長・叩き上げ",
            role=NpcRole.VETERAN_NCO,
            trust=10,
            greed=1,
            note="歴戦の古参兵。無謀な行動は叱責するが、生き残れば正当に評価する。",
        ),
        Npc(
            npc_id="comrade_bard",
            name="バルド",
            title="同郷の徴募槍兵（18歳）",
            role=NpcRole.COMRADE,
            trust=25,
            greed=0,
            note="同じ村から徴兵された戦友。信頼を深めると戦場で背中を守ってくれる。",
        ),
        Npc(
            npc_id="enemy_georg",
            name="ゲオルク大隊長",
            title="帝国軍・鉄壁重装歩兵大隊長",
            role=NpcRole.ENEMY_COMMANDER,
            trust=-80,
            greed=2,
            note="王国軍の前線を幾度も粉砕した帝国の猛将。",
        ),
    ]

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

    camp_name, ally_gauge, enemy_mod, sector = generate_battlefield(0)
    campaign = Campaign(
        name=camp_name,
        day=1,
        turn=1,
        ally_gauge=ally_gauge,
        enemy_defense_mod=enemy_mod,
        phase=GamePhase.BATTLE,
        sector=sector,
    )

    return GameState(
        player=player,
        squad=generate_initial_squad(),
        campaign=campaign,
        npcs=create_initial_npcs(),
        active_order=ActiveOrder(),
    )
