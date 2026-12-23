from dataclasses import asdict
import json
from pathlib import Path
from typing import Any
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, StatType
from core.models import (
    ActiveOrder,
    BattlefieldSector,
    Campaign,
    EnemySoldier,
    Equipment,
    GameState,
    Npc,
    Player,
    SquadMember,
)

DEFAULT_SAVE_PATH = Path("saves/campaign_save.json")

def _serialize_state(state: GameState) -> dict[str, Any]:
    raw = asdict(state)
    raw["player"]["stats"] = {k.value: v for k, v in state.player.stats.items()}
    raw["player"]["exp"] = {k.value: v for k, v in state.player.exp.items()}
    raw["player"]["status"] = state.player.status.value
    raw["player"]["equipment"] = {
        k.value: {"name": v.name, "wear": v.wear, "broken": v.broken}
        for k, v in state.player.equipment.items()
    }
    for idx, m in enumerate(state.squad):
        raw["squad"][idx]["status"] = m.status.value
    for idx, e in enumerate(state.campaign.sector.enemy_squad):
        raw["campaign"]["sector"]["enemy_squad"][idx]["status"] = e.status.value
    for idx, n in enumerate(state.npcs):
        raw["npcs"][idx]["role"] = n.role.value
        raw["npcs"][idx]["status"] = n.status.value
    raw["campaign"]["phase"] = state.campaign.phase.value
    raw["active_order"]["order_type"] = state.active_order.order_type.value
    return raw

def save_game(state: GameState, logs: list[str], path: Path = DEFAULT_SAVE_PATH) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 4,
        "state": _serialize_state(state),
        "logs": logs[-80:],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

def load_game(path: Path = DEFAULT_SAVE_PATH) -> tuple[GameState, list[str]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    s_raw = payload["state"]
    p_raw = s_raw["player"]

    player = Player(
        name=p_raw["name"],
        age=p_raw["age"],
        rank=p_raw["rank"],
        merit=p_raw["merit"],
        literacy=p_raw.get("literacy", 15),
        stats={StatType(k): v for k, v in p_raw["stats"].items()},
        exp={StatType(k): v for k, v in p_raw.get("exp", {}).items()},
        status=HealthStatus(p_raw["status"]),
        fatigue=p_raw["fatigue"],
        money_copper=p_raw["money_copper"],
        equipment={
            EquipSlot(k): Equipment(**v) for k, v in p_raw["equipment"].items()
        },
        items=p_raw["items"],
        off_balance=p_raw.get("off_balance", False),
    )

    squad = [
        SquadMember(
            name=m["name"],
            status=HealthStatus(m["status"]),
            skill=m["skill"],
            rank_title=m.get("rank_title", "二等槍兵"),
            trait=m.get("trait", "徴募兵"),
            weapon_wear=m.get("weapon_wear", 15),
            injury_detail=m.get("injury_detail", "なし"),
            position=m.get("position", "最前列・右隣"),
            current_action=m.get("current_action", "大盾を構えて槍衾の隙間を塞いでいる"),
            quote=m.get("quote", "「……生き残るしかない」"),
        )
        for m in s_raw["squad"]
    ]

    npcs = [
        Npc(
            npc_id=n["npc_id"],
            name=n["name"],
            title=n["title"],
            role=NpcRole(n["role"]),
            trust=n["trust"],
            greed=n["greed"],
            status=HealthStatus(n.get("status", HealthStatus.HEALTHY.value)),
            note=n.get("note", ""),
        )
        for n in s_raw.get("npcs", [])
    ]

    c_raw = s_raw["campaign"]
    sec_raw = c_raw.get("sector", {})
    enemy_sq_raw = sec_raw.get("enemy_squad", [])
    enemy_squad = [
        EnemySoldier(
            label=e["label"],
            weapon=e["weapon"],
            position=e["position"],
            skill=e.get("skill", 0),
            status=HealthStatus(e.get("status", HealthStatus.HEALTHY.value)),
            injury_detail=e.get("injury_detail", "なし"),
            next_move=e.get("next_move", "大盾を構え、槍先を低くして踏み込もうとしている"),
        )
        for e in enemy_sq_raw
    ]

    sector = BattlefieldSector(
        terrain=sec_raw.get("terrain", "ぬかるんだ平原"),
        weather=sec_raw.get("weather", "曇天・小雨"),
        left_flank=sec_raw.get("left_flank", "左翼（第1小隊・48名）：膠着状態"),
        right_flank=sec_raw.get("right_flank", "右翼（第3小隊・44名）：敵の圧力を受けて後退気味"),
        enemy_unit=sec_raw.get("enemy_unit", "帝国軍・第4徴募歩兵連隊（約3,500名）"),
        frontline_note=sec_raw.get("frontline_note", "数千の槍衾がぶつかり合い、見渡す限りの戦列で怒号と金属音が響いている。"),
        defense_penalty=sec_raw.get("defense_penalty", -3),
        engagement_range=sec_raw.get("engagement_range", "至近距離（槍先1.5m・穂先が交錯する間合い）"),
        enemy_immediate_move=sec_raw.get("enemy_immediate_move", "敵前列が盾を並べ、槍の穂先を揃えて圧力をかけてきている。"),
        enemy_squad=enemy_squad,
        enemy_wave=sec_raw.get("enemy_wave", 1),
        ally_total_initial=sec_raw.get("ally_total_initial", 3200),
        enemy_total_initial=sec_raw.get("enemy_total_initial", 3500),
        ally_total_alive=sec_raw.get("ally_total_alive", 3200),
        enemy_total_alive=sec_raw.get("enemy_total_alive", 3500),
        left_flank_men=sec_raw.get("left_flank_men", 48),
        right_flank_men=sec_raw.get("right_flank_men", 44),
    )

    campaign = Campaign(
        name=c_raw["name"],
        day=c_raw["day"],
        turn=c_raw["turn"],
        ally_gauge=c_raw["ally_gauge"],
        enemy_defense_mod=c_raw["enemy_defense_mod"],
        phase=GamePhase(c_raw["phase"]),
        campaign_index=c_raw.get("campaign_index", 0),
        morale=c_raw.get("morale", 60),
        used_tactics=c_raw.get("used_tactics", []),
        sector=sector,
    )

    ao_raw = s_raw.get("active_order", {})
    active_order = ActiveOrder(
        order_type=OrderType(ao_raw.get("order_type", OrderType.NONE.value)),
        issuer_name=ao_raw.get("issuer_name", ""),
        description=ao_raw.get("description", ""),
        dc_penalty=ao_raw.get("dc_penalty", 0),
    )

    state = GameState(
        player=player,
        squad=squad,
        campaign=campaign,
        npcs=npcs,
        active_order=active_order,
    )
    return state, payload.get("logs", [])
