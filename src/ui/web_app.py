from pathlib import Path
import sys
import unicodedata

SRC_DIR = Path(__file__).resolve().parents[1]
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

import streamlit as st
from ai.narrator import generate_initial_scene, generate_turn_narrative
from core.combat import advance_to_next_day, perform_night_action, step_battle_turn, use_field_first_aid
from core.config import BATTLE_CFG, INITIAL_CAMPAIGN, INITIAL_PLAYER, RANK_SPECS, SHOP_ITEMS, get_next_rank_requirement
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, StatType
from core.generator import generate_battlefield, generate_squad
from core.intermission import (
    buy_shop_item,
    deploy_next_campaign,
    perform_camp_activity,
    recruit_squad_replacements,
    repair_equipment,
    treat_injury_in_camp,
)
from core.models import ActiveOrder, BattlefieldSector, Campaign, Equipment, GameState, Npc, Player
from data.storage import DEFAULT_SAVE_PATH, load_game, save_game
from ui.formatter import format_event, format_turn_summary

def build_initial_npcs() -> list[Npc]:
    return [
        Npc("noble_1", "ヴァレン卿", "第3中隊長・貴族子弟", NpcRole.NOBLE_OFFICER, trust=10, greed=45, note="手柄を焦る名門貴族の三男"),
        Npc("sergeant_1", "バルド軍曹", "古参下士官", NpcRole.SERGEANT, trust=20, greed=15, note="叩き上げの古参兵。無謀な突撃を嫌う"),
        Npc("comrade_1", "トマス", "同郷の二等槍兵", NpcRole.COMRADE, trust=45, greed=10, note="隣村出身の戦友"),
        Npc("qm_1", "ゴルド", "輜重係・主計兵", NpcRole.QUARTERMASTER, trust=15, greed=40, note="物資を握る抜け目ない男"),
    ]

def create_new_game() -> tuple[GameState, list[str]]:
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

def init_session() -> None:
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
            lines = []
            for st_type in StatType:
                val = p.stats.get(st_type, 0)
                exp = p.exp.get(st_type, 0)
                lines.append(f"- **{st_type.value}**: `{val}`（EXP {exp}/100）")
            st.markdown("\n".join(lines))

        with st.expander("🛡 装備・所持品", expanded=True):
            lines = []
            for slot, eq in p.equipment.items():
                br = "【破損】" if eq.broken else f"損耗 {eq.wear}%"
                lines.append(f"- {slot.value}: **{eq.name}**（{br}）")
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
            lines = []
            for n in state.npcs:
                lines.append(f"- **{n.name}**（{n.title}）：信頼 `{n.trust}`")
            st.markdown("\n".join(lines))

        st.divider()
        col_s1, col_s2 = st.columns(2)
        if col_s1.button("💾 保存", use_container_width=True):
            save_game(state, st.session_state.battle_logs)
            st.toast("戦況を保存しました。")
        if col_s2.button("🔄 最初から", use_container_width=True):
            new_s, new_l = create_new_game()
            st.session_state.game_state = new_s
            st.session_state.battle_logs = new_l
            save_game(new_s, new_l)
            st.rerun()


def _pad_visual(text: str, width: int) -> str:
    """全角(2幅)・半角(1幅)を考慮して指定幅で切り詰め＆スペース埋めを行う"""
    cur = 0
    out: list[str] = []
    for ch in text:
        w = 2 if unicodedata.east_asian_width(ch) in ("F", "W", "A") else 1
        if cur + w > width:
            break
        out.append(ch)
        cur += w
    return "".join(out) + (" " * (width - cur))


def build_tactical_aa(state: GameState) -> str:
    sec = state.campaign.sector
    p = state.player

    def get_lane(pos_str: str) -> str:
        # 1. 第2列・後衛の判定を最優先にする（「右斜め後ろ」などが前衛に行かないようにする）
        if any(k in pos_str for k in ["第2列", "後", "二列", "支援", "監督"]):
            return "B"
        if any(k in pos_str for k in ["左", "西"]):
            return "L"
        if any(k in pos_str for k in ["右", "東"]):
            return "R"
        return "C"

    # 敵分隊の配置（生存者のみ）
    e_lanes: dict[str, list[str]] = {"L": [], "C": [], "R": [], "B": []}
    for e in sec.enemy_squad:
        if e.status != HealthStatus.DEAD:
            inj = "(傷)" if e.status != HealthStatus.HEALTHY else ""
            e_lanes[get_lane(e.position)].append(f"{e.label}{inj}")

    # 自軍分隊の配置（主人公＋生存分隊員）
    a_lanes: dict[str, list[str]] = {"L": [], "C": [], "R": [], "B": []}
    p_inj = "(重)" if p.status == HealthStatus.HEAVY_INJURY else ("(軽)" if p.status == HealthStatus.LIGHT_INJURY else "")
    a_lanes["C"].append(f"★{p.name}{p_inj}")
    for m in state.squad[:5]:
        if m.status != HealthStatus.DEAD:
            inj = "(重)" if m.status == HealthStatus.HEAVY_INJURY else ("(軽)" if m.status == HealthStatus.LIGHT_INJURY else "")
            a_lanes[get_lane(m.position)].append(f"{m.name}{inj}")

    def fmt_cell(items: list[str], width: int) -> str:
        raw = " / ".join(items) if items else "（空白）"
        return _pad_visual(raw, width)

    aa_lines = [
        f"================== 戦場陣形図（{sec.engagement_range}） ==================",
        f"【敵・第2列】 {fmt_cell(e_lanes['B'], 64)}",
        f"【敵・最前列】 [左] {fmt_cell(e_lanes['L'], 16)} | [正面] {fmt_cell(e_lanes['C'], 18)} | [右] {fmt_cell(e_lanes['R'], 16)}",
        "  -------------------------- ⚔ 交戦ライン ⚔ --------------------------",
        f"【味方最前列】 [左] {fmt_cell(a_lanes['L'], 16)} | [正面] {fmt_cell(a_lanes['C'], 18)} | [右] {fmt_cell(a_lanes['R'], 16)}",
        f"【味方第2列】 {fmt_cell(a_lanes['B'], 64)}",
        "========================================================================",
    ]
    return "\n".join(aa_lines)


def render_battle_view(state: GameState) -> None:
    c = state.campaign
    sec = c.sector
    enemy_gauge = round(100.0 - c.ally_gauge, 1)
    stance_tag = " ｜ ⚠️ **体勢崩れ（判定-4）**" if state.player.off_balance else ""

    st.markdown(
        f"### {c.name}  \n"
        f"**第{c.day}日・{c.turn}T** ｜ 士気 **{c.morale}/100** ｜ "
        f"🟦 王国軍 **{c.ally_gauge}%**（残約{sec.ally_total_alive:,}/{sec.ally_total_initial:,}名） vs "
        f"🟥 帝国軍 **{enemy_gauge}%**（残約{sec.enemy_total_alive:,}/{sec.enemy_total_initial:,}名）"
        f"{stance_tag}"
    )
    st.progress(c.ally_gauge / 100.0)

    st.markdown(
        f"""
        <div class="status-grid">
            <div><b>地形</b>: {sec.terrain}（防衛補正 {sec.defense_penalty}）</div>
            <div><b>天候</b>: {sec.weather}</div>
            <div><b>{sec.left_flank}</b></div>
            <div><b>{sec.right_flank}</b></div>
            <div style="grid-column: span 2;"><b>正面敵軍団</b>: {sec.enemy_unit} ／ <i>{sec.frontline_note}</i></div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(border=True):
        alive_enemy_cnt = sum(1 for e in sec.enemy_squad if e.status != HealthStatus.DEAD)
        total_enemy_cnt = len(sec.enemy_squad)
        alive_mates = [m for m in state.squad[:5] if m.status != HealthStatus.DEAD]

        # 1. AAで位置関係を視覚表示
        st.code(build_tactical_aa(state), language="text")

        # 2. 各兵士の武器・練度・行動予告の詳細リスト
        lines = []
        if sec.enemy_squad:
            lines.append(f"**【目の前の敵分隊・第{sec.enemy_wave}波（稼働 {alive_enemy_cnt}/{total_enemy_cnt}名）】**")
            for e in sec.enemy_squad:
                if e.status == HealthStatus.DEAD:
                    lines.append(f"・~~{e.label}（{e.weapon}）~~：撃破済（{e.injury_detail}）")
                else:
                    lines.append(
                        f"・**{e.label}**（`{e.weapon}`｜`練度{e.skill}・{e.status.value}`）：{e.next_move}"
                    )
        lines.append(f"**【自軍分隊・第2小隊第1分隊（主人公＋稼働 {len(alive_mates)}/{len(state.squad[:5])}名）】**")
        for m in alive_mates:
            lines.append(f"・**{m.name}**（`練度{m.skill}・{m.status.value}`）：{m.current_action}")
        st.markdown("  \n".join(lines))

    if state.active_order.order_type != OrderType.NONE:
        st.warning(f"**【上官命令：{state.active_order.issuer_name}】** {state.active_order.description}")

    with st.container(height=500, border=True):
        for entry in reversed(st.session_state.battle_logs[-12:]):
            st.markdown(entry)
            st.divider()

    st.divider()

    col_act, col_aid = st.columns([4, 1])
    with col_aid:
        st.write("")
        st.write("")
        if st.button("🩹 応急処置\n(包帯消費)", use_container_width=True):
            aid_evs = use_field_first_aid(state)
            aid_log = "\n".join(f"- {format_event(e)}" for e in aid_evs)
            st.session_state.battle_logs.append(f"#### 戦場応急処置\n{aid_log}")
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col_act:
        with st.form("battle_action_form", clear_on_submit=True):
            action_text = st.text_area("次の行動を入力（自由記述）")
            submitted = st.form_submit_button("⚔ 行動を実行する", type="primary", use_container_width=True)

    if submitted:
        chosen = action_text.strip() or "大盾を構え、分隊と息を合わせて戦列を維持する"
        res = step_battle_turn(state, chosen)
        narrative = generate_turn_narrative(state, res)
        summary = format_turn_summary(res)
        st.session_state.battle_logs.append(f"{narrative}\n\n---\n{summary}")

        if state.player.status == HealthStatus.DEAD:
            c.phase = GamePhase.GAME_OVER
        elif c.ally_gauge >= 100.0:
            c.phase = GamePhase.INTERMISSION
        elif c.ally_gauge <= 0.0:
            c.phase = GamePhase.GAME_OVER

        save_game(state, st.session_state.battle_logs)
        st.rerun()

def render_intermission_view(state: GameState) -> None:
    c = state.campaign
    p = state.player
    if c.ally_gauge >= 100.0:
        st.success(f"🎉 **{c.name} に勝利！** 部隊は後方陣地へ帰還し、次の戦役までの休養期間（{BATTLE_CFG.intermission_days}日分）に入った。")
    else:
        st.warning(f"🏳 **{c.name} から戦線撤退。** 部隊は損害を抱えつつ後方陣地へ後退し、再編と休養期間（{BATTLE_CFG.intermission_days}日分）に入った。")

    for entry in st.session_state.battle_logs[-3:]:
        with st.container(border=True):
            st.markdown(entry)

    st.subheader("🏕 陣中行動・補給")
    col1, col2, col3, col4 = st.columns(4)

    with col1:
        if st.button("休養と訓練", use_container_width=True):
            evs = perform_camp_activity(state, "rest_train")
            st.session_state.battle_logs.append("#### 陣中行動：休養と訓練\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col2:
        if st.button("従軍書記に読み書きを習う\n(銅貨15枚)", use_container_width=True):
            evs = perform_camp_activity(state, "study")
            st.session_state.battle_logs.append("#### 陣中行動：識字学習\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col3:
        if st.button("酒場で軍曹・戦友と語らう\n(銅貨10枚)", use_container_width=True):
            evs = perform_camp_activity(state, "socialize")
            st.session_state.battle_logs.append("#### 陣中行動：陣中交流\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col4:
        if st.button("軍医の治療を受ける\n(銅貨20枚)", use_container_width=True):
            evs = treat_injury_in_camp(state)
            st.session_state.battle_logs.append("#### 陣中行動：軍医の治療\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    st.divider()
    col_shop, col_rep = st.columns(2)

    with col_shop:
        st.markdown("#### 輜重隊・物資購入")
        for item_name, price in SHOP_ITEMS.items():
            if st.button(f"{item_name} を購入（銅貨 {price} 枚）", key=f"buy_{item_name}", use_container_width=True):
                evs = buy_shop_item(state, item_name)
                st.session_state.battle_logs.append("#### 物資購入\n" + "\n".join(f"- {format_event(e)}" for e in evs))
                save_game(state, st.session_state.battle_logs)
                st.rerun()

    with col_rep:
        st.markdown("#### 鍛冶屋・装備修理＆補充")
        for slot, eq in p.equipment.items():
            if eq.wear > 0 or eq.broken:
                cost = max(5, eq.wear // 4)
                if st.button(f"{eq.name} を修理（損耗{eq.wear}% → 0%｜銅貨 {cost} 枚）", key=f"rep_{slot.value}", use_container_width=True):
                    evs = repair_equipment(state, slot)
                    st.session_state.battle_logs.append("#### 装備修理\n" + "\n".join(f"- {format_event(e)}" for e in evs))
                    save_game(state, st.session_state.battle_logs)
                    st.rerun()

        missing_cnt = sum(1 for m in state.squad if m.status == HealthStatus.DEAD)
        if missing_cnt > 0:
            if st.button(f"欠員補充を要請する（戦死 {missing_cnt} 名分）", use_container_width=True):
                evs = recruit_squad_replacements(state)
                st.session_state.battle_logs.append("#### 分隊補充\n" + "\n".join(f"- {format_event(e)}" for e in evs))
                save_game(state, st.session_state.battle_logs)
                st.rerun()

    st.divider()
    if st.button("🚩 次の戦役へ出陣する", type="primary", use_container_width=True):
        evs = deploy_next_campaign(state)
        intro = generate_initial_scene(state)
        ev_str = "\n".join(f"- {format_event(e)}" for e in evs)
        st.session_state.battle_logs.append(f"#### 次期戦役へ出陣\n{ev_str}\n\n{intro}")
        save_game(state, st.session_state.battle_logs)
        st.rerun()

def render_gameover_view(state: GameState) -> None:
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
        new_s, new_l = create_new_game()
        st.session_state.game_state = new_s
        st.session_state.battle_logs = new_l
        save_game(new_s, new_l)
        st.rerun()


def render_night_camp_view(state: GameState) -> None:
    c = state.campaign
    p = state.player
    st.info(f"🌙 **第{c.day}日・日没（夜営フェーズ）** — 両軍は一時戦線を下げ、篝火を挟んで対峙している。")

    with st.container(height=420, border=True):
        for entry in reversed(st.session_state.battle_logs[-12:]):
            st.markdown(entry)
            st.divider()

    acted = st.session_state.get("night_acted", False)
    st.subheader("🔥 夜営の過ごし方（1晩1回まで行動可能）")
    col1, col2, col3 = st.columns(3)

    with col1:
        if st.button("💤 焚き火で休息する\n(疲労-25・体勢回復)", disabled=acted, use_container_width=True):
            evs = perform_night_action(state, "rest")
            st.session_state.night_acted = True
            st.session_state.battle_logs.append("#### 夜営行動：休息\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col2:
        if st.button("👁 夜間歩哨に立つ\n(観察EXP+20・士気+3)", disabled=acted, use_container_width=True):
            evs = perform_night_action(state, "watch")
            st.session_state.night_acted = True
            st.session_state.battle_logs.append("#### 夜営行動：夜間歩哨\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col3:
        can_aid = (not acted) and p.items.get("包帯", 0) > 0 and (p.status != HealthStatus.HEALTHY or p.off_balance)
        if st.button("🩹 包帯で傷を手当てする\n(包帯1消費)", disabled=not can_aid, use_container_width=True):
            evs = use_field_first_aid(state)
            st.session_state.night_acted = True
            st.session_state.battle_logs.append("#### 夜営行動：応急処置\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    st.divider()
    col_next, col_retreat = st.columns([3, 1])

    with col_next:
        if st.button(f"🌅 翌朝の戦列へつく（第{c.day + 1}日へ・食糧1日分消費）", type="primary", use_container_width=True):
            evs = advance_to_next_day(state)
            st.session_state.night_acted = False
            st.session_state.battle_logs.append(f"#### 第{c.day}日 夜明け\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()

    with col_retreat:
        if st.button("🏳 夜陰に乗じて撤退する\n(戦線離脱・幕間へ)", use_container_width=True):
            evs = perform_night_action(state, "retreat")
            st.session_state.night_acted = False
            st.session_state.battle_logs.append("#### 戦線撤退\n" + "\n".join(f"- {format_event(e)}" for e in evs))
            save_game(state, st.session_state.battle_logs)
            st.rerun()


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
