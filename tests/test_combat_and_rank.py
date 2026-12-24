from pathlib import Path
import sys

import pytest

# srcディレクトリをインポートパスに追加（pyproject.toml未インストール環境対策）
SRC_DIR = Path(__file__).resolve().parent.parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai.action_parser import parse_player_action
from core.combat import (
    check_and_apply_promotion,
    grant_exp,
    step_battle_turn,
    use_field_first_aid,
)
from core.config import BATTLE_CFG, INITIAL_CAMPAIGN, INITIAL_PLAYER, RANK_SPECS
from core.dice import DiceRoller
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, StatType
from core.generator import generate_battlefield, generate_squad
from core.intermission import (
    buy_shop_item,
    deploy_next_campaign,
    perform_camp_activity,
    recruit_squad_replacements,
    repair_equipment,
)
from core.models import (
    ActiveOrder,
    Campaign,
    DomainEvent,
    Equipment,
    GameState,
    Npc,
    Player,
)
from data.storage import load_game, save_game


@pytest.fixture
def sample_state(monkeypatch: pytest.MonkeyPatch) -> GameState:
    """テスト用の標準GameStateを生成（APIキーを無効化してローカル査定で固定）"""
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)

    player = Player(
        name=INITIAL_PLAYER["name"],
        age=INITIAL_PLAYER["age"],
        rank=0,
        merit=0,
        literacy=0,
        stats={StatType(k): v for k, v in INITIAL_PLAYER["stats"].items()},
        exp={StatType(k): v for k, v in INITIAL_PLAYER["exp"].items()},
        status=HealthStatus.HEALTHY,
        fatigue=10,
        money_copper=20,
        equipment={
            EquipSlot(k): Equipment(**v)
            for k, v in INITIAL_PLAYER["equipment"].items()
        },
        items=dict(INITIAL_PLAYER["items"]),
    )

    _, ally_gauge, enemy_def, sector = generate_battlefield(0)
    campaign = Campaign(
        name=INITIAL_CAMPAIGN["name"],
        day=1,
        turn=1,
        ally_gauge=ally_gauge,
        enemy_defense_mod=enemy_def,
        phase=GamePhase.BATTLE,
        campaign_index=0,
        morale=65,
        sector=sector,
    )

    squad = generate_squad(BATTLE_CFG.squad_size)
    npcs = [
        Npc("noble_1", "ヴァレリウス卿", "中隊長", NpcRole.NOBLE_OFFICER, trust=10, greed=30),
        Npc("sgt_1", "バルガス軍曹", "古参軍曹", NpcRole.SERGEANT, trust=30, greed=10),
        Npc("comrade_1", "トマス", "戦友", NpcRole.COMRADE, trust=30, greed=5),
    ]

    return GameState(
        player=player,
        squad=squad,
        campaign=campaign,
        npcs=npcs,
        active_order=ActiveOrder(),
    )


# ==========================================
# 1. 行動分割・査定（action_parser）のテスト
# ==========================================
def test_action_parser_splits_multiple_sub_actions(sample_state: GameState) -> None:
    action_text = "大盾で敵の槍を受け止めつつ、仲間に合図を出して槍で突く"
    plans = parse_player_action(sample_state, action_text)

    assert len(plans) == 3
    assert plans[0].stat_used == StatType.SHIELD
    assert plans[1].stat_used == StatType.COMMAND
    assert plans[2].stat_used == StatType.SPEAR


def test_action_parser_applies_unrealistic_penalty(sample_state: GameState) -> None:
    plans = parse_player_action(sample_state, "単身で敵陣へ正面突破を仕掛ける")
    assert len(plans) == 1
    assert plans[0].enemy_dc_mod >= 3


# ==========================================
# 2. 経験値・能力上限・昇進（combat）のテスト
# ==========================================
def test_grant_exp_level_up_and_stat_cap(sample_state: GameState) -> None:
    p = sample_state.player
    events: list[DomainEvent] = []

    # 経験値250付与 -> 2レベル上昇し、残り経験値50になるはず
    grant_exp(p, StatType.SPEAR, 250, events)
    assert p.stats[StatType.SPEAR] == 2
    assert p.exp[StatType.SPEAR] == 50
    assert sum(1 for e in events if e.code == "STAT_LEVEL_UP") == 2

    # 上限(BATTLE_CFG.stat_cap)を超えないことを確認
    p.stats[StatType.SPEAR] = BATTLE_CFG.stat_cap - 1
    p.exp[StatType.SPEAR] = 0
    grant_exp(p, StatType.SPEAR, 500, events)
    assert p.stats[StatType.SPEAR] == BATTLE_CFG.stat_cap


def test_promotion_requirements_and_blockers(sample_state: GameState) -> None:
    p = sample_state.player
    rank1 = RANK_SPECS[1]  # 一等槍兵: 武功15, 識字10, 槍術2

    # 1. 武功だけ満たしても識字率不足でブロックされる
    p.merit = rank1.min_merit
    p.literacy = 0
    p.stats[StatType.SPEAR] = 2
    events: list[DomainEvent] = []
    check_and_apply_promotion(sample_state, events)
    assert p.rank == 0
    assert any(e.code == "PROMOTION_BLOCKED_LITERACY" for e in events)

    # 2. 識字率を満たしても能力値不足でブロックされる
    p.literacy = rank1.min_literacy
    p.stats[StatType.SPEAR] = 1
    events.clear()
    check_and_apply_promotion(sample_state, events)
    assert p.rank == 0
    assert any(e.code == "PROMOTION_BLOCKED_STATS" for e in events)

    # 3. すべての条件を満たすと昇進する
    p.stats[StatType.SPEAR] = 2
    events.clear()
    check_and_apply_promotion(sample_state, events)
    assert p.rank == 1
    assert any(e.code == "PROMOTED" for e in events)


# ==========================================
# 3. 戦闘ターン進行・応急処置のテスト
# ==========================================
def test_step_battle_turn_progression(sample_state: GameState) -> None:
    roller = DiceRoller(seed=42)
    initial_turn = sample_state.campaign.turn

    res = step_battle_turn(sample_state, "仲間と盾を重ねて槍を突き出す", roller=roller)

    assert res.turn_number == initial_turn
    assert sample_state.campaign.turn == initial_turn + 1
    assert len(res.sub_rolls) >= 1
    assert 0.0 <= sample_state.campaign.ally_gauge <= 100.0


def test_nightfall_consumes_food_and_advances_day(sample_state: GameState) -> None:
    roller = DiceRoller(seed=10)
    sample_state.campaign.turn = BATTLE_CFG.turns_per_day
    initial_food = sample_state.player.items["食糧(日分)"]

    res = step_battle_turn(sample_state, "盾を構えて警戒する", roller=roller)

    assert sample_state.campaign.day == 2
    assert sample_state.player.items["食糧(日分)"] == initial_food - 1.0
    assert any(e.code == "DAY_PASSED_FED" for e in res.events)


def test_use_field_first_aid(sample_state: GameState) -> None:
    p = sample_state.player
    p.status = HealthStatus.HEAVY_INJURY
    p.off_balance = True
    p.items["包帯"] = 1

    events = use_field_first_aid(sample_state)

    assert p.status == HealthStatus.LIGHT_INJURY
    assert p.off_balance is False
    assert p.items["包帯"] == 0
    assert any(e.code == "FIRST_AID_USED" for e in events)


# ==========================================
# 4. 陣中・幕間フェーズ（intermission）のテスト
# ==========================================
def test_intermission_activities_and_deployment(sample_state: GameState) -> None:
    p = sample_state.player
    p.money_copper = 50
    p.equipment[EquipSlot.SHIELD].wear = 60

    # 装備修理
    ev_repair = repair_equipment(sample_state, EquipSlot.SHIELD)
    assert p.equipment[EquipSlot.SHIELD].wear == 0
    assert any(e.code == "EQUIPMENT_REPAIRED" for e in ev_repair)

    # 戦死した分隊員の補充
    sample_state.squad[0].status = HealthStatus.DEAD
    sample_state.squad[1].status = HealthStatus.DEAD
    ev_recruit = recruit_squad_replacements(sample_state)
    assert len(sample_state.squad) == BATTLE_CFG.squad_size
    assert any(e.code == "SQUAD_REPLACED" for e in ev_recruit)

    # 次期戦役への出陣
    sample_state.active_order = ActiveOrder(OrderType.RECKLESS_CHARGE, "上官", "突撃せよ", 2)
    ev_deploy = deploy_next_campaign(sample_state)
    assert sample_state.campaign.campaign_index == 1
    assert sample_state.campaign.phase == GamePhase.BATTLE
    assert sample_state.active_order.order_type == OrderType.NONE
    assert any(e.code == "NEXT_CAMPAIGN_DEPLOYED" for e in ev_deploy)


# ==========================================
# 5. セーブ＆ロード（storage）の往復テスト
# ==========================================
def test_save_and_load_roundtrip(sample_state: GameState, tmp_path: Path) -> None:
    save_file = tmp_path / "test_save.json"
    logs = ["第1ターン：戦列が激突した。", "第2ターン：敵前衛を押し返した。"]

    save_game(sample_state, logs, path=save_file)
    loaded_state, loaded_logs = load_game(path=save_file)

    assert loaded_state.player.name == sample_state.player.name
    assert loaded_state.player.stats == sample_state.player.stats
    assert loaded_state.campaign.name == sample_state.campaign.name
    assert len(loaded_state.squad) == len(sample_state.squad)
    assert loaded_logs == logs
