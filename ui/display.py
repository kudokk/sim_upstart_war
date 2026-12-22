from core.models import GameState, TurnResult
from data.master import RANKS

def render_title() -> None:
    print("=" * 68)
    print("   成り上がり戦場シミュレーション（一介の農民兵からの下剋上）")
    print("=" * 68)

def render_gauge_bar(ally_gauge: float, width: int = 30) -> str:
    ally_blocks = int(round((ally_gauge / 100.0) * width))
    enemy_blocks = width - ally_blocks
    return f"[{'■' * ally_blocks}{'□' * enemy_blocks}]"

def render_hud(state: GameState) -> None:
    p = state.player
    c = state.campaign
    r = RANKS[p.rank]
    enemy_gauge = round(100.0 - c.ally_gauge, 1)

    print("\n" + "=" * 68)
    print(f"【{c.name}】第{c.day}日 第{c.turn}ターン")
    print(f"戦況優勢：自軍 {c.ally_gauge}% {render_gauge_bar(c.ally_gauge)} 敵軍 {enemy_gauge}%")
    print("-" * 68)

    if r["squad_max"] > 0:
        alive = sum(1 for m in state.squad if m.status in ("健康", "軽傷"))
        cmd_str = f"直属稼働 {alive}/{r['squad_max'] - 1}名（本人含め{r['squad_max']}名）"
    else:
        cmd_str = "指揮兵力 0名（一兵卒・命令に従うのみ）"

    print(f"{p.name}（{p.age}歳・元農民）｜階級：{r['name']}（{cmd_str}）")
    print(f"武功：{p.merit}pt ｜ 識字レベル：{p.literacy} ｜ 状態：{p.status} ｜ 疲労：{p.fatigue}/100 ｜ 所持金：銅貨{p.money_copper}枚")
    print(f"能力：{p.stats}")
    print(f"熟練：{p.exp}")

    eq_list = [f"{k}:{v.name}({v.wear}%{'[破壊]' if v.broken else ''})" for k, v in p.equipment.items()]
    print("装備：" + " / ".join(eq_list))

    item_list = [f"{k}:{v}" for k, v in p.items.items()]
    print("携行：" + " / ".join(item_list))

    if state.squad:
        sq_list = [f"{m.name}[{m.status}]" for m in state.squad]
        print("部下：" + ", ".join(sq_list))
    print("=" * 68)

def render_turn_result(result: TurnResult) -> None:
    d = result.roll_detail
    print("\n" + "-" * 68)
    print(f"▶ 判定詳細：1d50[{d['raw']}] + 能力[{d['stat']}] + 分隊[{d['squad']}] + 状況[{d['tactic']}] "
          f"+ 疲労[{d['fatigue']}] + 負傷[{d['injury']}] + 盾[{d['shield']}] = 達成値【{d['total']}】 (目標 {d['target_dc']})")
    print(f"▶ 行動結果：【{result.outcome_label}】（獲得武功 +{result.merit_gained}pt / 局地貢献 {result.local_war_impact:+}%）")
    print(f"▶ 他戦線動向：1d50[{result.macro_roll}] → {result.macro_message}")
    print(f"▶ 最新戦況：自軍 {result.new_ally_gauge}% ／ 敵軍 {round(100.0 - result.new_ally_gauge, 1)}%")
    if result.events:
        print("▶ 発生イベント：")
        for ev in result.events:
            print(f"   ・{ev}")
    print("-" * 68)

def render_game_over(state: GameState) -> None:
    print("\n" + "=" * 68)
    if state.player.status == "戦死":
        print(f"💀【戦死】{state.player.name}は戦場に散った……。最終階級：{RANKS[state.player.rank]['name']}（武功 {state.player.merit}pt）")
    elif state.campaign.ally_gauge >= 100.0:
        print(f"🏆【戦役勝利】{state.campaign.name} に勝利した！ 最終武功：{state.player.merit}pt")
    elif state.campaign.ally_gauge <= 0.0:
        print(f"🏳【敗北・撤退】戦線が崩壊し、自軍は敗走した……。")
    print("=" * 68)

