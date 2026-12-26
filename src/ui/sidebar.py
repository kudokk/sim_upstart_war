from __future__ import annotations

import streamlit as st

from core.config import RANK_SPECS, get_next_rank_requirement
from core.enums import HealthStatus, StatType
from core.models import GameState
from data.storage import save_game
from ui.session import reset_game_session


def render_sidebar(state: GameState) -> None:
    p = state.player
    rank_name = RANK_SPECS[p.rank].name
    next_req = get_next_rank_requirement(p.rank)
    stance_label = "⚠️ 体勢崩れ（判定-4）" if p.off_balance else "体勢安定"

    with st.sidebar:
        st.title("⚔ 成り上がり戦記")
        st.caption(f"{p.name}（{p.age}歳）｜ **{rank_name}**")
        if next_req:
            st.caption(f"次階級 **{next_req.name}**：武功 {p.merit}/{next_req.min_merit}・識字 {p.literacy}/{next_req.min_literacy}")
        st.caption(f"疲労度: {p.fatigue}/100 ｜ 状態: {p.status.value} ｜ {stance_label}")

        with st.expander("📊 能力値・経験値", expanded=True):
            lines = [
                f"- **{st_type.value}**: `{p.stats.get(st_type, 0)}`（EXP {p.exp.get(st_type, 0)}/100）"
                for st_type in StatType
            ]
            st.markdown("\n".join(lines))

        with st.expander("🛡 装備・所持品", expanded=True):
            lines = [
                f"- {slot.value}: **{eq.name}**（{'【破損】' if eq.broken else f'損耗 {eq.wear}%'}）"
                for slot, eq in p.equipment.items()
            ]
            lines.append(f"- 包帯: `{p.items.get('包帯', 0)}` ｜ 食糧: `{p.items.get('食糧(日分)', 0)}`日分")
            st.markdown("\n".join(lines))
            st.write(f"- 所持金: {p.money_copper} 銅貨")

        with st.expander("👥 分隊・戦友（直属5名）", expanded=True):
            alive_cnt = sum(1 for m in state.squad if m.status != HealthStatus.DEAD)
            st.caption(f"自軍分隊 稼働：**{alive_cnt}/{len(state.squad)}名**（＋主人公）")
            lines = []
            for m in state.squad:
                if m.status == HealthStatus.DEAD:
                    lines.append(f"- ~~{m.name}（{m.rank_title}）~~：**戦死**（{m.injury_detail}）")
                else:
                    lines.append(f"- **{m.name}**（{m.rank_title}／練度{m.skill}）：{m.status.value}｜損耗{m.weapon_wear}%  \n")
                    lines.append(f"  - 特性：{m.trait}")
                    lines.append(f"  - `{m.quote}`")
            st.markdown("\n".join(lines))

        with st.expander("🎖 関係人物・上官", expanded=False):
            lines = [f"- **{n.name}**（{n.title}）：信頼 `{n.trust}`" for n in state.npcs]
            st.markdown("\n".join(lines))

        st.divider()
        col_s1, col_s2 = st.columns(2)
        if col_s1.button("💾 保存", use_container_width=True):
            save_game(state, st.session_state.battle_logs)
            st.toast("戦況を保存しました。")
        if col_s2.button("🔄 最初から", use_container_width=True):
            reset_game_session()
            st.rerun()
