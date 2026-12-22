from dataclasses import dataclass
from typing import Literal
from google.genai import types
from pydantic import BaseModel, Field

from ai.client import DEFAULT_MODEL, get_gemini_client
from core.config import RANK_SPECS
from core.enums import EquipSlot, HealthStatus, StatType
from core.models import GameState


@dataclass(frozen=True)
class ParsedAction:
    stat_key: StatType
    target_dc: int
    tactic_bonus: int
    reasoning: str


class ActionAssessmentSchema(BaseModel):
    stat_key: Literal["白兵", "指揮", "知略", "耐久"]
    target_dc: int = Field(ge=20, le=30)
    tactic_bonus: int = Field(ge=-3, le=3)
    reasoning: str


def _clamp(val: int, min_v: int, max_v: int) -> int:
    return max(min_v, min(max_v, val))


def parse_player_action(state: GameState, raw_input: str) -> ParsedAction:
    client = get_gemini_client()
    if client is None:
        return parse_player_action_fallback(raw_input)

    p = state.player
    rank_info = RANK_SPECS[p.rank]
    alive_squad = sum(
        1 for m in state.squad if m.status in (HealthStatus.HEALTHY, HealthStatus.LIGHT_INJURY)
    )

    system_instruction = (
        "あなたは中世ファンタジー戦場シミュレーションの冷徹な審判です。\n"
        "プレイヤーの宣言行動を戦術的リアリズムと『現在の階級権限』に基づき厳格に査定してください。\n"
        "1. 階級権限を超えた命令（一兵卒や伍長が他小隊・他中隊を動かそうとする行為）は実行不能とし、"
        "tactic_bonus を -2〜-3、target_dc を 27以上に設定すること。\n"
        "2. 現場レベルで実行可能な地形利用・遮蔽物・盾の重ね方・連携があれば tactic_bonus を +1〜+2 とすること。"
    )

    user_prompt = (
        f"戦場: {state.campaign.name}（自軍優勢 {state.campaign.ally_gauge}%）\n"
        f"階級: {rank_info.name}（直属稼働 {alive_squad}名 / 権限上限 {rank_info.squad_max}名）\n"
        f"状態: {p.status.value} / 疲労 {p.fatigue}/100\n"
        f"装備: 長槍({p.equipment[EquipSlot.MAIN_WEAPON].wear}%), "
        f"盾({p.equipment[EquipSlot.SHIELD].wear}% / 破壊:{p.equipment[EquipSlot.SHIELD].broken})\n"
        f"宣言行動: 「{raw_input}」"
    )

    try:
        response = client.models.generate_content(
            model=DEFAULT_MODEL,
            contents=user_prompt,
            config=types.GenerateContentConfig(
                system_instruction=system_instruction,
                response_mime_type="application/json",
                response_schema=ActionAssessmentSchema,
                temperature=0.2,
            ),
        )
        assessed = ActionAssessmentSchema.model_validate_json(response.text)
        safe_dc = _clamp(assessed.target_dc, 20, 30)
        safe_bonus = _clamp(assessed.tactic_bonus, -3, 3)
        stat_enum = StatType(assessed.stat_key)

        return ParsedAction(
            stat_key=stat_enum,
            target_dc=safe_dc,
            tactic_bonus=safe_bonus,
            reasoning=f"[AI査定] {assessed.reasoning}（{stat_enum.value} / DC:{safe_dc} / 補正:{safe_bonus:+d}）",
        )
    except Exception as e:
        fb = parse_player_action_fallback(raw_input)
        return ParsedAction(
            stat_key=fb.stat_key,
            target_dc=fb.target_dc,
            tactic_bonus=fb.tactic_bonus,
            reasoning=f"{fb.reasoning}（※API通信エラーのためローカル査定を使用: {e}）",
        )


def parse_player_action_fallback(raw_input: str) -> ParsedAction:
    text = raw_input.strip()
    stat = StatType.COMMAND
    dc = 24

    if any(k in text for k in ["突く", "斬る", "一騎打ち", "白兵", "槍"]):
        stat = StatType.MELEE
    elif any(k in text for k in ["陽動", "罠", "火", "迂回", "分散", "誘い"]):
        stat = StatType.TACTICS
    elif any(k in text for k in ["耐える", "撤退", "退く", "伏せる"]):
        stat = StatType.ENDURANCE

    tactical_keywords = ["密集", "遮蔽", "残骸", "交代", "2列", "3列", "殿", "タイミング"]
    bonus = min(2, sum(1 for k in tactical_keywords if k in text))

    if any(k in text for k in ["単身", "正面突破", "他小隊", "中隊全体"]):
        dc = 27
        bonus -= 1

    return ParsedAction(
        stat_key=stat,
        target_dc=dc,
        tactic_bonus=bonus,
        reasoning=f"[ローカル査定] {stat.value}判定 (DC:{dc} / 補正:{bonus:+d})",
    )
