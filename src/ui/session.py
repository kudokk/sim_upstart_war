from __future__ import annotations

import streamlit as st

from ai.narrator import generate_initial_scene
from core.config import INITIAL_CAMPAIGN, INITIAL_PLAYER
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, StatType
from core.generator import generate_battlefield, generate_squad
from core.models import ActiveOrder, Campaign, Equipment, GameState, Npc, Player
from data.storage import DEFAULT_SAVE_PATH, load_game, save_game

_TRANSIENT_SESSION_KEYS: tuple[str, ...] = (
    "last_night_events",
    "night_transition_events",
)


def build_initial_npcs() -> list[Npc]:
    """初期登場人物（上官・下士官・戦友・輜重係）を生成する"""
    return [
        Npc("noble_1", "ヴァレン卿", "第3中隊長・貴族子弟", NpcRole.NOBLE_OFFICER, trust=10, greed=45, note="手柄を焦る名門貴族の三男"),
        Npc("sergeant_1", "バルド軍曹", "古参下士官", NpcRole.SERGEANT, trust=20, greed=15, note="叩き上げの古参兵。無謀な突撃を嫌う"),
        Npc("comrade_1", "トマス", "同郷の二等槍兵", NpcRole.COMRADE, trust=45, greed=10, note="隣村出身の戦友"),
        Npc("qm_1", "ゴルド", "輜重係・主計兵", NpcRole.QUARTERMASTER, trust=15, greed=40, note="物資を握る抜け目ない男"),
    ]


def create_new_game() -> tuple[GameState, list[str]]:
    """新規プレイ用の初期ゲーム状態と導入シーンを生成する"""
    player = Player(
        name=INITIAL_PLAYER["name"],
        age=INITIAL_PLAYER["age"],
        rank=INITIAL_PLAYER["rank"],
        merit=INITIAL_PLAYER["merit"],
        literacy=INITIAL_PLAYER["literacy"],
        stats={StatType(k): v for k, v in INITIAL_PLAYER["stats"].items()},
        exp={StatType(k): v for k, v in INITIAL_PLAYER["exp"].items()},
        status=HealthStatus(INITIAL_PLAYER["status"]),
        fatigue=INITIAL_PLAYER["fatigue"],
        money_copper=INITIAL_PLAYER["money_copper"],
        equipment={
            EquipSlot(k): Equipment(**v) for k, v in INITIAL_PLAYER["equipment"].items()
        },
        items=dict(INITIAL_PLAYER["items"]),
        off_balance=False,
    )
    name, ally_gauge, enemy_def, sector = generate_battlefield(0)
    campaign = Campaign(
        name=name,
        day=INITIAL_CAMPAIGN["day"],
        turn=INITIAL_CAMPAIGN["turn"],
        ally_gauge=ally_gauge,
        enemy_defense_mod=enemy_def,
        phase=GamePhase.BATTLE,
        campaign_index=0,
        morale=INITIAL_CAMPAIGN["morale"],
        sector=sector,
    )
    state = GameState(
        player=player,
        squad=generate_squad(5),
        campaign=campaign,
        npcs=build_initial_npcs(),
        active_order=ActiveOrder(),
    )
    intro = generate_initial_scene(state)
    return state, [intro]


def reset_game_session() -> None:
    """ゲーム状態を新規作成し、前周回の一時セッションキーも掃除して保存する"""
    for key in _TRANSIENT_SESSION_KEYS:
        st.session_state.pop(key, None)

    new_state, new_logs = create_new_game()
    st.session_state.game_state = new_state
    st.session_state.battle_logs = new_logs
    save_game(new_state, new_logs)


def init_session() -> None:
    """セッション初回アクセス時にセーブデータを復元または新規作成する"""
    if "game_state" not in st.session_state:
        if DEFAULT_SAVE_PATH.exists():
            try:
                state, logs = load_game(DEFAULT_SAVE_PATH)
                st.session_state.game_state = state
                st.session_state.battle_logs = logs
                return
            except Exception:
                pass
        state, logs = create_new_game()
        st.session_state.game_state = state
        st.session_state.battle_logs = logs


def render_gameover_view(state: GameState) -> None:
    """戦死・戦線崩壊時のゲームオーバー画面を描画する"""
    p = state.player
    c = state.campaign
    if p.status == HealthStatus.DEAD:
        st.error(f"💀 **{p.name} は {c.name}（第{c.day}日・{c.turn}ターン）にて戦死した……。**")
    else:
        st.error(f"🏳 **王国軍の戦線が崩壊（戦況 0%）。** {p.name} は敗走の混乱の中で消息を絶った……。")

    for entry in st.session_state.battle_logs[-3:]:
        with st.container(border=True):
            st.markdown(entry)

    if st.button("🔄 新たな兵士として最初からやり直す", type="primary", use_container_width=True):
        reset_game_session()
        st.rerun()
