import re
from typing import Literal

from google.genai import types
from pydantic import BaseModel, Field

from ai.client import generate_with_fallback, get_gemini_client
from core.enums import HealthStatus, StatType
from core.models import GameState, SubActionPlan


class SubActionSchema(BaseModel):
    sub_action: str = Field(description="分割された1つの具体的な行動内容")
    stat_name: Literal["槍術", "盾術", "耐久", "観察", "戦術", "指揮"] = Field(
        description="この行動の判定に最も適した能力値"
    )
    tactic_tag: str = Field(
        description="戦術分類タグ（例: '槍衾突き', '盾壁防御', '側面牽制', '隊列再編', '観察索敵', '装備回収'）"
    )
    tactic_bonus: int = Field(
        ge=-2,
        le=5,
        description="地形・天候・敵の隙・遺品活用などプレイヤーの工夫による補正値（-2〜+5。具体的な工夫には積極的に+2〜+5を与える）",
    )
    partner_name: str = Field(default="", description="連携・指示の対象となる生存分隊員の名前（該当なしは空文字）")
    rationale: str = Field(default="", description="能力値や工夫補正・連携を選んだ簡潔な理由")
    unrealistic_penalty: int = Field(
        default=0, ge=0, le=5, description="完全な単身突撃など物理的に無謀な行動へのDC追加（0〜5。戦術的な工夫は0にする）"
    )
    target_enemy_label: str = Field(default="", description="狙いを定めた敵兵のラベル（該当なしは空文字）")



class ActionPlanListSchema(BaseModel):
    actions: list[SubActionSchema] = Field(min_length=1, max_length=3)


_STAT_MAP: dict[str, StatType] = {st.value: st for st in StatType}


def _map_stat_name(name: str) -> StatType:
    return _STAT_MAP.get(name.strip(), StatType.SPEAR)


def _build_parser_prompt(state: GameState, action_text: str) -> str:
    sec = state.campaign.sector
    alive_mates = [
        f"{m.name}({m.position}/{m.trait}/{m.status.value})"
        for m in state.squad
        if m.status != HealthStatus.DEAD
    ]
    alive_enemies = [
        f"{e.label}({e.position}/{e.weapon}/{e.status.value})"
        for e in sec.enemy_squad
        if e.status != HealthStatus.DEAD
    ]
    return (
        "あなたはローファンタジー戦記TRPGの行動査定AIです。\n"
        "プレイヤーの宣言行動を分析し、最大3つまでの連続・連携サブアクションに分解してJSONで出力してください。\n"
        "単純な単一行動なら1要素のリストにしてください。\n\n"
        f"【戦場状況】地形:{sec.terrain} / 天候:{sec.weather}\n"
        f"【生存分隊員】{', '.join(alive_mates) or 'なし'}\n"
        f"【目の前の敵】{', '.join(alive_enemies) or 'なし'}\n"
        f"【プレイヤーの宣言】{action_text}"
        "【査定基準（重要）】\n"
            "- 地形や天候（泥濘・霧・雨）の利用、敵の武器や負傷の隙を突く動き、戦死した仲間の武具を拾う等の合理的な工夫には、無茶扱い（unrealistic_penalty）せず、積極的に tactic_bonus (+2〜+5) を与えること。\n"
            "- 生存分隊員の名前を指定して役割分担や援護を頼んでいる場合は、必ず partner_name にその名前を入れること。\n"
    )


def parse_action_with_llm(state: GameState, action_text: str) -> list[SubActionPlan] | None:
    client = get_gemini_client()
    if client is None:
        return None

    prompt = _build_parser_prompt(state, action_text)
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=ActionPlanListSchema,
        temperature=0.2,
    )
    try:
        resp = generate_with_fallback(client, contents=prompt, config=config)
        if not resp.text:
            return None
        parsed = ActionPlanListSchema.model_validate_json(resp.text)
        return [
            SubActionPlan(
                raw_text=item.sub_action,
                stat_used=_map_stat_name(item.stat_name),
                tactic_tag=item.tactic_tag or "通常戦列維持",
                tactic_bonus=item.tactic_bonus,
                squad_bonus=0,
                partner_name=item.partner_name,
                partner_note=item.rationale,
                enemy_dc_mod=item.unrealistic_penalty,
                enemy_note=item.target_enemy_label,
            )
            for item in parsed.actions
        ]
    except Exception:
        return None


def parse_action_fallback(state: GameState, action_text: str) -> list[SubActionPlan]:
    chunks = [
        c.strip()
        for c in re.split(r"[、。]|してから|しつつ|して|つつ|ながら", action_text)
        if c.strip()
    ]
    if not chunks:
        chunks = [action_text.strip() or "戦列を維持して様子を窺う"]
    chunks = chunks[:3]

    alive_mates = [m for m in state.squad if m.status != HealthStatus.DEAD]
    alive_enemies = [e for e in state.campaign.sector.enemy_squad if e.status != HealthStatus.DEAD]

    plans: list[SubActionPlan] = []
    for chunk in chunks:
        stat = StatType.SPEAR
        tag = "通常戦列維持"

        if any(k in chunk for k in ["拾う", "回収", "奪う", "予備", "遺品"]):
            stat = StatType.OBSERVE
            tag = "装備回収"
        if any(k in chunk for k in ["盾", "防ぐ", "受け止め", "守る", "かばう", "庇う"]):
            stat = StatType.SHIELD
            tag = "盾壁防御"
        elif any(k in chunk for k in ["指示", "命じ", "合図", "鼓舞", "叫ぶ", "連携"]):
            stat = StatType.COMMAND
            tag = "隊列指揮"
        elif any(k in chunk for k in ["陽動", "迂回", "罠", "隙", "挟み", "足元", "連携"]):
            stat = StatType.TACTICS
            tag = "戦術機動"
        elif any(k in chunk for k in ["観察", "見極め", "探る", "様子", "警戒", "視認"]):
            stat = StatType.OBSERVE
            tag = "観察索敵"
        elif any(k in chunk for k in ["耐える", "踏ん張", "撤退", "退く", "伏せる"]):
            stat = StatType.ENDURANCE
            tag = "持久防衛"
        elif any(k in chunk for k in ["突く", "刺す", "斬る", "槍", "攻撃", "踏み込"]):
            stat = StatType.SPEAR
            tag = "槍衾突き"

        tactical_keywords = [
            "密集", "遮蔽", "交代", "2列", "タイミング", "泥", "地形", "霧", "雨",
            "呼吸", "重ね", "足元", "隙", "懐", "フェイント", "牽制", "拾う", "回収",
        ]
        bonus = min(5, sum(1 for k in tactical_keywords if k in chunk))

        unrealistic_pen = 0
        if any(k in chunk for k in ["単身", "正面突破", "一人で", "無謀"]):
            unrealistic_pen = 3
            bonus = max(-2, bonus - 1)

        partner = next((m.name for m in alive_mates if m.name in chunk), "")
        target_enemy = next((e.label for e in alive_enemies if e.label in chunk), "")

        plans.append(
            SubActionPlan(
                raw_text=chunk,
                stat_used=stat,
                tactic_tag=tag,
                tactic_bonus=bonus,
                squad_bonus=0,
                partner_name=partner,
                partner_note=f"ローカル査定:{stat.value}",
                enemy_dc_mod=unrealistic_pen,
                enemy_note=target_enemy,
            )
        )
    return plans


def parse_player_action(state: GameState, action_text: str) -> list[SubActionPlan]:
    plans = parse_action_with_llm(state, action_text)
    if not plans:
        plans = parse_action_fallback(state, action_text)
    return plans
