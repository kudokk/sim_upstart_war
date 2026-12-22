from google.genai import types
from ai.client import DEFAULT_MODEL, get_gemini_client
from core.config import RANK_SPECS
from core.models import GameState, TurnResult
from ui.formatter import format_event, format_macro_message


def build_narration_prompt(state: GameState, result: TurnResult) -> str:
    p = state.player
    rank_name = RANK_SPECS[p.rank].name
    events_text = (
        "\n".join(f"- {format_event(e)}" for e in result.events)
        if result.events
        else "- 特記事象なし"
    )
    squad_text = (
        ", ".join(f"{m.name}({m.status.value})" for m in state.squad)
        if state.squad
        else "なし（一兵卒）"
    )
    macro_text = format_macro_message(result.macro_code, result.macro_delta)

    return (
        f"■ 戦場: {state.campaign.name} 第{state.campaign.day}日 第{result.turn_number}ターン\n"
        f"■ 主人公: {p.name}（{p.age}歳 / 階級:{rank_name} / 状態:{p.status.value} / 疲労:{p.fatigue}/100 / 武功:{p.merit}pt）\n"
        f"■ 直属部下: {squad_text}\n"
        f"■ 宣言行動: 「{result.action_text}」\n"
        f"■ 確定結果: 【{result.outcome.value}】（達成値 {result.roll.total} / 目標 {result.roll.target_dc}）\n"
        f"■ 局地寄与: {result.local_war_impact:+}%\n"
        f"■ 他戦線動向: {macro_text}\n"
        f"■ 最新優勢ゲージ: 自軍 {result.new_ally_gauge}% ／ 敵軍 {round(100 - result.new_ally_gauge, 1)}%\n"
        f"■ 確定イベント:\n{events_text}"
    )


def generate_battle_narration(state: GameState, result: TurnResult) -> str:
    client = get_gemini_client()
    if client is None:
        return (
            "（※GEMINI_API_KEY が未設定のため、AI小説描写をスキップしました。\n"
            "環境変数に GEMINI_API_KEY を設定すると、ここに戦場小説風の描写が自動生成されます。）"
        )

    system_instruction = (
        "あなたは硬派な戦記小説の語り手です。渡された【確定結果】と【確定イベント】のみに基づき、"
        "泥臭く臨場感あふれる戦場描写（250〜400文字程度）を日本語で書いてください。\n"
        "【厳守】渡された数値・勝敗・負傷・戦死・装備破壊・昇進の結果を1ミリも改変しないこと。"
    )

    try:
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=build_narration_prompt(state, result),
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
            ),
        )
        return (response.text or "").strip()
    except Exception as e:
        return f"（※AI描写生成エラー: {e}）"
