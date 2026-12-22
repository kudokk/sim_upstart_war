from pathlib import Path
import streamlit as st

from ai.action_parser import parse_player_action
from ai.client import get_gemini_client
from ai.narrator import generate_battle_narration
from core.combat import step_battle_turn, use_field_first_aid
from core.config import CAMPAIGNS, RANK_SPECS, SHOP_ITEMS
from core.enums import HealthStatus, OrderType
from core.factories import create_new_game
from core.intermission import (
    action_rest_and_heal,
    action_study_literacy_and_tactics,
    action_train_combat_and_command,
    advance_to_next_campaign,
    buy_shop_item,
    enter_intermission,
    repair_all_equipment,
)
from core.models import DomainEvent, GameState, TurnResult
from core.npc import interact_with_comrade, lobby_noble_officer
from data.storage import load_game, save_game
from ui.formatter import format_event, format_macro_message

def _build_opening_prologue(state: GameState) -> str:
    p = state.player
    c = state.campaign
    sec = c.sector
    rank_name = RANK_SPECS[p.rank].name
    enemy_gauge = round(100.0 - c.ally_gauge, 1)
    mates = "、".join(f"{m.name}（{m.rank_title}）" for m in state.squad) or "なし"

    return (
        f"【序章・戦場ブリーフィング】  \n"
        f"ヴァルハリア王国とガレリア帝国の全面戦争は激化の一途を辿っていた。"
        f"徴兵令によって駆り出された{p.age}歳の元農民『{p.name}』は、十分な訓練も受けぬまま{rank_name}として最前線の槍衾に放り込まれる。  \n  \n"
        f"■ 現在の戦場：{c.name}（第{c.day}日・開戦直前）  \n"
        f"■ 地形・天候：{sec.terrain} ／ {sec.weather}  \n"
        f"■ 初期戦況：ヴァルハリア王国軍 {c.ally_gauge}% ／ ガレリア帝国軍 {enemy_gauge}%  \n"
        f"■ 周辺状況：{sec.left_flank} ｜ {sec.right_flank} ｜ 正面敵：{sec.enemy_unit}  \n"
        f"■ 所属分隊の仲間：{mates}  \n"
        f"中隊長ヴァレンティヌス子爵は平民兵を消耗品として前線へ押し出しており、現場はダリウス軍曹の怒号と新兵たちの荒い息遣いに満ちている。  \n"
        f"まずは同郷の戦友バルドや分隊の仲間と共に初陣を生き残り、武功と識字を積み上げて成り上がれ。"
    )


def init_session() -> None:
    if "state" not in st.session_state:
        st.session_state.state = create_new_game("カイン")
    if "logs" not in st.session_state:
        st.session_state.logs = [
            f"[開始] 徴募兵『{st.session_state.state.player.name}（17歳・元農民・二等槍兵）』の戦場生活が始まった。"
        ]
    if "last_narration" not in st.session_state:
        st.session_state.last_narration = _build_opening_prologue(st.session_state.state)
    if "last_result" not in st.session_state:
        st.session_state.last_result = None

def _append_events(events: list[DomainEvent]) -> None:
    for ev in events:
        st.session_state.logs.append(format_event(ev))

def _find_campaign_index(campaign_name: str) -> int:
    for idx, c in enumerate(CAMPAIGNS):
        if c["name"] == campaign_name:
            return idx
    return 0

def _load_css() -> None:
    css_path = Path(__file__).resolve().parent / "style.css"
    if css_path.exists():
        css_text = css_path.read_text(encoding="utf-8")
        st.html(f"<style>{css_text}</style>")


def render_sidebar(state: GameState) -> None:
    _load_css()
    p = state.player
    rank_info = RANK_SPECS[p.rank]

    with st.sidebar:
        ai_status = "AI有効" if get_gemini_client() is not None else "ローカル"
        st.markdown(f"**兵士台帳**")
        st.markdown(f"**{p.name}**（{p.age}歳） / **{rank_info.name}**")

        # 基本ステータス（2x2高密度グリッド）
        st.markdown(
            f"""
            <div class="status-grid">
                <div>武功: <b>{p.merit}pt</b></div>
                <div>識字: <b>Lv.{p.literacy}</b></div>
                <div>状態: <b>{p.status.value}</b></div>
                <div>所持金: <b>銅貨{p.money_copper}枚</b></div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        st.progress(min(100, p.fatigue) / 100.0, text=f"疲労度 {p.fatigue}/100")

        # 能力値6項目（3x2超コンパクトグリッド）
        stat_cells = "".join(
            f'<div class="stat-cell">{s.value}<br><b>{val}</b> <span class="stat-exp">({p.exp.get(s, 0)}%)</span></div>'
            for s, val in p.stats.items()
        )
        st.markdown(f'<div class="stat-grid">{stat_cells}</div>', unsafe_allow_html=True)

        st.divider()
        with st.expander("上官・戦友・敵将（人間関係）", expanded=True):
            for npc in state.npcs:
                st.markdown(
                    f"- **{npc.name}** [{npc.role.value}] 信頼 `{npc.trust:+d}`"
                    f"<span class='npc-note'>{npc.title}：{npc.note}</span>",
                    unsafe_allow_html=True,
                )

        with st.expander("装備・携行品", expanded=False):
            for slot, eq in p.equipment.items():
                tag = "[破壊]" if eq.broken else f"損耗{eq.wear}%"
                st.markdown(f"- **{slot.value}**: {eq.name} `{tag}`")
            st.markdown("---")
            st.markdown(" / ".join(f"{k}: **{v}**" for k, v in p.items.items()))

        with st.expander(f"直属指揮部隊（上限 {rank_info.squad_max}名）", expanded=False):
            if not state.squad:
                st.caption("直属の部下なし（伍長昇進で開放）")
            else:
                for m in state.squad:
                    st.markdown(f"- {m.name}｜**{m.status.value}**（練度 {m.skill}）")

        squad_label = (
            f"直属指揮部隊（上限 {rank_info.squad_max}名）"
            if p.rank >= 3
            else "所属分隊の仲間（第2小隊・第1分隊）"
        )
        with st.expander(squad_label, expanded=True):
            if not state.squad:
                st.caption("現在同隊の生存兵なし")
            else:
                for m in state.squad:
                    st.markdown(
                        f"- **{m.name}** [{m.rank_title}]｜**{m.status.value}**（練度 {m.skill}）"
                        f"<span class='npc-note'>{m.trait}</span>",
                        unsafe_allow_html=True,
                    )

        st.divider()
        c_save, c_load = st.columns(2)
        if c_save.button("セーブ", use_container_width=True):
            save_game(state)
            st.toast("save_data.json に保存しました")
        if c_load.button("ロード", use_container_width=True):
            if Path("save_data.json").exists():
                st.session_state.state = load_game()
                st.session_state.logs.append("[システム] セーブデータを読み込みました。")
                st.rerun()
            else:
                st.warning("セーブデータがありません。")

        with st.expander("新規ゲームからやり直す", expanded=False):
            new_name = st.text_input("主人公名", value="カイン")
            if st.button("新規開始（二等槍兵・武功0）", type="secondary", use_container_width=True):
                new_state = create_new_game(new_name.strip() or "カイン")
                st.session_state.state = new_state
                st.session_state.logs = [f"[開始] 徴募兵『{new_state.player.name}』の新たな戦場生活が始まった。"]
                st.session_state.last_narration = _build_opening_prologue(new_state)
                st.session_state.last_result = None
                st.rerun()

def render_battle_view(state: GameState) -> None:
    c = state.campaign

    if state.player.status == HealthStatus.DEAD:
        st.error(
            f"【戦死】{state.player.name}は戦場に散った……。最終階級：{RANK_SPECS[state.player.rank].name}（累計武功 {state.player.merit}pt）"
        )
        return
    if c.ally_gauge <= 0.0:
        st.error("🏳【敗北・総崩れ】味方戦線が崩壊し、自軍は敗走した……。")
        return
    if c.ally_gauge >= 100.0:
        _append_events(enter_intermission(state))
        st.rerun()

    st.header(c.name)
    st.caption(f"戦役 第{c.day}日 ／ 第{c.turn}ターン")

    # 周辺戦況・環境パネル
    sec = c.sector
    st.markdown(
        f"""
        <div class="status-grid">
            <div><b>地形</b>: {sec.terrain}</div>
            <div><b>天候</b>: {sec.weather}</div>
            <div><b>{sec.left_flank}</b></div>
            <div><b>{sec.right_flank}</b></div>
            <div style="grid-column: span 2;"><b>正面敵部隊</b>: {sec.enemy_unit} ／ <i>{sec.frontline_note}</i></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    # 上官からの強制命令（無茶命令）バナー表示
    if state.active_order.order_type != OrderType.NONE:
        st.warning(
            f"📜 **【{state.active_order.order_type.value}】** 発令者：{state.active_order.issuer_name}  \n  \n"
            f"{state.active_order.description}"
        )

    enemy_gauge = round(100.0 - c.ally_gauge, 1)
    g_col1, g_col2 = st.columns([3, 1])
    with g_col1:
        st.write(
            f"**優勢ゲージ**：🟦 ヴァルハリア王国軍 **{c.ally_gauge}%** vs 🟥 ガレリア帝国軍 **{enemy_gauge}%**"
        )
        st.progress(c.ally_gauge / 100.0)
    with g_col2:
        st.write(f"(戦況寄与上限 +{RANK_SPECS[state.player.rank].war_cap}%)")

    if st.session_state.last_narration:
        st.subheader("📖 戦場描写")
        st.info(st.session_state.last_narration)

    if st.session_state.last_result is not None:
        res: TurnResult = st.session_state.last_result
        d = res.roll
        macro_msg = format_macro_message(res.macro_code, res.macro_delta)
        with st.expander(f"🎲 第{res.turn_number}ターン 厳格判定ログ（{res.outcome.value}）", expanded=True):
            st.write(
                f"**ダイス内訳**：1d50[`{d.raw}`] + {res.stat_used.value}[`{d.stat}`] + 分隊[`{d.squad}`] "
                f"+ 状況/援護[`{d.tactic}`] + 疲労[`{d.fatigue}`] + 負傷[`{d.injury}`] + 盾[`{d.shield}`] "
                f"= **達成値 `{d.total}`**（目標値 `{d.target_dc}`）"
            )
            st.write(f"**戦況変動**：局地寄与 `{res.local_war_impact:+}%` ／ マクロ戦況 `{macro_msg}`")
            for ev in res.events:
                st.write(f"- {format_event(ev)}")

    st.divider()
    st.subheader("行動・号令の宣言")
    with st.form("battle_action_form", clear_on_submit=True, border=False):
        action_text = st.text_area(
            "戦場での具体的な行動や、直属分隊（現在の指揮範囲内）への号令を入力してください",
        )
        col_btn1, col_btn2 = st.columns([3, 1])
        submitted = col_btn1.form_submit_button("⚔ 行動を実行してターン進行", type="primary", use_container_width=True)
        first_aid = col_btn2.form_submit_button("🩹 戦場応急処置", use_container_width=True)

        if first_aid:
            _append_events(use_field_first_aid(state))
            st.rerun()

        if submitted and action_text.strip():
            with st.spinner("厳格戦術査定 ＆ 戦場乱数処理中..."):
                parsed = parse_player_action(state, action_text.strip())
                st.session_state.logs.append(f"🔍 {parsed.reasoning}")

                result = step_battle_turn(
                    state=state,
                    action_text=action_text.strip(),
                    stat_key=parsed.stat_key,
                    target_dc=parsed.target_dc,
                    tactic_bonus=parsed.tactic_bonus,
                )
                narration = generate_battle_narration(state, result)

                st.session_state.last_result = result
                st.session_state.last_narration = narration
                st.session_state.logs.append(
                    f"[第{result.turn_number}T] {result.outcome.value}（武功+{result.merit_gained}pt / 自軍{result.new_ally_gauge}%）"
                )
            st.rerun()


def render_intermission_view(state: GameState) -> None:
    c = state.campaign
    camp_idx = _find_campaign_index(c.name)

    if c.day <= 0:
        _append_events(advance_to_next_campaign(state, camp_idx + 1))
        st.session_state.last_narration = ""
        st.session_state.last_result = None
        st.rerun()

    st.header(f"戦間期・王国軍野営地（次の進軍まで残り {c.day}日）")
    st.write("戦役勝利後の休養・再編期間です。武功が基準に達していても、**識字レベルや能力条件**を満たさないと昇進できません。")

    st.subheader("日数を消費する行動（1日経過）")
    b1, b2, b3, b4 = st.columns(4)
    if b1.button("徹底休養・治療  \n(疲労回復・傷治癒)", use_container_width=True):
        _append_events(action_rest_and_heal(state))
        st.rerun()
    if b2.button("識字・軍略学習  \n(昇進条件・知略強化)", use_container_width=True):
        _append_events(action_study_literacy_and_tactics(state))
        st.rerun()
    if b3.button("個人鍛錬  \n(白兵・耐久強化)", use_container_width=True):
        _append_events(action_train_combat_and_command(state, "combat"))
        st.rerun()
    if b4.button("分隊連携訓練  \n(指揮・部下練度強化)", use_container_width=True):
        _append_events(action_train_combat_and_command(state, "command"))
        st.rerun()

    st.subheader("野営地での交流・政治工作（1日経過）")
    n1, n2 = st.columns(2)
    if n1.button("戦友と焚き火で語らう  \n(信頼度+15 / 疲労-15 / 交渉経験)", use_container_width=True):
        _append_events(interact_with_comrade(state))
        st.rerun()
    if n2.button("貴族上官へ具申・付け届け  \n(銅貨3枚消費 / 信頼度UP / 横取り対策)", use_container_width=True):
        _append_events(lobby_noble_officer(state))
        st.rerun()

    st.divider()
    st.subheader("従軍鍛冶屋・商人（日数消費なし）")
    if st.button("損傷した全装備を鍛冶屋で一括修繕する"):
        _append_events(repair_all_equipment(state))
        st.rerun()

    shop_cols = st.columns(2)
    for idx, item in enumerate(SHOP_ITEMS):
        with shop_cols[idx % 2]:
            label = f"[購入] {item['name']}（銅貨 {item['price']}枚） - {item['desc']}"
            if st.button(label, key=f"shop_{item['id']}", use_container_width=True):
                _append_events(buy_shop_item(state, item["id"]))
                st.rerun()

    st.divider()
    if st.button("戦間期を切り上げて次の戦役へ進軍する", type="primary", use_container_width=True):
        state.campaign.day = 0
        st.rerun()
