from __future__ import annotations

import streamlit as st

from ai.narrator import generate_initial_scene
from core.config import BATTLE_CFG, SHOP_ITEMS
from core.enums import HealthStatus
from core.intermission import (
    buy_shop_item,
    deploy_next_campaign,
    perform_camp_activity,
    recruit_squad_replacements,
    repair_equipment,
    treat_injury_in_camp,
)
from core.models import DomainEvent, GameState
from data.storage import save_game
from ui.formatter import format_event


def _record_intermission_action(
    state: GameState,
    title: str,
    events: list[DomainEvent],
    extra_footer: str = "",
) -> None:
    """陣中行動の結果をログへ追記・保存して画面を再描画する"""
    ev_lines = "\n".join(f"- {format_event(e)}" for e in events)
    entry = f"#### {title}\n{ev_lines}"
    if extra_footer:
        entry = f"{entry}\n\n{extra_footer}"
    st.session_state.battle_logs.append(entry)
    save_game(state, st.session_state.battle_logs)
    st.rerun()


def _render_intermission_header(state: GameState) -> None:
    """戦役終了バナーと直近ログ3件を描画する"""
    c = state.campaign
    if c.ally_gauge >= 100.0:
        st.success(f"🎉 **{c.name} に勝利！** 部隊は後方陣地へ帰還し、次の戦役までの休養期間（{BATTLE_CFG.intermission_days}日分）に入った。")
    else:
        st.warning(f"🏳 **{c.name} から戦線撤退。** 部隊は損害を抱えつつ後方陣地へ後退し、再編と休養期間（{BATTLE_CFG.intermission_days}日分）に入った。")

    for entry in st.session_state.battle_logs[-3:]:
        with st.container(border=True):
            st.markdown(entry)


def _render_camp_activities(state: GameState) -> None:
    """陣中行動（休養・識字学習・交流・軍医治療）の4カラムボタンを描画する"""
    st.subheader("🏕 陣中行動・補給")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button("休養と訓練", use_container_width=True):
            _record_intermission_action(state, "陣中行動：休養と訓練", perform_camp_activity(state, "rest_train"))

    with col2:
        if st.button("従軍書記に読み書きを習う\n(銅貨15枚)", use_container_width=True):
            _record_intermission_action(state, "陣中行動：識字学習", perform_camp_activity(state, "study"))

    with col3:
        if st.button("酒場で軍曹・戦友と語らう\n(銅貨10枚)", use_container_width=True):
            _record_intermission_action(state, "陣中行動：陣中交流", perform_camp_activity(state, "socialize"))

    with col4:
        if st.button("軍医の治療を受ける\n(銅貨20枚)", use_container_width=True):
            _record_intermission_action(state, "陣中行動：軍医の治療", treat_injury_in_camp(state))


def _render_shop_and_smithy(state: GameState) -> None:
    """輜重隊の物資購入と鍛冶屋の装備修理・欠員補充を描画する"""
    p = state.player
    col_shop, col_rep = st.columns(2)

    with col_shop:
        st.markdown("#### 輜重隊・物資購入")
        for item_name, price in SHOP_ITEMS.items():
            if st.button(f"{item_name} を購入（銅貨 {price} 枚）", key=f"buy_{item_name}", use_container_width=True):
                _record_intermission_action(state, "物資購入", buy_shop_item(state, item_name))

    with col_rep:
        st.markdown("#### 鍛冶屋・装備修理＆補充")
        for slot, eq in p.equipment.items():
            if eq.wear > 0 or eq.broken:
                cost = max(5, eq.wear // 4)
                if st.button(f"{eq.name} を修理（損耗{eq.wear}% → 0%｜銅貨 {cost} 枚）", key=f"rep_{slot.value}", use_container_width=True):
                    _record_intermission_action(state, "装備修理", repair_equipment(state, slot))

        missing_cnt = sum(1 for m in state.squad if m.status == HealthStatus.DEAD)
        if missing_cnt > 0:
            if st.button(f"欠員補充を要請する（戦死 {missing_cnt} 名分）", use_container_width=True):
                _record_intermission_action(state, "分隊補充", recruit_squad_replacements(state))


def render_intermission_view(state: GameState) -> None:
    """戦役間の休養・補給フェーズ画面を描画するオーケストレーター"""
    _render_intermission_header(state)
    _render_camp_activities(state)
    st.divider()
    _render_shop_and_smithy(state)
    st.divider()

    if st.button("🚩 次の戦役へ出陣する", type="primary", use_container_width=True):
        evs = deploy_next_campaign(state)
        intro = generate_initial_scene(state)
        _record_intermission_action(state, "次期戦役へ出陣", evs, extra_footer=intro)
