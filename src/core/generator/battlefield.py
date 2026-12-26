from __future__ import annotations

import random

from core.enums import HealthStatus
from core.generator.roster import FLANK_STATUSES, generate_enemy_squad
from core.models import BattlefieldSector, EnemySoldier

_SKILL0_TELEGRAPHS: tuple[tuple[str, str], ...] = (
    ("恐怖で腰が引けつつも、周囲の怒号に押されて槍を闇雲に突き出そうとしている", "姿勢が高く脇がガラ空き。盾で穂先を払えば簡単に体勢を崩せる"),
    ("木盾の陰に身を縮め、隙を見て主人公の足元を突こうと穂先を下げている", "重心が前に傾いている。盾の縁で槍先を押し下げれば前につんのめる"),
    ("隣の兵と盾をぶつけ合いながら、ぎこちない足取りで一歩踏み込もうとしている", "隣の兵と盾が干渉して左肩が浮いている。その隙間へ踏み込めば崩せる"),
)

_VETERAN_TELEGRAPHS: tuple[tuple[str, str], ...] = (
    ("大盾の縁を隣と重ね、主人公の喉元と左膝を同時に突こうと腰を落としている", "低い姿勢のため頭上の防御が薄い。上段から盾の縁を叩けば視界を奪える"),
    ("長い槍の柄でこちらの槍先を叩き落とし、懐へ踏み込むタイミングを計っている", "柄を振るう瞬間に右脇が空く。あえて槍を引いて懐へ潜り込めば好機になる"),
    ("盾を正面に突き出して体重を浴びせ、こちらの陣列を力任せに押し割ろうとしている", "体重を前に預けきっている。半身で受け流せば勢い余って前へつんのめる"),
)

def _update_macro_casualties_and_flanks(
    sector: BattlefieldSector,
    ally_gauge: float,
    r: random.Random,
) -> None:
    """主力兵力の残存数と、同じ小隊内の隣接分隊（第1・第3分隊）の状況を更新する"""
    ally_loss_factor = max(0.35, 0.55 + (ally_gauge / 100.0) * 0.45)
    enemy_loss_factor = max(0.30, 0.55 + ((100.0 - ally_gauge) / 100.0) * 0.45)
    sector.ally_total_alive = min(sector.ally_total_alive, int(sector.ally_total_initial * ally_loss_factor))
    sector.enemy_total_alive = min(sector.enemy_total_alive, int(sector.enemy_total_initial * enemy_loss_factor))

    if r.randint(1, 100) <= 35 and sector.left_flank_men > 3:
        sector.left_flank_men -= 1
    if r.randint(1, 100) <= 35 and sector.right_flank_men > 3:
        sector.right_flank_men -= 1

    if r.randint(1, 100) <= 55:
        sector.left_flank = f"左隣・第1分隊（残{sector.left_flank_men}名）：{r.choice(FLANK_STATUSES)}"
    if r.randint(1, 100) <= 55:
        sector.right_flank = f"右隣・第3分隊（残{sector.right_flank_men}名）：{r.choice(FLANK_STATUSES)}"

def _ensure_active_enemy_squad(
    sector: BattlefieldSector,
    campaign_index: int,
    r: random.Random,
    notes: list[str],
) -> list[EnemySoldier]:
    """敵分隊の全滅時の次ウェーブ補充と、前衛不在時の後衛繰り上げを行う"""
    if not sector.enemy_squad:
        sector.enemy_squad = generate_enemy_squad(wave=sector.enemy_wave, campaign_index=campaign_index, rng=r)

    alive_enemies = [e for e in sector.enemy_squad if e.status != HealthStatus.DEAD]
    if not alive_enemies:
        sector.enemy_wave += 1
        sector.enemy_squad = generate_enemy_squad(wave=sector.enemy_wave, campaign_index=campaign_index, rng=r)
        alive_enemies = sector.enemy_squad
        notes.append(f"目の前の敵分隊を撃破した直後、後続の『第{sector.enemy_wave}波・敵増援分隊』が死体を乗り越えて押し寄せてきた！")

    front_alive = [e for e in alive_enemies if "前列" in e.position]
    back_alive = [e for e in alive_enemies if "第2列" in e.position]
    if not front_alive and back_alive:
        promoted = back_alive[0]
        promoted.position = "正面最前列（穴埋め前進）"
        notes.append(f"前列が崩れた穴を埋めるため、後列にいた『{promoted.label}（{promoted.weapon}）』が最前列へ飛び出してきた！")

    return alive_enemies

def _assign_enemy_next_moves(alive_enemies: list[EnemySoldier], r: random.Random) -> None:
    """生存している敵兵それぞれの状態・武器・練度に応じた次の予備動作と弱点ヒントを設定する"""
    for e in alive_enemies:
        if e.status == HealthStatus.HEAVY_INJURY:
            e.next_move = f"{e.injury_detail}から激しく出血し、片膝をついて後列へ下がろうとしている"
            e.weakness_hint = "傷口を庇って反応が遅れている。追撃すれば確実に仕留められる"
        elif e.status == HealthStatus.LIGHT_INJURY:
            e.next_move = f"{e.injury_detail}の傷を庇いながらも、歯を食いしばって盾を構え直している"
            e.weakness_hint = f"{e.injury_detail}側の踏ん張りが効いていない。負傷側へ圧力をかければ崩せる"
        elif "斧" in e.weapon:
            e.next_move = "前列の槍兵の隙間から斧を振りかぶり、こちらの盾の縁を叩き割ろうとしている"
            e.weakness_hint = "振りかぶった右脇と懐がガラ空き。一歩踏み込めば体勢を崩せる"
        elif "投槍" in e.weapon:
            e.next_move = "一歩下がって投槍を肩に担ぎ、こちらの隊列の切れ目を狙って狙いを定めている"
            e.weakness_hint = "投擲の構えで防御が薄い。一気に間合いを詰めれば行動を潰せる"
        elif e.skill == 0:
            e.next_move, e.weakness_hint = r.choice(_SKILL0_TELEGRAPHS)
        else:
            e.next_move, e.weakness_hint = r.choice(_VETERAN_TELEGRAPHS)

def _update_frontline_summary(
    sector: BattlefieldSector,
    lead_enemy: EnemySoldier,
    ally_gauge: float,
    macro_code: str,
    r: random.Random,
) -> None:
    """交戦間合い・先頭敵の動き・戦線全体の状況テキストを更新する"""
    sector.engagement_range = r.choice([
        "至近距離（槍先1.5m・穂先が交錯する間合い）",
        "密着乱戦（0.5m・盾と盾が激しく押し合う距離）",
        "至近距離（槍先2m・足元の泥と死体を踏みしめる間合い）",
    ])
    sector.enemy_immediate_move = f"【{lead_enemy.label}（{lead_enemy.position}／練度{lead_enemy.skill}／{lead_enemy.status.value}）】が{lead_enemy.next_move}"

    if macro_code == "MACRO_BREAKTHROUGH":
        sector.frontline_note = "味方主力が敵戦線の一角を押し込み始めた！だが敵予備兵力も穴埋めに動いている。"
    elif macro_code == "MACRO_COLLAPSE":
        sector.frontline_note = "隣接連隊が押し込まれて側面が危うい！隊列を乱さず踏ん張る瀬戸際だ！"
    elif ally_gauge >= 68.0:
        sector.frontline_note = "敵軍の隊列が乱れ始めたが、敵将の監督部隊が踏みとどまっている。"
    elif ally_gauge <= 32.0:
        sector.frontline_note = "自軍の損耗が嵩み、陣形維持に必死な消耗戦となっている。"
    else:
        sector.frontline_note = "数千の兵が泥に足を取られながら押し合う、一進一退の消耗戦が続いている。"

def update_battlefield_sector(
    sector: BattlefieldSector,
    ally_gauge: float,
    macro_code: str,
    campaign_index: int = 0,
    rng: random.Random | None = None,
) -> list[str]:
    """戦場セクター全体の兵力・隣接分隊・敵ウェーブ・予備動作を更新するオーケストレーター"""
    r = rng or random.Random()
    notes: list[str] = []

    _update_macro_casualties_and_flanks(sector, ally_gauge, r)
    alive_enemies = _ensure_active_enemy_squad(sector, campaign_index, r, notes)
    _assign_enemy_next_moves(alive_enemies, r)
    _update_frontline_summary(sector, alive_enemies[0], ally_gauge, macro_code, r)

    return notes
