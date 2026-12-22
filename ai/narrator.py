from google.genai import types
from core.models import GameState, TurnResult
from data.master import RANKS
from ai.client import get_gemini_client, DEFAULT_MODEL

def build_narration_prompt(state: GameState, result: TurnResult) -> str:
    p = state.player
    rank_name = RANKS[p.rank]["name"]
    events_text = "\n".join(f"- {e}" for e in result.events) if result.events else "- 特記事象なし"
    squad_text = ", ".join(f"{m.name}({m.status})" for m in state.squad) if state.squad else "なし（一兵卒）"

    return f"""■ 戦場・ターン: {state.campaign.name} 第{state.campaign.day}日 第{result.turn_number}ターン
■ 主人公: {p.name}（{p.age}歳・元農民 / 階級:{rank_name} / 状態:{p.status} / 疲労:{p.fatigue}/100 / 累計武功:{p.merit}pt）
■ 直属部下: {squad_text}
■ 宣言行動: 「{result.action_text}」
■ 確定判定結果: 【{result.outcome_label}】（達成値 {result.roll_detail['total']} / 目標 {result.roll_detail['target_dc']}）
■ 局地戦況寄与: {result.local_war_impact:+}%
■ 他戦線マクロ動向: {result.macro_message}
■ 最新戦場優勢ゲージ: 自軍 {result.new_ally_gauge}% ／ 敵軍 {round(100 - result.new_ally_gauge, 1)}%
■ 確定発生イベント:
{events_text}
"""

def generate_battle_narration(state: GameState, result: TurnResult) -> str:
    """
    Python側で計算し終えた確定結果（TurnResult）を元に、臨場感ある戦場描写を生成する。
    """
    client = get_gemini_client()
    prompt_body = build_narration_prompt(state, result)

    if client is None:
        return (
            "（※GEMINI_API_KEY が未設定のため、AI小説描写をスキップしました。\n"
            "環境変数に GEMINI_API_KEY を設定すると、ここに戦場小説風の描写が自動生成されます。）"
        )

    system_instruction = (
        "あなたは硬派な歴史・戦記小説の語り手です。渡された【確定判定結果】と【確定発生イベント】のみに基づき、"
        "泥臭く臨場感あふれる戦場描写（250〜400文字程度）を日本語で書いてください。\n"
        "【絶対厳守ルール】\n"
        "1. 渡された数値・勝敗・負傷・戦死・装備破壊・昇進の結果を1ミリも改変しないこと。\n"
        "2. 発生していない奇跡や、現在の階級権限を超えた他部隊の勝手に都合の良い動きを描写しないこと。\n"
        "3. 『戦場の摩擦』や『失敗』が起きている場合は、味方の苦戦や代償の重さをリアルに描くこと。"
    )

    try:
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=prompt_body,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                temperature=0.7,
            ),
        )
        return response.text.strip()
    except Exception as e:
        return f"（※AI描写生成エラー: {e}）"
