from enum import StrEnum


class HealthStatus(StrEnum):
    HEALTHY = "健康"
    LIGHT_INJURY = "軽傷"
    HEAVY_INJURY = "重傷"
    DEAD = "戦死"


class GamePhase(StrEnum):
    BATTLE = "battle"
    INTERMISSION = "intermission"
    COMPLETED = "completed"


class StatType(StrEnum):
    MELEE = "白兵"
    RANGED = "射撃"
    COMMAND = "指揮"
    TACTICS = "知略"
    ENDURANCE = "耐久"
    NEGOTIATION = "交渉"


class EquipSlot(StrEnum):
    MAIN_WEAPON = "長槍"
    SHIELD = "盾"
    HELMET = "兜"
    ARMOR = "鎧"
    SUB_WEAPON = "副武装"


class OutcomeType(StrEnum):
    CRITICAL_SUCCESS = "大成功（摩擦なし）"
    SUCCESS_WITH_FRICTION = "成功（戦場の摩擦発生・代償あり）"
    STALEMATE = "膠着・押し返し失敗"
    FAILURE_WITH_FRICTION = "失敗（戦場の摩擦発生・痛手）"
