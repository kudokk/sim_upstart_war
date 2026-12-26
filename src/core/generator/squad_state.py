from __future__ import annotations

import random

from core.enums import HealthStatus
from core.models import SquadMember

_SQUAD_BEHAVIOR_TABLE: dict[str, tuple[str, tuple[str, ...]]] = {
    "heavy_injury": (
        "戦列の後ろへ這いずり、傷口を押さえてうずくまっている",
        (
            "「ぐっ……頼む、置いていかないでくれ……！」",
            "「血が止まらん……母さん……俺はもう……」",
            "「寒い……なんでこんなに体が冷たいんだ……誰か……」",
            "「水……少しだけでいい、水をくれ……！」",
            "「俺のことはいい、早く陣形を立て直せ……！」",
        ),
    ),
    "light_injury": (
        "血を流しながらも片膝をついて盾を支え、必死に前線を維持している",
        (
            "「かすり傷だ、まだ槍は握れる……！」",
            "「ちくしょう、痛むがここで引いたら背中を斬られる！」",
            "「血で槍の柄が滑る……誰か布を貸してくれ！」",
            "「腕が痺れるが、盾だけは絶対に下ろさんぞ！」",
            "「この程度の傷、故郷の畑仕事に比べりゃマシだ……！」",
        ),
    ),
    "panic": (
        "浮足立ちながらも後方への退路を気にしつつ、半身で盾を構えている",
        (
            "「隣の分隊が崩れたぞ！俺たちも包囲される！」",
            "「貴族の旦那はどこだ！？俺たちを捨て石にする気か！」",
            "「もう限界だ、早く退却命令を出してくれ！」",
            "「敵の数が多すぎる……押し潰されるぞ！」",
            "「おい、後ろを見ろ！味方が逃げ始めてるぞ！」",
            "「こんな所で犬死にはごめんだ……！」",
        ),
    ),
    "worn_gear": (
        "ひび割れた盾を斜めに傾け、直撃を避けながら隙を伺っている",
        (
            "「盾の板が割れそうだ、もう一撃受けたら持たんぞ！」",
            "「槍先が曲がっちまった！予備の武器はないのか！？」",
            "「鎧の革紐が切れた……次は防ぎきれんかもしれん！」",
        ),
    ),
    "high_morale": (
        "主人公の呼吸に合わせて一歩踏み込み、敵の盾の隙間へ槍を突き入れている",
        (
            "「敵の足並みが乱れたぞ！今のうちに押し込め！」",
            "「いけるぞ、あんたの指揮通り動けば勝てる！」",
            "「帝国兵どもが怯んでる！一気に突き崩すぞ！」",
        ),
    ),
    "veteran": (
        "主人公の死角をカバーする位置取りを保ち、低い姿勢で敵の動きを見極めている",
        (
            "「指示をくれ、あんたの背中は俺が預かる！」",
            "「敵の第二波が来るぞ、深呼吸して足場を固めろ！」",
            "「新兵ども、ビビるな！前の奴の盾に体を寄せろ！」",
            "「敵の指揮官が何か合図を送っている……動きが変わるぞ！」",
        ),
    ),
    "rookie": (
        "泥に足を取られないよう踏ん張り、主人公の隣で必死に槍を突き出している",
        (
            "「泥だらけだが、まだ戦える！次はどう動く！？」",
            "「喉がカラカラだ……だが指示通り動く！」",
            "「死にたくない……あんたについていけば生き残れるか！？」",
            "「前が見えねえ……合図だけはデカい声で頼む！」",
            "「足がガクガクする……でも槍だけは離さないぞ！」",
        ),
    ),
}

def _classify_squad_member_state(
    member: SquadMember,
    ally_gauge: float,
    morale: int,
) -> str:
    """分隊員の負傷・戦況・装備損耗・練度から現在の状態キーを判定する"""
    if member.status == HealthStatus.HEAVY_INJURY:
        return "heavy_injury"
    if member.status == HealthStatus.LIGHT_INJURY:
        return "light_injury"
    if ally_gauge <= 30.0 or morale <= 30:
        return "panic"
    if member.weapon_wear >= 75:
        return "worn_gear"
    if ally_gauge >= 62.0 and morale >= 65:
        return "high_morale"
    if member.skill >= 1:
        return "veteran"
    return "rookie"

def update_squad_quotes_and_wear(
    squad: list[SquadMember],
    ally_gauge: float,
    morale: int,
    rng: random.Random | None = None,
) -> None:
    """生存している分隊員の装備損耗を進め、状況に応じた行動とセリフを更新する"""
    r = rng or random.Random()
    for m in squad:
        if m.status == HealthStatus.DEAD:
            continue

        m.weapon_wear = min(100, m.weapon_wear + r.randint(1, 3))
        state_key = _classify_squad_member_state(m, ally_gauge, morale)
        action, quotes = _SQUAD_BEHAVIOR_TABLE[state_key]
        m.current_action = action
        m.quote = r.choice(quotes)
