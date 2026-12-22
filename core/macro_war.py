import random
from core.models import GameState, TurnResult
from core.dice import evaluate_action_roll, roll_d50
from core.combat import apply_equipment_wear, apply_squad_casualties, resolve_player_hit_check
from core.progression import grant_exp, check_and_apply_promotion
from data.master import RANKS

def step_battle_turn(state: GameState, action_text: str, stat_key: str, target_dc: int, tactic_bonus: int = 0) -> TurnResult:
    p = state.player
    c = state.campaign
    events: list[str] = []

    roll_res = evaluate_action_roll(p, state.squad, stat_key, target_dc, tactic_bonus)
    success = roll_res["success"]
    friction = roll_res["friction"]
    war_cap = RANKS[p.rank]["war_cap"]

    merit_gain = 0
    local_impact = 0.0

    if success and not friction:
        outcome = "大成功（摩擦なし）"
        merit_gain = random.randint(4, 6)
        p.merit += merit_gain
        grant_exp(p, stat_key, 15, events)
        local_impact = min(war_cap, round(random.uniform(2.0, 3.5), 1))
        p.fatigue = min(100, p.fatigue + random.randint(12, 18))
        apply_equipment_wear(p, "長槍", random.randint(5, 12), events)
        apply_equipment_wear(p, "盾", random.randint(8, 15), events)

    elif success and friction:
        outcome = "成功（戦場の摩擦発生・代償あり）"
        merit_gain = random.randint(3, 4)
        p.merit += merit_gain
        grant_exp(p, stat_key, 10, events)
        local_impact = min(war_cap, round(random.uniform(1.0, 2.5), 1))
        p.fatigue = min(100, p.fatigue + random.randint(18, 25))
        apply_equipment_wear(p, "長槍", random.randint(15, 25), events)
        apply_equipment_wear(p, "盾", random.randint(20, 35), events)
        apply_squad_casualties(state.squad, 1, events)

    elif not success and not friction:
        outcome = "膠着・押し返し失敗"
        grant_exp(p, stat_key, 5, events)
        p.fatigue = min(100, p.fatigue + random.randint(15, 22))
        apply_equipment_wear(p, "盾", random.randint(10, 20), events)

    else:
        outcome = "失敗（戦場の摩擦発生・痛手）"
        grant_exp(p, "耐久", 8, events)
        local_impact = -0.5
        p.fatigue = min(100, p.fatigue + random.randint(20, 28))
        apply_equipment_wear(p, "長槍", random.randint(15, 30), events)
        apply_equipment_wear(p, "盾", random.randint(25, 45), events)
        apply_squad_casualties(state.squad, random.randint(1, 2), events)

    # 主人公被弾チェック
    resolve_player_hit_check(p, events)

    # 独立マクロ戦況抽選（他分隊・他戦線の動き）
    macro_raw = roll_d50()
    macro_total = macro_raw + c.enemy_defense_mod
    if macro_total >= 36:
        macro_delta = round(random.uniform(4.0, 8.0), 1)
        macro_msg = f"他戦線が大突破！ (+{macro_delta}%)"
    elif macro_total >= 26:
        macro_delta = round(random.uniform(1.0, 3.0), 1)
        macro_msg = f"隣の小隊・他戦線がじりじりと前進。 (+{macro_delta}%)"
    elif macro_total >= 16:
        macro_delta = round(random.uniform(-2.5, -0.5), 1)
        macro_msg = f"隣の分隊や他戦線が敵の反撃で押し戻される！ ({macro_delta}%)"
    else:
        macro_delta = round(random.uniform(-6.0, -3.0), 1)
        macro_msg = f"味方他部隊が猛攻で崩れ、戦線全体に危機！ ({macro_delta}%)"

    total_delta = round(local_impact + macro_delta, 1)
    c.ally_gauge = max(0.0, min(100.0, round(c.ally_gauge + total_delta, 1)))

    # 昇進判定
    check_and_apply_promotion(state, events)

    result = TurnResult(
        turn_number=c.turn,
        action_text=action_text,
        stat_used=stat_key,
        roll_detail=roll_res,
        outcome_label=outcome,
        merit_gained=merit_gain,
        local_war_impact=local_impact,
        macro_roll=macro_raw,
        macro_delta=macro_delta,
        macro_message=macro_msg,
        new_ally_gauge=c.ally_gauge,
        events=events,
    )
    c.turn += 1
    return result
