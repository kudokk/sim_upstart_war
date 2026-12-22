import random
from core.models import Player, SquadMember
from data.master import FRICTION_THRESHOLD

def roll_d50() -> int:
    return random.randint(1, 50)

def calc_fatigue_penalty(fatigue: int) -> int:
    if fatigue >= 85: return -4
    if fatigue >= 70: return -3
    if fatigue >= 50: return -2
    if fatigue >= 30: return -1
    return 0

def calc_injury_penalty(status: str) -> int:
    if status == "軽傷": return -2
    if status == "重傷": return -5
    return 0

def calc_squad_bonus(squad: list[SquadMember]) -> int:
    healthy = sum(1 for m in squad if m.status == "健康")
    active = sum(1 for m in squad if m.status in ("健康", "軽傷"))
    if healthy >= 7: return 3
    if active >= 5: return 2
    if active >= 3: return 1
    return 0

def evaluate_action_roll(player: Player, squad: list[SquadMember], stat_key: str, target_dc: int, tactic_bonus: int) -> dict:
    raw = roll_d50()
    stat_val = player.stats.get(stat_key, 0)
    sq_bonus = calc_squad_bonus(squad)
    fat_pen = calc_fatigue_penalty(player.fatigue)
    inj_pen = calc_injury_penalty(player.status)
    shd_pen = -2 if player.equipment["盾"].broken else 0

    total = raw + stat_val + sq_bonus + tactic_bonus + fat_pen + inj_pen + shd_pen
    return {
        "raw": raw,
        "stat": stat_val,
        "squad": sq_bonus,
        "tactic": tactic_bonus,
        "fatigue": fat_pen,
        "injury": inj_pen,
        "shield": shd_pen,
        "total": total,
        "target_dc": target_dc,
        "success": total >= target_dc,
        "friction": raw <= FRICTION_THRESHOLD,
    }
