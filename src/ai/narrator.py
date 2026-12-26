import random

from google.genai import types

from ai.client import generate_with_fallback, get_gemini_client
from core.config import RANK_SPECS
from core.enums import HealthStatus, OrderType, OutcomeType
from core.models import GameState, TurnResult
from ui.formatter import format_event

SYSTEM_PROMPT = """あなたは重厚で泥臭いローファンタジー戦記小説の語り手である。
主人公は王国の最底辺の平民徴募兵から始まる一兵卒（または下級分隊長）だ。
以下のルールを厳守して描写せよ。
1. 主人公は英雄でも無双の剣士でもない。数千人がぶつかる戦列の歯車の一つであり、泥と血と鉄の臭いの中で仲間と盾を重ねて生き残ろうとする存在として描くこと。
2. 入力されたダイス結果（成功・痛み分け・膠着・失敗、体勢崩れ、負傷、装備損耗、協力した仲間の特性や練度、対峙した敵兵の練度・武装、全体戦況の推移）と完全に矛盾しない事実のみを描写すること。
3. 全体戦況（味方戦況ゲージ）と両軍の総残存兵数（数千人規模の押し合い）、左右翼の戦況、そして目の前の敵分隊（第N波・残り人数）との至近距離戦の両方を自然に織り込むこと。
4. 物語の文体は硬派で臨場感のある三人称視点（常体・だ／である調）とし、350〜550文字程度で簡潔かつ濃密にまとめること。
5. システム用語（DC、ダイス、数値、ゲージ%など）は小説の地の文に直接出さず、戦場の情景として表現すること。
"""

_OUTCOME_FALLBACK_TEMPLATES: dict[OutcomeType, str] = {
    OutcomeType.CRITICAL_SUCCESS: (
        "{player_name}は「{action_text}」を完璧な呼吸でやり遂げた。"
        "{mate_part}迷いのない踏み込みから繰り出された一撃が敵の防御の隙間を突き、目の前の戦列に確かな風穴を開ける。"
    ),
    OutcomeType.SUCCESS_WITH_FRICTION: (
        "{player_name}は泥に足を取られながらも「{action_text}」を押し通した。"
        "{mate_part}激しい火花と木片が散り、痛みを伴う代償を払いながらも敵兵の圧力をわずかに押し返すことに成功する。"
    ),
    OutcomeType.STALEMATE: (
        "{player_name}は「{action_text}」を試みたが、敵の盾壁も厚く決定打には至らない。"
        "{mate_part}互いの槍先が火花を散らして噛み合い、息詰まる膠着状態のまま体力だけが削られていく。"
    ),
    OutcomeType.FAILURE_WITH_FRICTION: (
        "{player_name}の「{action_text}」は敵の巧みな盾捌きに阻まれた。"
        "{mate_part}無理な体勢から反撃を浴び、陣形が押し戻される苦しい展開となる。"
    ),
}

def _build_battle_context_snapshot(state: GameState) -> str:
    p = state.player
    c = state.campaign
    sec = c.sector
    rank_name = RANK_SPECS[p.rank].name
    alive_mates = [
        f"{m.name}({m.rank_title}/練度{m.skill}/{m.trait}/{m.status.value}/{m.position})"
        for m in state.squad if m.status != HealthStatus.DEAD
    ]
    alive_enemies = [
        f"{e.label}({e.position}/{e.weapon}/練度{e.skill}/{e.status.value})"
        for e in sec.enemy_squad if e.status != HealthStatus.DEAD
    ]
    order_str = (
        f"{state.active_order.issuer_name}の命令: {state.active_order.description}"
        if state.active_order.order_type != OrderType.NONE
        else "特になし"
    )
    stance_str = "体勢崩れ（足元が乱れている）" if p.off_balance else "体勢安定"
    return (
        f"戦役: {c.name}（第{c.day}日・第{c.turn}ターン）\n"
        f"地形・天候: {sec.terrain} / {sec.weather}\n"
        f"全体兵力規模: 王国軍 残約{sec.ally_total_alive:,}名（初期{sec.ally_total_initial:,}名） vs "
        f"帝国軍 残約{sec.enemy_total_alive:,}名（初期{sec.enemy_total_initial:,}名）\n"
        f"戦線状況: 味方優勢度 {c.ally_gauge}% / 部隊士気 {c.morale}/100\n"
        f"左右翼: {sec.left_flank} / {sec.right_flank}\n"
        f"正面敵軍団: {sec.enemy_unit}（{sec.frontline_note}）\n"
        f"目の前の敵分隊（第{sec.enemy_wave}波・稼働{len(alive_enemies)}/{len(sec.enemy_squad)}名）: {', '.join(alive_enemies) or '全滅'}\n"
        f"主人公: {p.name}（{rank_name} / 状態:{p.status.value} / {stance_str} / 疲労:{p.fatigue}/100）\n"
        f"自軍分隊（主人公＋稼働{len(alive_mates)}/{len(state.squad)}名）: {', '.join(alive_mates) or '全滅'}\n"
        f"上官命令: {order_str}"
    )

def generate_initial_scene(state: GameState) -> str:
    c = state.campaign
    sec = c.sector
    p = state.player
    rank_name = RANK_SPECS[p.rank].name
    mates = [m for m in state.squad if m.status != HealthStatus.DEAD]
    mate_names = "、".join(m.name for m in mates[:3]) if mates else "隣の小隊の兵たち"
    lead_enemy = sec.enemy_squad[0] if sec.enemy_squad else None
    enemy_desc = f"{lead_enemy.label}（{lead_enemy.weapon}）" if lead_enemy else "帝国軍の前衛"

    client = get_gemini_client()
    if client is not None:
        prompt = (
            f"{_build_battle_context_snapshot(state)}\n\n"
            "上記状況で戦役が開幕し、数千の兵がぶつかる戦列の中で主人公の分隊が最前線で敵前衛と接触した瞬間の導入描写を書け。"
        )
        try:
            resp = generate_with_fallback(
                client,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.8,
                ),
            )
            if resp.text and resp.text.strip():
                return resp.text.strip()
        except Exception:
            pass

    return (
        f"鉛色の空の下、{sec.weather}が{sec.terrain}を容赦なく濡らしている。"
        f"見渡す限りの戦列には王国軍約{sec.ally_total_initial:,}名と、正面に布陣する{sec.enemy_unit}が対峙し、"
        f"無数の槍の穂先と軍旗が重苦しく揺れていた。\n\n"
        f"{rank_name}の{p.name}は、右隣の{mate_names}ら分隊の仲間と木盾の縁をぴたりと重ね、足元のぬかるみを踏みしめる。"
        f"やがて開戦の角笛が大地を震わせ、数千の怒号とともに両軍の戦列が激突した。"
        f"鉄と木が砕ける轟音の中、砂煙と泥飛沫の向こうから**{enemy_desc}**が低い姿勢で槍を突き出しながら迫ってくる——！"
    )


def _format_narrative_prompt(state: GameState, res: TurnResult) -> str:
    """AI描写生成用のプロンプト文字列を組み立てる"""
    events_summary = (
        "\n".join(f"- {format_event(ev)}" for ev in res.events)
        if res.events
        else "- 特筆すべき付随イベントなし"
    )

    roll_notes = []
    for idx, rb in enumerate(res.sub_rolls, start=1):
        status_txt = "成功" if rb.success else "失敗"
        fric_txt = "（摩擦あり）" if rb.friction else ""
        extra = " / ".join(x for x in [rb.partner_note, rb.enemy_note] if x)
        roll_notes.append(f"行動{idx}『{rb.sub_action}』[{rb.stat_used.value}]: {status_txt}{fric_txt} {extra}")

    return (
        f"{_build_battle_context_snapshot(state)}\n\n"
        f"【今ターンの行動と判定結果】\n"
        f"プレイヤーの宣言行動: {res.action_text}\n"
        f"総合結果: {res.outcome.value}\n"
        f"詳細内訳:\n" + "\n".join(roll_notes) + "\n"
        f"全体戦況の変化: {res.macro_code}（局地寄与 {res.local_war_impact:+.1f}% / 全体変動 {res.macro_delta:+.1f}% → 現在優勢度 {res.new_ally_gauge}%）\n"
        f"発生した事実:\n{events_summary}\n\n"
        "上記の事実（特に協力した仲間の動き、対峙した敵兵の練度や武装、体勢崩れや負傷の有無、左右翼と数千人規模の戦列全体の押し合い）を忠実に反映し、泥臭く臨場感のある戦場描写を書け。"
    )


def _format_macro_fallback(state: GameState, macro_code: str) -> str:
    """全体戦況コードに応じたローカルフォールバック描写を返す"""
    sec = state.campaign.sector
    macro_map = {
        "MACRO_BREAKTHROUGH": f"遠方では味方主力の鬨の声が上がり、王国軍（残約{sec.ally_total_alive:,}名）が帝国軍の戦列をじわりと押し込み始めている。",
        "MACRO_ADVANCE": f"戦線全体でも味方がわずかに前へ出ており、{sec.left_flank}・{sec.right_flank}と連動して戦線を保っている。",
        "MACRO_PUSHED_BACK": f"しかし戦線全体では帝国軍（残約{sec.enemy_total_alive:,}名）の圧力が勝り、周囲の部隊が数歩ずつ押し下げられている。",
        "MACRO_COLLAPSE": "隣接する中隊が崩れ始め、側面から押し寄せる敵の怒号が戦場全体を重苦しく包み込んでいる。",
        "MACRO_HOLD": f"周囲の{sec.left_flank}や{sec.right_flank}からも激しい槍撃の音が響き続け、戦線全体の押し合いはなお拮抗している。",
    }
    return macro_map.get(macro_code, "")


def _generate_narrative_fallback(state: GameState, res: TurnResult) -> str:
    """AI未接続・エラー時のローカル戦場描写を生成する"""
    p = state.player
    alive_mates = [m for m in state.squad if m.status != HealthStatus.DEAD]
    mate = random.choice(alive_mates) if alive_mates else None
    mate_part = (
        f"隣の{mate.name}が{mate.quote}と叫びながら盾を押し当てて支える中、"
        if mate
        else "周囲の戦友が倒れ孤独な戦列となる中、"
    )

    template = _OUTCOME_FALLBACK_TEMPLATES.get(
        res.outcome, _OUTCOME_FALLBACK_TEMPLATES[OutcomeType.FAILURE_WITH_FRICTION]
    )
    core_desc = template.format(
        player_name=p.name,
        action_text=res.action_text,
        mate_part=mate_part,
    )
    stance_note = "足元が乱れて体勢を崩しており、次の瞬間が命取りになりかねない。" if p.off_balance else ""
    macro_desc = _format_macro_fallback(state, res.macro_code)
    return f"{core_desc} {stance_note}\n\n{macro_desc}".strip()


def generate_turn_narrative(state: GameState, res: TurnResult) -> str:
    """今ターンの戦場描写を生成する（AI優先・失敗時はローカルフォールバック）"""
    client = get_gemini_client()
    if client is not None:
        prompt = _format_narrative_prompt(state, res)
        try:
            resp = generate_with_fallback(
                client,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=SYSTEM_PROMPT,
                    temperature=0.85,
                ),
            )
            if resp.text and resp.text.strip():
                return resp.text.strip()
        except Exception:
            pass

    return _generate_narrative_fallback(state, res)
