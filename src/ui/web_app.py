from __future__ import annotations

from pathlib import Path
import sys

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import streamlit as st

from core.enums import GamePhase
from core.models import GameState
from ui.battle_view import render_battle_view
from ui.intermission_view import render_intermission_view
from ui.night_camp_view import render_night_camp_view
from ui.session import init_session, render_gameover_view
from ui.sidebar import render_sidebar


def _load_css() -> None:
    css_path = Path(__file__).resolve().parent / "style.css"
    if css_path.exists():
        st.markdown(
            f"<style>{css_path.read_text(encoding='utf-8')}</style>",
            unsafe_allow_html=True,
        )


def main() -> None:
    st.set_page_config(page_title="成り上がり戦記", page_icon="⚔", layout="wide")
    _load_css()
    init_session()
    state: GameState = st.session_state.game_state
    render_sidebar(state)

    if state.campaign.phase == GamePhase.BATTLE:
        render_battle_view(state)
    elif state.campaign.phase == GamePhase.NIGHT_CAMP:
        render_night_camp_view(state)
    elif state.campaign.phase == GamePhase.INTERMISSION:
        render_intermission_view(state)
    else:
        render_gameover_view(state)


if __name__ == "__main__":
    main()
