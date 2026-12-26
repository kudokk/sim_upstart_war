from __future__ import annotations

import streamlit as st

from core.combat import advance_to_next_day, perform_night_action
from core.models import DomainEvent, GameState
from data.storage import save_game
from ui.formatter import format_event


def _execute_night_camp_action(
    state: GameState,
    events: list[DomainEvent],
    *,
    clear_night_events: bool = False,
    store_transition_events: bool = False,
) -> None:
    """夜営アクションの結果をセッションとセーブデータに反映して再描画する"""
    st.session_state["last_night_events"] = [] if clear_night_events else events
    if store_transition_events:
        st.session_state["night_transition_events"] = events

    save_game(state, st.session_state.battle_logs)
    st.rerun()


def _render_night_camp_actions(state: GameState) -> None:
    """野営中の3つの行動ボタンと直近の結果ログを描画する"""
    p = state.player
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("🔥 焚き火で休息・体力回復", use_container_width=True):
            _execute_night_camp_action(state, perform_night_action(state, "rest"))

    with col2:
        has_bandage = p.items.get("包帯", 0) > 0
        if st.button("🩹 負傷の手当て（包帯消費）", use_container_width=True, disabled=not has_bandage):
            _execute_night_camp_action(state, perform_night_action(state, "treat"))

    with col3:
        if st.button("👁️ 不寝番・敵情偵察に出る", use_container_width=True):
            _execute_night_camp_action(state, perform_night_action(state, "watch"))

    last_events = st.session_state.get("last_night_events", [])
    for ev in last_events:
        st.write(f"・{format_event(ev)}")


def _render_night_camp_transitions(state: GameState) -> None:
    """翌朝への移行ボタンと戦術的撤退ボタンを描画する"""
    c_next, c_ret = st.columns(2)

    with c_next:
        if st.button("🌅 翌朝の戦列へつく（次の日へ）", type="primary", use_container_width=True):
            evs = advance_to_next_day(state)
            _execute_night_camp_action(state, evs, clear_night_events=True, store_transition_events=True)

    with c_ret:
        if st.button("🏳️ 夜陰に乗じて戦線離脱（戦術的撤退）", use_container_width=True):
            evs = perform_night_action(state, "retreat")
            _execute_night_camp_action(state, evs, clear_night_events=True)


def render_night_camp_view(state: GameState) -> None:
    """日没後の夜営フェーズ画面を描画するオーケストレーター"""
    c = state.campaign
    st.subheader(f"🌙 野営フェーズ（第{c.day}日・日没後）")
    st.info(
        "日没の角笛とともに両軍の激しい押し合いは一時中断した。"
        "篝火の明かりの下で傷の手当てや武器の手入れを行い、翌朝の戦列に備えるか、夜陰に乗じて撤退するかを選べる。"
    )

    _render_night_camp_actions(state)
    st.divider()
    _render_night_camp_transitions(state)
