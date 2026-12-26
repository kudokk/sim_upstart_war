from __future__ import annotations

import streamlit as st

from ai.narrator import generate_turn_narrative
from core.combat import step_battle_turn, use_field_first_aid
from core.config import BATTLE_CFG
from core.enums import HealthStatus, OrderType, StatType
from core.models import GameState
from data.storage import save_game
from ui.battlefield_map import build_tactical_aa, format_enemy_telegraph
from ui.formatter import format_event, format_turn_summary

def _render_battle_header_and_metrics(state: GameState) -> None:
    """戦役タイトル・進行ターン・戦況メトリクスを描画する"""
    c = state.campaign
    sec = c.sector

    day_turn = ((c.turn - 1) % BATTLE_CFG.turns_per_day) + 1
    rem_turns = BATTLE_CFG.turns_per_day - day_turn
    sunset_str = "この合の後に日没・夜営入り" if rem_turns == 0 else f"日没まであと{rem_turns}合"
    st.subheader(f"⚔️ {c.name} ｜ 第{c.day}日・{day_turn}/{BATTLE_CFG.turns_per_day}合（通算{c.turn}T｜{sunset_str}）")

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("自軍戦況ゲージ", f"{c.ally_gauge:.1f}%")
    m2.metric("部隊士気", f"{c.morale}/100")
    m3.metric("味方主力残存", f"約{sec.ally_total_alive:,}名")
    m4.metric("敵軍主力残存", f"約{sec.enemy_total_alive:,}名")

    st.caption(f"地形・天候：{sec.terrain} / {sec.weather} ｜ {sec.frontline_note}")


def _render_tactical_board(state: GameState) -> None:
    """戦線配置図AA・敵分隊の予備動作・自軍分隊の現在行動を描画する"""
    p = state.player
    sec = state.campaign.sector

    with st.container(border=True):
        alive_enemy_cnt = sum(1 for e in sec.enemy_squad if e.status != HealthStatus.DEAD)
        total_enemy_cnt = len(sec.enemy_squad)
        alive_mates = [m for m in state.squad[:5] if m.status != HealthStatus.DEAD]

        st.code(build_tactical_aa(state), language="text")

        eff_observe = p.stats.get(StatType.OBSERVE, 0) + (2 if p.focused_observe else 0)
        obs_label = f"実効観察 {eff_observe}" + ("（👁集中観察中 +2）" if p.focused_observe else "")

        lines: list[str] = []
        if sec.enemy_squad:
            lines.append(
                f"**【目の前の敵分隊・第{sec.enemy_wave}波（稼働 {alive_enemy_cnt}/{total_enemy_cnt}名｜あなたの{obs_label}）】**"
            )
            for e in sec.enemy_squad:
                if e.status == HealthStatus.DEAD:
                    lines.append(f"・~~{e.label}（{e.weapon}）~~：撃破済（{e.injury_detail}）")
                else:
                    telegraph = format_enemy_telegraph(e, eff_observe)
                    lines.append(
                        f"・**{e.label}**（`{e.position}／{e.weapon}`｜`練度{e.skill}・{e.status.value}`）：{telegraph}"
                    )

        lines.append(f"**【自軍分隊・第2小隊第2分隊（主人公＋稼働 {len(alive_mates)}/{len(state.squad[:5])}名）】**")
        for m in alive_mates:
            lines.append(f"・**{m.name}**（`{m.position}`｜`練度{m.skill}・{m.status.value}`）：{m.current_action}")
        st.markdown("  \n".join(lines))


def _render_active_order_and_transition_alerts(state: GameState) -> None:
    """翌朝移行時の通知および現在発令中の上官命令を表示する"""
    transition_events = st.session_state.pop("night_transition_events", [])
    if transition_events:
        msg = " / ".join(format_event(ev) for ev in transition_events)
        st.info(f"🌅 **夜明けの開戦**：{msg}")

    order = state.active_order
    if order.order_type != OrderType.NONE:
        st.warning(f"📯 **上官命令（{order.issuer_name}）**：{order.description}")


def _execute_battle_action(state: GameState, action_text: str) -> None:
    """戦闘アクションを実行し、描写生成・ログ追記・保存・再描画を行う"""
    cleaned = action_text.strip()
    if not cleaned:
        st.warning("次の合の行動を入力してください。")
        return

    turn_result = step_battle_turn(state, cleaned)
    narrative = generate_turn_narrative(state, turn_result)
    summary = format_turn_summary(turn_result)

    entry = f"{narrative}\n\n{summary}" if summary else narrative
    st.session_state.battle_logs.append(entry)
    save_game(state, st.session_state.battle_logs)
    st.rerun()


def _render_action_controls(state: GameState) -> None:
    """行動入力フォームと戦場応急処置ボタンを描画する"""
    p = state.player

    with st.form("battle_action_form", clear_on_submit=True):
        action_input = st.text_area(
            "次の合の行動",
        )
        col_sub, col_aid = st.columns([3, 1])
        submitted = col_sub.form_submit_button("⚔️ 行動を実行する", type="primary", use_container_width=True)

        bandages = p.items.get("包帯", 0)
        can_aid = bandages > 0 and (p.status != HealthStatus.HEALTHY or p.off_balance)
        aid_clicked = col_aid.form_submit_button(
            f"🩹 応急処置（残{bandages}）",
            disabled=not can_aid,
            use_container_width=True,
        )

    if submitted:
        _execute_battle_action(state, action_input)
    elif aid_clicked:
        evs = use_field_first_aid(state)
        ev_text = "\n".join(f"- {format_event(e)}" for e in evs)
        st.session_state.battle_logs.append(f"#### 🩹 戦場応急処置\n{ev_text}")
        save_game(state, st.session_state.battle_logs)
        st.rerun()


def _render_recent_battle_logs() -> None:
    """スクロール可能な戦況記録エリアを描画する"""
    st.divider()
    st.markdown("#### 📜 戦況記録（スクロールで過去の推移を確認）")
    with st.container(height=450, border=True):
        for entry in reversed(st.session_state.battle_logs[-30:]):
            with st.container(border=True):
                st.markdown(entry)


def render_battle_view(state: GameState) -> None:
    """戦闘フェーズ画面を描画するオーケストレーター"""
    _render_battle_header_and_metrics(state)
    _render_tactical_board(state)
    _render_active_order_and_transition_alerts(state)
    _render_action_controls(state)
    _render_recent_battle_logs()
