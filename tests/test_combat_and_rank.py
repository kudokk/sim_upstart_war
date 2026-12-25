from pathlib import Path
import sys

import pytest

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ai.action_parser import parse_player_action
from core.combat import (
    advance_to_next_day,
    check_and_apply_promotion,
    perform_night_action,
    rebalance_frontline_formations,
    step_battle_turn,
    use_field_first_aid,
)
from core.config import BATTLE_CFG, INITIAL_CAMPAIGN, INITIAL_PLAYER
from core.dice import DiceRoller
from core.enums import EquipSlot, GamePhase, HealthStatus, StatType
from core.generator import generate_battlefield, generate_squad
from core.models import ActiveOrder, Campaign, Equipment, GameState, Player


@pytest.fixture
def sample_state() -> GameState:
    player = Player(
        name=INITIAL_PLAYER["name"],
        age=INITIAL_PLAYER["age"],
        rank=INITIAL_PLAYER["rank"],
        merit=INITIAL_PLAYER["merit"],
        literacy=INITIAL_PLAYER["literacy"],
        stats={StatType(k): v for k, v in INITIAL_PLAYER["stats"].items()},
        exp={StatType(k): v for k, v in INITIAL_PLAYER["exp"].items()},
        status=HealthStatus(INITIAL_PLAYER["status"]),
        fatigue=INITIAL_PLAYER["fatigue"],
        money_copper=INITIAL_PLAYER["money_copper"],
        equipment={EquipSlot(k): Equipment(**v) for k, v in INITIAL_PLAYER["equipment"].items()},
        items=dict(INITIAL_PLAYER["items"]),
        off_balance=False,
    )
    name, ally_gauge, enemy_def, sector = generate_battlefield(0)
    campaign = Campaign(
        name=name,
        day=INITIAL_CAMPAIGN["day"],
        turn=INITIAL_CAMPAIGN["turn"],
        ally_gauge=ally_gauge,
        enemy_defense_mod=enemy_def,
        phase=GamePhase.BATTLE,
        campaign_index=0,
        morale=INITIAL_CAMPAIGN["morale"],
        sector=sector,
    )
    return GameState(
        player=player,
        squad=generate_squad(5),
        campaign=campaign,
        npcs=[],
        active_order=ActiveOrder(),
    )


def test_action_parser_splits_multiple_sub_actions(sample_state: GameState) -> None:
    action_text = "大盾で敵の槍を受け止めつつ、仲間に合図を出して槍で突く"
    plans = parse_player_action(sample_state, action_text)

    assert len(plans) == 3
    assert plans[0].stat_used == StatType.SHIELD
    assert plans[1].stat_used == StatType.COMMAND
    assert plans[2].stat_used == StatType.SPEAR


def test_battle_turn_advances_turn_and_records_logs(sample_state: GameState) -> None:
    rng = DiceRoller(seed=42)
    res = step_battle_turn(sample_state, "大盾を構えて槍で牽制する", roller=rng)

    assert res.turn_number == 1
    assert sample_state.campaign.turn == 2
    assert len(res.sub_rolls) == 1
    assert 0.0 <= sample_state.campaign.ally_gauge <= 100.0


def test_promotion_requires_both_merit_and_literacy(sample_state: GameState) -> None:
    p = sample_state.player
    p.rank = 0
    p.merit = 100
    p.literacy = 0

    events_no_lit: list = []
    check_and_apply_promotion(sample_state, events_no_lit)
    assert p.rank == 0

    p.literacy = 5
    events_ok: list = []
    check_and_apply_promotion(sample_state, events_ok)
    assert p.rank == 1
    assert any(ev.code == "PROMOTED" for ev in events_ok)


def test_field_first_aid_consumes_bandage_and_heals(sample_state: GameState) -> None:
    p = sample_state.player
    p.status = HealthStatus.LIGHT_INJURY
    p.off_balance = True
    initial_bandages = p.items.get("包帯", 0)

    evs = use_field_first_aid(sample_state)
    assert p.items["包帯"] == initial_bandages - 1
    assert p.status == HealthStatus.HEALTHY
    assert p.off_balance is False
    assert any(ev.code == "FIRST_AID_APPLIED" for ev in evs)


def test_nightfall_enters_night_camp_and_next_day_consumes_food(sample_state: GameState) -> None:
    c = sample_state.campaign
    p = sample_state.player
    c.turn = BATTLE_CFG.turns_per_day  # 6ターン目
    c.ally_gauge = 50.0
    initial_food = p.items.get("食糧(日分)", 0.0)

    rng = DiceRoller(seed=7)
    res = step_battle_turn(sample_state, "盾を構えて日没まで戦列を維持する", roller=rng)

    # 勝利・敗北が決着していなければ夜営フェーズへ移行し、日はまだ跨がない
    if 0.0 < c.ally_gauge < 100.0 and p.status != HealthStatus.DEAD:
        assert c.phase == GamePhase.NIGHT_CAMP
        assert c.day == 1
        assert any(ev.code == "NIGHTFALL_REACHED" for ev in res.events)

        # 夜営で休息し、翌朝へ進むタイミングで日が跨ぎ食糧が消費される
        rest_evs = perform_night_action(sample_state, "rest")
        assert any(ev.code == "NIGHT_REST" for ev in rest_evs)

        next_evs = advance_to_next_day(sample_state)
        assert c.phase == GamePhase.BATTLE
        assert c.day == 2
        assert p.items["食糧(日分)"] == round(initial_food - 1.0, 1)
        assert any(ev.code == "DAY_PASSED_FED" for ev in next_evs)


def test_night_camp_retreat_transitions_to_intermission(sample_state: GameState) -> None:
    c = sample_state.campaign
    c.phase = GamePhase.NIGHT_CAMP
    c.morale = 40

    evs = perform_night_action(sample_state, "retreat")
    assert c.phase == GamePhase.INTERMISSION
    assert c.morale == 25
    assert any(ev.code == "TACTICAL_RETREAT" for ev in evs)


def test_nightfall_auto_replenishes_broken_gear_and_casualties(sample_state: GameState) -> None:
    c = sample_state.campaign
    p = sample_state.player
    c.turn = BATTLE_CFG.turns_per_day
    c.ally_gauge = 55.0  # 自軍優勢

    # 主人公の盾を破損させ、分隊員1名と敵1名を戦死状態にする
    shield = p.equipment[EquipSlot.SHIELD]
    shield.broken = True
    shield.wear = 100
    sample_state.squad[0].status = HealthStatus.DEAD
    c.sector.enemy_squad[0].status = HealthStatus.DEAD

    rng = DiceRoller(seed=10)
    res = step_battle_turn(sample_state, "戦列を固めて日没を待つ", roller=rng)

    if c.phase == GamePhase.NIGHT_CAMP:
        assert shield.broken is False
        assert shield.wear == 65
        assert sum(1 for m in sample_state.squad if m.status != HealthStatus.DEAD) == BATTLE_CFG.squad_size
        assert sum(1 for e in c.sector.enemy_squad if e.status != HealthStatus.DEAD) == 5
        assert any(ev.code == "NIGHT_EQUIPMENT_ISSUED" for ev in res.events)
        assert any(ev.code == "NIGHT_SQUAD_REPLACED" for ev in res.events)


def test_scavenge_dead_mate_gear_repairs_broken_shield(sample_state: GameState) -> None:
    p = sample_state.player
    p.stats[StatType.OBSERVE] = 15  # 確実に回収成功させるため観察を高めに設定
    shield = p.equipment[EquipSlot.SHIELD]
    shield.broken = True
    shield.wear = 100
    sample_state.squad[0].status = HealthStatus.DEAD

    rng = DiceRoller(seed=1)
    res = step_battle_turn(sample_state, "戦死した仲間の盾を拾う", roller=rng)

    assert any(r.success for r in res.sub_rolls)
    assert shield.broken is False
    assert shield.wear == 45
    assert any(ev.code == "EQUIPMENT_RECLAIMED" for ev in res.events)


def test_combo_bonus_applies_on_subsequent_sub_action(sample_state: GameState) -> None:
    p = sample_state.player
    p.stats[StatType.SPEAR] = 20  # 1つ目の行動を確実に成功させる
    p.stats[StatType.SHIELD] = 0

    rng = DiceRoller(seed=3)
    res = step_battle_turn(sample_state, "長槍で敵を牽制して大盾を構える", roller=rng)

    assert len(res.sub_rolls) >= 2
    assert res.sub_rolls[0].success is True
    assert "前段成功の流れ(+2)" in res.sub_rolls[1].partner_note


def test_frontline_rebalance_steps_up_second_row(sample_state: GameState) -> None:
    # 自軍の最前列左翼を戦死させ、第2列の兵が自動で繰り上がるか確認
    left_mate = next(m for m in sample_state.squad if "左" in m.position and "第2列" not in m.position)
    left_mate.status = HealthStatus.DEAD

    # 敵の最前列左翼も撃破し、敵第2列が繰り上がるか確認
    left_enemy = next(e for e in sample_state.campaign.sector.enemy_squad if "左" in e.position and "第2列" not in e.position)
    left_enemy.status = HealthStatus.DEAD

    evs: list = []
    rebalance_frontline_formations(sample_state, evs)

    assert any(ev.code == "ALLY_STEPPED_UP" for ev in evs)
    assert any(ev.code == "ENEMY_STEPPED_UP" for ev in evs)
