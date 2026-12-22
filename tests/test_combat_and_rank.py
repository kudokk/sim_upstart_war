import random
from src.core.dice import DiceRoller
from src.core.enums import HealthStatus, StatType
from src.core.progression import check_and_apply_promotion
from src.core.factories import create_new_game


def test_promotion_blocked_without_literacy() -> None:
    """武功が20ptを超えても、識字0のままなら一等槍兵へ昇進できないことを検証"""
    state = create_new_game("テスト兵")
    state.player.merit = 25
    state.player.literacy = 0
    events = []

    check_and_apply_promotion(state, events)

    assert state.player.rank == 1
    assert any(e.code == "RANK_HOLD" for e in events)


def test_promotion_succeeds_with_literacy() -> None:
    """識字1かつ武功20pt以上で一等槍兵へ昇進することを検証"""
    state = create_new_game("テスト兵")
    state.player.merit = 20
    state.player.literacy = 1
    events = []

    check_and_apply_promotion(state, events)

    assert state.player.rank == 2
    assert any(e.code == "RANK_UP" for e in events)


def test_deterministic_dice_roller() -> None:
    """シード固定のDiceRollerが再現性のある出目を返すことを検証"""
    r1 = DiceRoller(random.Random(42))
    r2 = DiceRoller(random.Random(42))
    assert [r1.d50() for _ in range(5)] == [r2.d50() for _ in range(5)]
