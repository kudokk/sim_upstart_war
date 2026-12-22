from dataclasses import dataclass
from typing import Literal
from pydantic import BaseModel, Field
from google.genai import types

from core.models import GameState
from data.master import RANKS
from ai.client import get_gemini_client, DEFAULT_MODEL

@dataclass
class ParsedAction:
    stat_key: str
    target_dc: int
    tactic_bonus: int
    reasoning: str

class ActionAssessmentSchema(BaseModel):
    stat_key: Literal["白兵", "指揮", "知略", "耐久"] = Field(
        description="行動に最も適合する能力値。白兵(直接戦闘), 指揮(隊列・号令), 知略(陽動・工作・地形利用), 耐久(防御・撤退・耐える)"
    )
    target_dc: int = Field(
        description="行動の難易度目標値（20〜30の整数。標準は23、無謀・高難度は26〜30）"
    )
    tactic_bonus: int = Field(
        description="戦術的妥当性による補正値（-3〜+3の整数。地形や遮蔽物・連携を活かしていれば+1〜+2、無謀・階級越権なら-1〜-3）"
    )
    reasoning: str = Field(
        description="この能力値・難易度・補正にした理由の簡潔な1文解説（日本語）"
    )

def _clamp(val: int, min_v: int, max_v: int) -> int:
    return max(min_v, min(max_v, val))

def parse_player_action(state: GameState, raw_input: str) -> ParsedAction:
    """
    Gemini API を用いてプレイヤーの自由行動テキストを厳格に査定する。
    API未接続・エラー時はローカルのルールベース解析へ自動フォールバックする。
    """
    client = get_gemini_client()
    if client is None:
        return parse_player_action_fallback(raw_input)

    p = state.player
    rank_info = RANKS[p.rank]
    alive_squad = sum(1 for m in state.squad if m.status in ("健康", "軽傷"))

    system_instruction = (
        "あなたは中世ファンタジー戦場シミュレーションの冷徹なゲームマスター（審判）です。\n"
        "プレイヤーの宣言行動を戦術的リアリズムと『現在の階級権限』に基づいて厳格に査定してください。\n"
        "【厳格ルール】\n"
        "1. プレイヤーの階級を超えた命令（例：一兵卒や伍長が他小隊・他中隊・騎兵団に指示を出そうとする行為）は実行不能であり、"
        "tactic_bonus をマイナス（-2〜-3）かつ target_dc を高く（27以上）設定すること。\n"
        "2. 具体的な地形利用、遮蔽物、盾の重ね方、役割分担など現場レベルで実行可能な工夫があれば tactic_bonus を +1〜+2 とすること。\n"
        "3. ご都合主義な甘やかしは一切禁止する。"
    )

    user_prompt = f"""
■ 戦場: {state.campaign.name}（自軍優勢 {state.campaign.ally_gauge}%）
■ 主人公階級: {rank_info['name']}（直接指揮できる部下: {alive_squad}名 / 権限上限: {rank_info['squad_max']}名）
■ 主人公状態: {p.status} / 疲労 {p.fatigue}/100
■ 装備状況: 長槍(損耗{p.equipment['長槍'].wear}%), 盾(損耗{p.equipment['盾'].wear}% / 破壊:{p.equipment['盾'].broken})
■ プレイヤーの行動宣言: 「{raw_input}」
"""

    try:
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=ActionAssessmentSchema,
                temperature=0.2,  # 査定のブレを抑えるため低温設定
            ),
        )
        assessed = ActionAssessmentSchema.model_validate_json(response.text)
        # Python側でも安全のため数値上限・下限を強制クランプ（忖度防止）
        safe_dc = _clamp(assessed.target_dc, 20, 30)
        safe_bonus = _clamp(assessed.tactic_bonus, -3, 3)

        return ParsedAction(
            stat_key=assessed.stat_key,
            target_dc=safe_dc,
            tactic_bonus=safe_bonus,
            reasoning=f"[AI査定] {assessed.reasoning}（{assessed.stat_key} / DC:{safe_dc} / 補正:{safe_bonus:+d}）",
        )
    except Exception as e:
        fallback = parse_player_action_fallback(raw_input)
        fallback.reasoning += f"（※API通信エラーのためローカル査定を使用: {e}）"
        return fallback

def parse_player_action_fallback(raw_input: str, default_stat: str = "指揮") -> ParsedAction:
    """API未接続時のローカル簡易パーサー"""
    text = raw_input.strip()
    stat = default_stat
    dc = 24

    if any(k in text for k in ["突く", "斬る", "一騎打ち", "白兵", "槍"]):
        stat = "白兵"
    elif any(k in text for k in ["陽動", "罠", "火", "迂回", "分散", "誘い"]):
        stat = "知略"
    elif any(k in text for k in ["耐える", "撤退", "退く", "伏せる"]):
        stat = "耐久"
    elif any(k in text for k in ["密集", "盾", "守れ", "護衛", "隊列", "号令"]):
        stat = "指揮"

    tactical_keywords = ["密集", "遮蔽", "残骸", "交代", "2列", "3列", "殿", "タイミング"]
    bonus = min(2, sum(1 for k in tactical_keywords if k in text))

    if any(k in text for k in ["単身", "正面突破", "他小隊", "中隊全体"]):
        dc = 27
        bonus -= 1

    return ParsedAction(
        stat_key=stat,
        target_dc=dc,
        tactic_bonus=bonus,
        reasoning=f"[ローカル査定] {stat}判定 (DC:{dc} / 補正:{bonus:+d})",
    )
