from google.genai import types
from ai.client import generate_with_fallback, get_gemini_client
from core.config import RANK_SPECS
from core.models import GameState, TurnResult
from ui.formatter import format_event, format_macro_message

def build_narration_prompt(state: GameState, result: TurnResult) -> str:
    p = state.player
    c = state.campaign
    sec = c.sector
    rank_name = RANK_SPECS[p.rank].name
    events_text = (
        "  \n".join(f"- {format_event(e)}" for e in result.events)
        if result.events
        else "- 特記事象なし"
    )
    squad_text = (
        ", ".join(f"{m.name}({m.rank_title}/{m.status.value})" for m in state.squad)
        if state.squad
        else "なし"
    )
    macro_text = format_macro_message(result.macro_code, result.macro_delta)

    return (
        f"■ 戦場: {c.name} 第{c.day}日 第{result.turn_number}ターン  \n"
        f"■ 環境・周辺戦況: 地形[{sec.terrain}] / 天候[{sec.weather}] / {sec.left_flank} / {sec.right_flank} / 正面敵[{sec.enemy_unit}]  \n"
        f"■ 主人公: {p.name}（{p.age}歳 / 階級:{rank_name} / 状態:{p.status.value} / 疲労:{p.fatigue}/100 / 武功:{p.merit}pt）  \n"
        f"■ 所属分隊メンバー: {squad_text}  \n"
        f"■ 宣言行動: 「{result.action_text}」  \n"
        f"■ 確定結果: 【{result.outcome.value}】（達成値 {result.roll.total} / 目標 {result.roll.target_dc}）  \n"
        f"■ 局地寄与: {result.local_war_impact:+}%  \n"
        f"■ 他戦線動向: {macro_text}  \n"
        f"■ 最新優勢ゲージ: 自軍 {result.new_ally_gauge}% ／ 敵軍 {round(100 - result.new_ally_gauge, 1)}%  \n"
        f"■ 確定イベント:  \n{events_text}"
    )

def _build_local_narration(state: GameState, result: TurnResult) -> str:
    p = state.player
    sec = state.campaign.sector
    rank_name = RANK_SPECS[p.rank].name
    macro_text = format_macro_message(result.macro_code, result.macro_delta)

    return (
        f"【{sec.weather}・{sec.terrain}】{state.campaign.name}、第{result.turn_number}合目。  \n  \n"
        f"{rank_name}・{p.name}は正面の{sec.enemy_unit}に対し「{result.action_text}」を敢行した。  \n"
        f"結果は ... {result.outcome.value} （達成値 {result.roll.total}／目標 {result.roll.target_dc}）。  \n"
        f"{sec.frontline_note}（{macro_text}）"
    )

def generate_battle_narration(state: GameState, result: TurnResult) -> str:
    client = get_gemini_client()
    if client is None:
        return _build_local_narration(state, result)

    system_instruction = (
        "あなたは硬派な戦記小説の語り手です。渡された【確定結果】【環境・周辺戦況】【所属分隊メンバー】【確定イベント】に基づき、"
        "泥臭く臨場感あふれる戦場描写（250〜380文字程度）を日本語で書いてください。  \n"
        "【厳守】渡された数値・勝敗・負傷・戦死・装備破壊・昇進の結果を1ミリも改変しないこと。"
    )

    try:
        response = generate_with_fallback(
            client=client,
            contents=build_narration_prompt(state, result),
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
                thinking_config=types.ThinkingConfig(thinking_budget=0),
            ),
        )
        return (response.text or "").strip()
    except Exception:
        return _build_local_narration(state, result)
