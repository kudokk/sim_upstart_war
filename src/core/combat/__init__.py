from __future__ import annotations

from core.combat.camp_orders import check_and_apply_promotion, roll_next_turn_order
from core.combat.casualties import (
    INJURY_PARTS,
    apply_enemy_casualties,
    apply_equipment_wear,
    apply_merit_theft_if_any,
    apply_squad_casualties,
    get_comrade_assist_bonus,
    grant_exp,
    resolve_player_hit_check,
)
from core.combat.engine import step_battle_turn
from core.combat.night_camp import (
    advance_to_next_day,
    perform_night_action,
    process_nightfall_replenishment,
    use_field_first_aid,
)

__all__ = [
    "INJURY_PARTS",
    "advance_to_next_day",
    "apply_enemy_casualties",
    "apply_equipment_wear",
    "apply_merit_theft_if_any",
    "apply_squad_casualties",
    "check_and_apply_promotion",
    "get_comrade_assist_bonus",
    "grant_exp",
    "perform_night_action",
    "process_nightfall_replenishment",
    "resolve_player_hit_check",
    "roll_next_turn_order",
    "step_battle_turn",
    "use_field_first_aid",
]