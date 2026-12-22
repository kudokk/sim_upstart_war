import json
from dataclasses import asdict
from pathlib import Path
from core.models import GameState, Player, Equipment, SquadMember, Campaign

def save_game(state: GameState, filepath: str = "save_data.json") -> None:
    Path(filepath).write_text(
        json.dumps(asdict(state), ensure_ascii=False, indent=2),
        encoding="utf-8"
    )

def load_game(filepath: str = "save_data.json") -> GameState:
    raw = json.loads(Path(filepath).read_text(encoding="utf-8"))
    p_raw = raw["player"]
    eq_map = {k: Equipment(**v) for k, v in p_raw["equipment"].items()}
    player = Player(**{**p_raw, "equipment": eq_map})
    squad = [SquadMember(**m) for m in raw["squad"]]
    campaign = Campaign(**raw["campaign"])
    return GameState(player=player, squad=squad, campaign=campaign)

