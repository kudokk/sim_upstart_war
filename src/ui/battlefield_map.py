from __future__ import annotations

import unicodedata

from core.enums import HealthStatus
from core.models import EnemySoldier, GameState


def _pad_visual(text: str, width: int) -> str:
    """全角(2幅)・半角(1幅)を考慮して指定幅で切り詰め＆スペース埋めを行う"""
    cur = 0
    out: list[str] = []
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("F", "W", "A") else 1
        if cur + w > width:
            break
        out.append(ch)
        cur += w
    return "".join(out) + (" " * max(0, width - cur))


def _extract_raw_posture(e: EnemySoldier) -> str:
    """観察0のプレイヤーにも肉眼で見える『物理的な体勢・兆候』だけを抽出する"""
    if e.status == HealthStatus.HEAVY_INJURY:
        return f"{e.injury_detail}から激しく出血し、片膝をついて苦しそうに呼吸している"
    if e.status == HealthStatus.LIGHT_INJURY:
        return f"{e.injury_detail}から血を流しつつ、荒い息で{e.weapon}を構え直している"

    move = e.next_move
    if any(k in move for k in ["振りかぶり", "大上段", "叩き割"]):
        return f"{e.weapon}を頭上高く振りかぶり、肩が大きく上がっている"
    if any(k in move for k in ["足元", "低く", "下段", "腰を落として"]):
        return f"重心を低く落とし、{e.weapon}の穂先を地面すれすれに下げている"
    if any(k in move for k in ["投槍", "担ぎ"]):
        return "一歩後ろへ下がり、右肩に投槍を担いで腕を引いている"
    if any(k in move for k in ["押し割", "体重を浴びせ", "踏み込"]):
        return "前のめりに体重を預け、盾を正面に突き出して突っ込んでくる気配がある"
    if any(k in move for k in ["腰が引け", "震える手", "ぎこちない"]):
        return f"腰が引けたまま{e.weapon}を握り締め、視線が落ち着かない"
    return f"{e.weapon}を正面に構え、こちらの出方を窺いながらじりじりと間合いを詰めている"


def _infer_weakness_from_move(next_move: str) -> str:
    """敵の予備動作テキストから弱点ヒントを推論する"""
    if any(k in next_move for k in ["振りかぶり", "大上段", "叩き割"]):
        return "振りかぶった脇腹と懐がガラ空き。一歩踏み込めば体勢を崩せる"
    if any(k in next_move for k in ["足元", "低く", "下段", "腰を落として"]):
        return "重心が前に傾いている。盾で槍先を押し下げれば前につんのめる"
    if any(k in next_move for k in ["盾", "重ね", "固め", "押し割"]):
        return "盾に意識が集中している。槍の柄で盾の端を弾けば隙間が空く"
    if any(k in next_move for k in ["投槍", "担ぎ"]):
        return "投擲の構えで防御が薄い。一気に間合いを詰めれば行動を潰せる"
    return "踏み込みの瞬間に軸足が浮く。タイミングを合わせて突き返せば崩せる"


def format_enemy_telegraph(e: EnemySoldier, effective_observe: int) -> str:
    """主人公の実効観察値に応じて、敵の予備動作の見え方（解像度）を変化させる"""
    ob_tag = "【⚠️体勢崩れ（好機 DC-3）】" if e.off_balance else ""

    if effective_observe <= 0:
        raw_posture = _extract_raw_posture(e)
        return f"{ob_tag}{raw_posture}"
    if effective_observe <= 2:
        return f"{ob_tag}{e.next_move}（狙いを察知）"

    hint = e.weakness_hint or _infer_weakness_from_move(e.next_move)
    return f"{ob_tag}{e.next_move} 【看破：{hint}】"


def build_tactical_aa(state: GameState) -> str:
    """小隊内の隣接分隊（第1・第2・第3分隊）と目の前の陣形をAAで描画する"""
    sec = state.campaign.sector
    p = state.player

    left_cond = (
        "苦戦中"
        if any(k in sec.left_flank for k in ["苦戦", "押され", "崩れ"])
        else ("優勢" if "優勢" in sec.left_flank else "交戦中")
    )
    right_cond = (
        "苦戦中"
        if any(k in sec.right_flank for k in ["苦戦", "押され", "崩れ"])
        else ("優勢" if "優勢" in sec.right_flank else "交戦中")
    )

    def get_lane(pos_str: str) -> str:
        if any(k in pos_str for k in ["第2列", "後", "二列", "支援", "監督"]):
            return "B"
        if any(k in pos_str for k in ["左", "西"]):
            return "L"
        if any(k in pos_str for k in ["右", "東"]):
            return "R"
        return "C"

    e_lanes: dict[str, list[str]] = {"L": [], "C": [], "R": [], "B": []}
    for e in sec.enemy_squad:
        if e.status != HealthStatus.DEAD:
            tag = "(崩)" if e.off_balance else ("(傷)" if e.status != HealthStatus.HEALTHY else "")
            e_lanes[get_lane(e.position)].append(f"{e.label}{tag}")

    a_lanes: dict[str, list[str]] = {"L": [], "C": [], "R": [], "B": []}
    p_tag = (
        "(崩)"
        if p.off_balance
        else ("(重)" if p.status == HealthStatus.HEAVY_INJURY else ("(軽)" if p.status == HealthStatus.LIGHT_INJURY else ""))
    )
    a_lanes["C"].append(f"★{p.name}{p_tag}")
    for m in state.squad[:5]:
        if m.status != HealthStatus.DEAD:
            tag = "(重)" if m.status == HealthStatus.HEAVY_INJURY else ("(軽)" if m.status == HealthStatus.LIGHT_INJURY else "")
            a_lanes[get_lane(m.position)].append(f"{m.name}{tag}")

    def fmt_cell(items: list[str], width: int) -> str:
        raw = " / ".join(items) if items else "（空白）"
        return _pad_visual(raw, width)

    aa_lines = [
        f"================ 第2小隊・戦線配置図（{sec.engagement_range}） ================",
        f"【小隊ライン】 [左隣:第1分隊({sec.left_flank_men}名・{left_cond})] ══ ★[自隊:第2分隊]★ ══ [右隣:第3分隊({sec.right_flank_men}名・{right_cond})]",
        "--------------------------------------------------------------------------------",
        f"【敵・第2列】  {fmt_cell(e_lanes['B'], 64)}",
        f"【敵・最前列】 [左] {fmt_cell(e_lanes['L'], 18)} | [正面] {fmt_cell(e_lanes['C'], 20)} | [右] {fmt_cell(e_lanes['R'], 18)}",
        "  ---------------------------- ⚔ 交戦ライン ⚔ ----------------------------",
        f"【味方最前列】 [左] {fmt_cell(a_lanes['L'], 18)} | [正面] {fmt_cell(a_lanes['C'], 20)} | [右] {fmt_cell(a_lanes['R'], 18)}",
        f"【味方第2列】  {fmt_cell(a_lanes['B'], 64)}",
        "================================================================================",
    ]
    return "\n".join(aa_lines)
