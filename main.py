import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

import streamlit as st
from core.enums import GamePhase
from ui.web_app import (
    init_session,
    render_battle_view,
    render_intermission_view,
    render_sidebar,
)

st.set_page_config(
    page_title="成り上がり戦場シミュレーション",
    page_icon="⚔",
    layout="wide",
)


def main() -> None:
    init_session()
    state = st.session_state.state

    render_sidebar(state)

    if state.campaign.phase == GamePhase.COMPLETED:
        st.balloons()
        st.success(f"👑【全戦役制覇】{state.player.name}は一介の農民兵から成り上がり、歴史にその名を刻んだ！")
    elif state.campaign.phase == GamePhase.INTERMISSION:
        render_intermission_view(state)
    else:
        render_battle_view(state)

    st.divider()
    with st.expander("📜 戦歴・行動ログ（最新10件）", expanded=True):
        for entry in reversed(st.session_state.logs[-10:]):
            st.write(entry)


if __name__ == "__main__":
    main()
