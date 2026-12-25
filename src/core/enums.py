from enum import Enum

class StatType(str, Enum):
    SPEAR = "槍術"
    SHIELD = "盾術"
    ENDURANCE = "耐久"
    OBSERVE = "観察"
    TACTICS = "戦術"
    COMMAND = "指揮"

class HealthStatus(str, Enum):
    HEALTHY = "健康"
    LIGHT_INJURY = "軽傷"
    HEAVY_INJURY = "重傷"
    DEAD = "戦死"

class EquipSlot(str, Enum):
    MAIN_WEAPON = "主武装"
    SHIELD = "盾"
    ARMOR = "防具"

class OutcomeType(str, Enum):
    CRITICAL_SUCCESS = "大成功"
    SUCCESS_WITH_FRICTION = "成功（痛み分け）"
    STALEMATE = "膠着"
    FAILURE_WITH_FRICTION = "失敗"

class GamePhase(str, Enum):
    BATTLE = "戦闘中"
    NIGHT_CAMP = "夜営・陣中"
    INTERMISSION = "幕間（陣中休養）"
    VICTORY = "戦役勝利"
    DEFEAT = "敗北・戦死"

class NpcRole(str, Enum):
    NOBLE_OFFICER = "貴族上官"
    SERGEANT = "古参軍曹"
    COMRADE = "戦友"
    QUARTERMASTER = "輜重係"

class OrderType(str, Enum):
    NONE = "命令なし"
    RECKLESS_CHARGE = "無謀な突撃命令"
    HOLD_THE_LINE = "戦線死守命令"
