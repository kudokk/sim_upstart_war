import json
from dataclasses import asdict
from pathlib import Path
from core.enums import (
    EquipSlot,
    GamePhase,
    HealthStatus,
    NpcRole,
    OrderType,
    StatType,
)
from core.factories import create_initial_npcs
from core.models import (
    ActiveOrder,
    Campaign,
    Equipment,
    GameState,
    Npc,
    Player,
    SquadMember,
)

SCHEMA_VERSION = 3

def save_game(state: GameState, filepath: str = "save_data.json") -> None:
    payload = {
        "schema_version": SCHEMA_VERSION,
        "state": asdict(state),
    }
    Path(filepath).write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

def load_game(filepath: str = "save_data.json") -> GameState:
    raw = json.loads(Path(filepath).read_text(encoding="utf-8"))
    data = raw["state"] if "state" in raw else raw

    p_raw = data["player"]
    player = Player(
        name=p_raw["name"],
        age=p_raw["age"],
        rank=p_raw["rank"],
        merit=p_raw["merit"],
        literacy=p_raw["literacy"],
        stats={StatType(k): v for k, v in p_raw["stats"].items()},
        exp={StatType(k): v for k, v in p_raw["exp"].items()},
        status=HealthStatus(p_raw["status"]),
        fatigue=p_raw["fatigue"],
        money_copper=p_raw["money_copper"],
        equipment={EquipSlot(k): Equipment(**v) for k, v in p_raw["equipment"].items()},
        items=p_raw["items"],
    )

    squad = [
        SquadMember(name=m["name"], status=HealthStatus(m["status"]), skill=m["skill"])
        for m in data["squad"]
    ]

    c_raw = data["campaign"]
    campaign = Campaign(
        name=c_raw["name"],
        day=c_raw["day"],
        turn=c_raw["turn"],
        ally_gauge=c_raw["ally_gauge"],
        enemy_defense_mod=c_raw["enemy_defense_mod"],
        phase=GamePhase(c_raw["phase"]),
    )

    if "npcs" in data and data["npcs"]:
        npcs = [
            Npc(
                npc_id=n["npc_id"],
                name=n["name"],
                title=n["title"],
                role=NpcRole(n["role"]),
                trust=n["trust"],
                greed=n["greed"],
                status=HealthStatus(n.get("status", "健康")),
                note=n.get("note", ""),
            )
            for n in data["npcs"]
        ]
    else:
        npcs = create_initial_npcs()

    o_raw = data.get("active_order", {})
    active_order = ActiveOrder(
        order_type=OrderType(o_raw.get("order_type", OrderType.NONE.value)),
        issuer_name=o_raw.get("issuer_name", ""),
        description=o_raw.get("description", ""),
        dc_penalty=o_raw.get("dc_penalty", 0),
    )

    return GameState(
        player=player,
        squad=squad,
        campaign=campaign,
        npcs=npcs,
        active_order=active_order,
    )
