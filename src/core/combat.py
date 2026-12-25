from core.config import BATTLE_CFG, RANK_SPECS, get_next_rank_requirement
from core.dice import DiceRoller, evaluate_sub_action, split_and_assess_actions
from core.enums import EquipSlot, GamePhase, HealthStatus, NpcRole, OrderType, OutcomeType, StatType
from core.generator import generate_enemy_squad, generate_squad, update_battlefield_sector, update_squad_quotes_and_wear
from core.models import DomainEvent, EnemySoldier, GameState, Player, RollBreakdown, SquadMember, SubActionPlan, TurnResult

INJURY_PARTS = ["左肩", "右前腕", "太腿", "脇腹", "額", "左膝"]

def grant_exp(player: Player, stat: StatType, amount: int, events: list[DomainEvent]) -> None:
    if amount <= 0:
        return
    cur_stat = player.stats.get(stat, 0)
    if cur_stat >= BATTLE_CFG.stat_cap:
        return

    cur = player.exp.get(stat, 0) + amount
    while cur >= 100 and player.stats.get(stat, 0) < BATTLE_CFG.stat_cap:
        cur -= 100
        player.stats[stat] = player.stats.get(stat, 0) + 1
        events.append(DomainEvent("STAT_LEVEL_UP", {"stat": stat.value, "value": player.stats[stat]}))
    player.exp[stat] = 0 if player.stats.get(stat, 0) >= BATTLE_CFG.stat_cap else cur

def apply_equipment_wear(
    player: Player,
    slot: EquipSlot,
    wear_delta: int,
    events: list[DomainEvent],
) -> None:
    eq = player.equipment.get(slot)
    if eq is None or eq.broken:
        return
    eq.wear = min(100, eq.wear + wear_delta)
    if eq.wear >= 100:
        eq.broken = True
        events.append(DomainEvent("EQUIPMENT_BROKEN", {"slot": slot.value, "name": eq.name}))

def apply_squad_casualties(
    roller: DiceRoller,
    squad: list[SquadMember],
    hits: int,
    events: list[DomainEvent],
) -> None:
    alive = [m for m in squad if m.status != HealthStatus.DEAD]
    if not alive or hits <= 0:
        return
    targets = roller._rng.sample(alive, k=min(hits, len(alive)))
    for m in targets:
        part = roller._rng.choice(INJURY_PARTS)
        if m.status == HealthStatus.HEAVY_INJURY or roller.randint(1, 10) <= 3:
            m.status = HealthStatus.DEAD
            m.injury_detail = f"致命傷（{part}）"
            events.append(DomainEvent("SQUAD_MEMBER_KILLED", {"name": m.name, "part": part}))
        elif m.status == HealthStatus.LIGHT_INJURY:
            m.status = HealthStatus.HEAVY_INJURY
            m.injury_detail = f"重傷・{part}"
            events.append(DomainEvent("SQUAD_MEMBER_INJURED", {"name": m.name, "status": m.status.value, "part": part}))
        else:
            m.status = HealthStatus.LIGHT_INJURY
            m.injury_detail = f"軽傷・{part}"
            events.append(DomainEvent("SQUAD_MEMBER_INJURED", {"name": m.name, "status": m.status.value, "part": part}))

def apply_enemy_casualties(
    roller: DiceRoller,
    enemy_squad: list[EnemySoldier],
    hits: int,
    events: list[DomainEvent],
    killer_name: str = "主人公",
) -> None:
    alive = [e for e in enemy_squad if e.status != HealthStatus.DEAD]
    if not alive or hits <= 0:
        return

    for _ in range(min(hits, len(alive))):
        front = [e for e in alive if "前列" in e.position]
        target = front[0] if front else alive[0]
        part = roller._rng.choice(INJURY_PARTS)

        if target.status == HealthStatus.HEAVY_INJURY or roller.randint(1, 10) <= 5:
            target.status = HealthStatus.DEAD
            target.injury_detail = f"致命傷（{part}貫通）"
            alive.remove(target)
            events.append(
                DomainEvent(
                    "ENEMY_KILLED",
                    {"name": target.label, "weapon": target.weapon, "part": part, "killer": killer_name},
                )
            )
        elif target.status == HealthStatus.LIGHT_INJURY:
            target.status = HealthStatus.HEAVY_INJURY
            target.injury_detail = f"重傷・{part}"
            events.append(
                DomainEvent(
                    "ENEMY_INJURED",
                    {"name": target.label, "status": target.status.value, "part": part, "killer": killer_name},
                )
            )
        else:
            target.status = HealthStatus.LIGHT_INJURY
            target.injury_detail = f"軽傷・{part}"
            events.append(
                DomainEvent(
                    "ENEMY_INJURED",
                    {"name": target.label, "status": target.status.value, "part": part, "killer": killer_name},
                )
            )

def _inflict_direct_player_wound(
    roller: DiceRoller,
    player: Player,
    events: list[DomainEvent],
    reason: str = "",
) -> None:
    part = roller._rng.choice(INJURY_PARTS)
    if player.status == HealthStatus.HEALTHY:
        player.status = HealthStatus.LIGHT_INJURY
        events.append(DomainEvent("PLAYER_INJURED", {"status": player.status.value, "part": part, "reason": reason}))
    elif player.status == HealthStatus.LIGHT_INJURY:
        player.status = HealthStatus.HEAVY_INJURY
        events.append(DomainEvent("PLAYER_INJURED", {"status": player.status.value, "part": part, "reason": reason}))
    else:
        player.status = HealthStatus.DEAD
        events.append(DomainEvent("PLAYER_KILLED", {"part": part}))

def resolve_player_hit_check(
    roller: DiceRoller,
    player: Player,
    outcome: OutcomeType,
    events: list[DomainEvent],
) -> None:
    if outcome == OutcomeType.CRITICAL_SUCCESS:
        if player.off_balance:
            player.off_balance = False
            events.append(DomainEvent("STANCE_RECOVERED", {}))
        if roller.d100() <= 4:
            _inflict_direct_player_wound(roller, player, events, reason="不意の流れ矢")
        return

    if outcome == OutcomeType.SUCCESS_WITH_FRICTION:
        if player.off_balance:
            player.off_balance = False
            events.append(DomainEvent("STANCE_RECOVERED", {}))
        roll = roller.d100()
        if roll <= 10:
            _inflict_direct_player_wound(roller, player, events, reason="相打ちの死角攻撃")
        elif roll <= 28:
            player.off_balance = True
            events.append(DomainEvent("STANCE_BROKEN", {}))
        return

    if outcome == OutcomeType.STALEMATE:
        roll = roller.d100()
        if roll <= 8:
            _inflict_direct_player_wound(roller, player, events, reason="膠着中の不意の突き")
        elif roll <= 33 and not player.off_balance:
            player.off_balance = True
            events.append(DomainEvent("STANCE_BROKEN", {}))
        return

    if player.off_balance:
        if roller.d100() <= 60:
            player.off_balance = False
            _inflict_direct_player_wound(roller, player, events, reason="体勢崩れへの追撃")
        else:
            events.append(DomainEvent("NARROW_ESCAPE", {}))
    else:
        roll = roller.d100()
        if roll <= 18:
            _inflict_direct_player_wound(roller, player, events, reason="防御をすり抜けた不意の一撃")
        elif roll <= 83:
            player.off_balance = True
            events.append(DomainEvent("STANCE_BROKEN", {}))
        else:
            events.append(DomainEvent("NARROW_ESCAPE", {}))

def get_comrade_assist_bonus(state: GameState) -> int:
    comrade = next((n for n in state.npcs if n.role == NpcRole.COMRADE and n.status != HealthStatus.DEAD), None)
    if comrade and comrade.trust >= 25:
        return 1
    return 0

def apply_merit_theft_if_any(
    roller: DiceRoller,
    state: GameState,
    raw_merit: int,
    events: list[DomainEvent],
) -> int:
    if raw_merit <= 0 or state.player.rank >= 4:
        return raw_merit
    noble = next(
        (n for n in state.npcs if n.role == NpcRole.NOBLE_OFFICER and n.status != HealthStatus.DEAD),
        None,
    )
    if noble is None:
        return raw_merit

    theft_chance = max(5, noble.greed - max(0, noble.trust))
    if roller.d100() <= theft_chance:
        stolen = max(1, raw_merit // 2)
        events.append(
            DomainEvent(
                "MERIT_STOLEN",
                {"officer": noble.name, "stolen": stolen, "kept": raw_merit - stolen},
            )
        )
        return raw_merit - stolen
    return raw_merit

def roll_next_turn_order(roller: DiceRoller, state: GameState, events: list[DomainEvent]) -> None:
    p = state.player
    noble = next((n for n in state.npcs if n.role == NpcRole.NOBLE_OFFICER), None)
    sergeant = next((n for n in state.npcs if n.role == NpcRole.SERGEANT), None)

    state.active_order.order_type = OrderType.NONE
    state.active_order.issuer_name = ""
    state.active_order.description = ""
    state.active_order.dc_penalty = 0

    roll = roller.d100()
    if p.rank <= 2 and roll <= 22 and noble:
        state.active_order.order_type = OrderType.RECKLESS_CHARGE
        state.active_order.issuer_name = noble.name
        state.active_order.description = "「平民兵ども、足を止めるな！盾を捨ててでも前の敵列へ突っ込め！」（攻撃・突破の目標DC+2）"
        state.active_order.dc_penalty = 2
        events.append(DomainEvent("ORDER_ISSUED", {"officer": noble.name, "order": state.active_order.order_type.value}))
    elif roll <= 38 and sergeant:
        state.active_order.order_type = OrderType.HOLD_THE_LINE
        state.active_order.issuer_name = sergeant.name
        state.active_order.description = "「隊列を乱すな！次のターンは一歩も引かず盾壁を固めろ！」（目標DC+1）"
        state.active_order.dc_penalty = 1
        events.append(DomainEvent("ORDER_ISSUED", {"officer": sergeant.name, "order": state.active_order.order_type.value}))

def check_and_apply_promotion(state: GameState, events: list[DomainEvent]) -> None:
    p = state.player
    while True:
        req = get_next_rank_requirement(p.rank)
        if req is None:
            break
        if p.merit < req.min_merit:
            break
        if p.literacy < req.min_literacy:
            events.append(
                DomainEvent(
                    "PROMOTION_BLOCKED_LITERACY",
                    {"next_rank": req.name, "req_lit": req.min_literacy, "cur_lit": p.literacy},
                )
            )
            break
        stat_ok = all(p.stats.get(st, 0) >= val for st, val in req.min_stats.items())
        if not stat_ok:
            events.append(DomainEvent("PROMOTION_BLOCKED_STATS", {"next_rank": req.name}))
            break
        p.rank = req.rank
        events.append(DomainEvent("PROMOTED", {"rank_name": req.name}))

def _rebalance_frontline_formations(state: GameState, events: list[DomainEvent]) -> None:
    """最前列に空白（戦死・重傷離脱）ができた場合、第2列の兵が自動で前進して穴を埋める"""
    sec = state.campaign.sector

    def _is_second_row(pos: str) -> bool:
        return any(k in pos for k in ["第2列", "後", "二列", "支援", "監督"])

    # --- 1. 自軍分隊の繰り上がり（主人公は常に「最前列・正面」を保持） ---
    alive_mates = [m for m in state.squad[:5] if m.status != HealthStatus.DEAD]
    # 自軍最前列の必要スロット（「左隣」と「右隣」）
    needed_ally_slots = ["最前列・左隣", "最前列・右隣"]
    filled_ally_slots: set[str] = set()

    for m in alive_mates:
        if not _is_second_row(m.position):
            if "左" in m.position:
                filled_ally_slots.add("最前列・左隣")
            elif "右" in m.position:
                filled_ally_slots.add("最前列・右隣")

    missing_ally_slots = [s for s in needed_ally_slots if s not in filled_ally_slots]
    if missing_ally_slots:
        # 第2列の兵から健康な者を優先して繰り上げ
        candidates = [m for m in alive_mates if _is_second_row(m.position)]
        candidates.sort(key=lambda x: (x.status != HealthStatus.HEALTHY, -x.skill))
        for slot, m in zip(missing_ally_slots, candidates):
            m.position = slot
            events.append(DomainEvent("ALLY_STEPPED_UP", {"name": m.name, "position": slot}))

    # --- 2. 敵分隊の繰り上がり（最前列の「左・正面・右」の3枠を埋める） ---
    alive_enemies = [e for e in sec.enemy_squad if e.status != HealthStatus.DEAD]
    needed_enemy_slots = ["正面最前列", "前列・左寄り", "前列・右寄り"]
    filled_enemy_slots: set[str] = set()

    for e in alive_enemies:
        if not _is_second_row(e.position):
            if "左" in e.position:
                filled_enemy_slots.add("前列・左寄り")
            elif "右" in e.position:
                filled_enemy_slots.add("前列・右寄り")
            else:
                filled_enemy_slots.add("正面最前列")

    missing_enemy_slots = [s for s in needed_enemy_slots if s not in filled_enemy_slots]
    if missing_enemy_slots:
        enemy_candidates = [e for e in alive_enemies if _is_second_row(e.position)]
        enemy_candidates.sort(key=lambda x: (x.status != HealthStatus.HEALTHY, x.skill))
        for slot, e in zip(missing_enemy_slots, enemy_candidates):
            e.position = slot
            events.append(DomainEvent("ENEMY_STEPPED_UP", {"label": e.label, "position": slot}))


def step_battle_turn(
    state: GameState,
    action_text: str,
    roller: DiceRoller | None = None,
) -> TurnResult:
    rng = roller or DiceRoller()
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    active_order = state.active_order
    comrade_bonus = get_comrade_assist_bonus(state)
    if comrade_bonus > 0:
        events.append(DomainEvent("COMRADE_ASSIST", {"bonus": comrade_bonus}))

    plans = split_and_assess_actions(state, action_text)
    sub_rolls: list[RollBreakdown] = []
    turn_tags: list[str] = []
    combo_bonus = 0  # 前段サブアクション成功時の流れボーナス（+2）

    for idx, plan in enumerate(plans):
        order_pen = active_order.dc_penalty if idx == 0 else 0
        effective_plan = SubActionPlan(
            raw_text=plan.raw_text,
            stat_used=plan.stat_used,
            tactic_tag=plan.tactic_tag,
            tactic_bonus=plan.tactic_bonus + combo_bonus,
            squad_bonus=plan.squad_bonus,
            partner_name=plan.partner_name,
            partner_note=(
                f"{plan.partner_note} / 前段成功の流れ(+{combo_bonus})"
                if combo_bonus > 0 and plan.partner_note
                else (f"前段成功の流れ(+{combo_bonus})" if combo_bonus > 0 else plan.partner_note)
            ),
            enemy_dc_mod=plan.enemy_dc_mod,
            enemy_note=plan.enemy_note,
        )

        rb = evaluate_sub_action(rng, state, effective_plan, order_pen)
        sub_rolls.append(rb)

        if rb.success:
            combo_bonus = 2

            # 戦死した仲間の武具・物資回収ギミック
            is_scavenge = (
                plan.tactic_tag == "装備回収"
                or any(k in plan.raw_text for k in ["拾う", "回収", "盾を拾", "槍を拾", "遺品"])
            )
            has_dead_mate = any(m.status == HealthStatus.DEAD for m in state.squad)
            if is_scavenge and has_dead_mate:
                reclaimed = False
                for slot, eq in p.equipment.items():
                    if eq.broken or eq.wear >= 60:
                        eq.broken = False
                        eq.wear = 45
                        events.append(
                            DomainEvent(
                                "EQUIPMENT_RECLAIMED",
                                {"slot": slot.value, "name": eq.name},
                            )
                        )
                        reclaimed = True
                        break
                if not reclaimed:
                    p.items["包帯"] = p.items.get("包帯", 0) + 1
                    events.append(DomainEvent("SUPPLY_RECLAIMED", {"item": "包帯"}))
        else:
            combo_bonus = 0

        if rb.anti_tactic_pen > 0:
            events.append(
                DomainEvent(
                    "ANTI_TACTIC_TRIGGERED",
                    {"tag": rb.tactic_tag, "pen": rb.anti_tactic_pen},
                )
            )
        if plan.tactic_tag != "通常戦列維持":
            turn_tags.append(plan.tactic_tag)

    for tag in set(turn_tags):
        c.used_tactics.append(tag)
        if len(c.used_tactics) > 6:
            c.used_tactics.pop(0)

    killer_name = p.name
    for plan, rb in reversed(list(zip(plans, sub_rolls))):
        if rb.success and plan.stat_used in (StatType.SPEAR, StatType.TACTICS, StatType.COMMAND):
            if plan.partner_name and plan.stat_used in (StatType.COMMAND, StatType.TACTICS):
                killer_name = f"指示を受けた{plan.partner_name}ら"
            else:
                killer_name = p.name
            break

    success_count = sum(1 for r in sub_rolls if r.success)
    friction_count = sum(1 for r in sub_rolls if r.friction)
    total_subs = len(sub_rolls)

    war_cap = RANK_SPECS[p.rank].war_cap
    raw_merit = 0
    local_impact = 0.0

    for rb in sub_rolls:
        grant_exp(p, rb.stat_used, 6 if rb.success else 3, events)

    if success_count == total_subs and friction_count == 0:
        outcome = OutcomeType.CRITICAL_SUCCESS
        raw_merit = rng.randint(3, 5)
        local_impact = min(war_cap, round(rng.uniform(0.6, max(0.8, war_cap)), 1))
        c.morale = min(100, c.morale + 3)
        p.fatigue = min(100, p.fatigue + rng.randint(5, 8))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(4, 8), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(5, 10), events)
        apply_enemy_casualties(rng, c.sector.enemy_squad, 2, events, killer_name=killer_name)

    elif success_count > 0:
        outcome = OutcomeType.SUCCESS_WITH_FRICTION
        raw_merit = rng.randint(2, 3)
        local_impact = min(war_cap, round(rng.uniform(0.3, max(0.5, war_cap * 0.7)), 1))
        c.morale = max(0, min(100, c.morale + (1 if success_count == total_subs else -1)))
        p.fatigue = min(100, p.fatigue + rng.randint(7, 11))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(8, 14), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(10, 18), events)
        apply_enemy_casualties(rng, c.sector.enemy_squad, 1, events, killer_name=killer_name)
        if rng.d100() <= 45:
            apply_squad_casualties(rng, state.squad, 1, events)

    elif friction_count == 0:
        outcome = OutcomeType.STALEMATE
        c.morale = max(0, c.morale - 2)
        p.fatigue = min(100, p.fatigue + rng.randint(6, 10))
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(6, 12), events)

    else:
        outcome = OutcomeType.FAILURE_WITH_FRICTION
        grant_exp(p, StatType.ENDURANCE, 4, events)
        local_impact = -0.4
        c.morale = max(0, c.morale - 4)
        p.fatigue = min(100, p.fatigue + rng.randint(9, 14))
        apply_equipment_wear(p, EquipSlot.MAIN_WEAPON, rng.randint(10, 16), events)
        apply_equipment_wear(p, EquipSlot.SHIELD, rng.randint(14, 24), events)
        if rng.d100() <= 65:
            apply_squad_casualties(rng, state.squad, 1, events)

    if active_order.order_type != OrderType.NONE:
        if success_count > 0:
            raw_merit += 2
            events.append(DomainEvent("ORDER_FULFILLED", {"officer": active_order.issuer_name}))
        else:
            c.morale = max(0, c.morale - 3)
            events.append(DomainEvent("ORDER_FAILED", {"officer": active_order.issuer_name}))

    merit_gain = apply_merit_theft_if_any(rng, state, raw_merit, events)
    p.merit += merit_gain

    resolve_player_hit_check(rng, p, outcome, events)

    macro_raw = rng.d50()
    macro_pen = c.sector.defense_penalty + c.enemy_defense_mod
    macro_total = macro_raw + macro_pen

    if macro_total >= 39:
        macro_delta = round(rng.uniform(3.2, 4.2), 1)
        macro_code = "MACRO_BREAKTHROUGH"
    elif macro_total >= 26:
        macro_delta = round(rng.uniform(1.2, 2.6), 1)
        macro_code = "MACRO_ADVANCE"
    elif macro_total >= 14:
        macro_delta = round(rng.uniform(-2.4, -1.0), 1)
        macro_code = "MACRO_PUSHED_BACK"
    else:
        macro_delta = round(rng.uniform(-3.8, -2.8), 1)
        macro_code = "MACRO_COLLAPSE"
        c.morale = max(0, c.morale - 4)

    total_delta = round(local_impact + macro_delta, 1)
    c.ally_gauge = max(0.0, min(100.0, round(c.ally_gauge + total_delta, 1)))

    wave_notes = update_battlefield_sector(c.sector, c.ally_gauge, macro_code, c.campaign_index, rng=rng._rng)
    for note in wave_notes:
        events.append(DomainEvent("ENEMY_WAVE_SHIFT", {"note": note}))
    update_squad_quotes_and_wear(state.squad, c.ally_gauge, c.morale, rng=rng._rng)
    _rebalance_frontline_formations(state, events)

    is_nightfall = (
        c.turn % BATTLE_CFG.turns_per_day == 0
        and 0.0 < c.ally_gauge < 100.0
        and p.status != HealthStatus.DEAD
    )
    if is_nightfall:
        c.phase = GamePhase.NIGHT_CAMP
        c.sector.engagement_range = "夜営対峙（約80m・篝火を挟んだ監視距離）"
        c.sector.frontline_note = "日没の角笛とともに両軍は一時戦線を下げた。後方から輜重隊と補充兵が到着している。"
        c.sector.enemy_immediate_move = "敵前衛も盾を並べて夜営に入り、時折牽制の矢と斥候の気配だけが闇に漂っている。"
        events.append(DomainEvent("NIGHTFALL_REACHED", {"day": c.day}))

        # 1. 破損した武具の官給品支給（夜営時の輜重隊補給）
        for slot, eq in p.equipment.items():
            if eq.broken:
                eq.broken = False
                eq.wear = 65
                events.append(DomainEvent("NIGHT_EQUIPMENT_ISSUED", {"slot": slot.value, "name": eq.name}))

        # 2. 戦死した分隊員の補充（戦況が極端に悪くなければ後方予備兵が合流）
        alive_squad = [m for m in state.squad if m.status != HealthStatus.DEAD]
        missing = BATTLE_CFG.squad_size - len(alive_squad)
        if missing > 0 and c.ally_gauge >= 25.0:
            # 優勢なら全欠員、劣勢（40%未満）なら最大1名まで補充
            supply_cap = missing if c.ally_gauge >= 40.0 else 1
            existing_names = {m.name for m in alive_squad}
            replacements = [
                m for m in generate_squad(supply_cap + 3, rng=rng._rng)
                if m.name not in existing_names
            ][:supply_cap]
            if replacements:
                state.squad = alive_squad + replacements
                events.append(DomainEvent("NIGHT_SQUAD_REPLACED", {"count": len(replacements)}))
        # 3. 敵分隊の夜間再編・補充（敵の優勢度に応じて欠員を穴埋め）
        alive_enemies = [e for e in c.sector.enemy_squad if e.status != HealthStatus.DEAD]
        enemy_missing = 5 - len(alive_enemies)
        if enemy_missing > 0 and c.ally_gauge < 85.0:
            # 自軍優勢(60%超)なら敵の補充は最大1名、それ以外なら全欠員を補充
            enemy_supply_cap = 1 if c.ally_gauge > 60.0 else enemy_missing
            fresh_enemies = generate_enemy_squad(
                wave=c.sector.enemy_wave,
                campaign_index=c.campaign_index,
                rng=rng._rng,
            )
            # 既存ラベルと被らないように連番を振り直して補充
            next_idx = len(c.sector.enemy_squad) + 1
            added_enemies = []
            for fe in fresh_enemies[:enemy_supply_cap]:
                base_name = "".join(ch for ch in fe.label if not ch.isdigit())
                fe.label = f"{base_name}{next_idx}"
                next_idx += 1
                added_enemies.append(fe)

            c.sector.enemy_squad = alive_enemies + added_enemies
            if added_enemies:
                events.append(DomainEvent("NIGHT_ENEMY_REINFORCED", {"count": len(added_enemies)}))


    check_and_apply_promotion(state, events)

    if p.status != HealthStatus.DEAD and 0.0 < c.ally_gauge < 100.0:
        roll_next_turn_order(rng, state, events)

    result = TurnResult(
        turn_number=c.turn,
        day_number=c.day,
        action_text=action_text,
        sub_rolls=sub_rolls,
        outcome=outcome,
        merit_gained=merit_gain,
        local_war_impact=local_impact,
        macro_roll=macro_raw,
        macro_penalty=macro_pen,
        macro_delta=macro_delta,
        macro_code=macro_code,
        new_ally_gauge=c.ally_gauge,
        new_morale=c.morale,
        events=events,
    )
    c.turn += 1
    return result

def use_field_first_aid(state: GameState) -> list[DomainEvent]:
    p = state.player
    events: list[DomainEvent] = []

    if p.items.get("包帯", 0) <= 0:
        events.append(DomainEvent("FIRST_AID_NO_ITEM", {}))
        return events
    if p.status == HealthStatus.HEALTHY and not p.off_balance:
        events.append(DomainEvent("FIRST_AID_NOT_NEEDED", {}))
        return events
    
    p.items["包帯"] -= 1
    p.off_balance = False

    if p.status == HealthStatus.HEAVY_INJURY:
        p.status = HealthStatus.LIGHT_INJURY
    elif p.status == HealthStatus.LIGHT_INJURY:
        p.status = HealthStatus.HEALTHY

    p.fatigue = min(100, p.fatigue + 4)
    events.append(DomainEvent("FIRST_AID_USED", {"status": p.status.value, "left": p.items["包帯"]}))
    return events


def perform_night_action(state: GameState, action: str) -> list[DomainEvent]:
    """夜営フェーズ中の行動（1晩に1回実行可能）"""
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    if action == "rest":
        p.fatigue = max(0, p.fatigue - 25)
        p.off_balance = False
        events.append(DomainEvent("NIGHT_REST", {"fatigue": p.fatigue}))
    elif action == "treat":
        # 包帯があれば傷を1段階回復、なければ疲労軽減のみ
        if p.items.get("包帯", 0) > 0 and p.status != HealthStatus.HEALTHY:
            return use_field_first_aid(state)
        p.fatigue = max(0, p.fatigue - 15)
        events.append(DomainEvent("NIGHT_REST", {"fatigue": p.fatigue}))
    elif action == "watch":
        grant_exp(p, StatType.OBSERVE, 20, events)
        c.morale = min(100, c.morale + 3)
        events.append(DomainEvent("NIGHT_WATCH", {"morale": c.morale}))
    elif action == "retreat":
        # 戦線からの撤退（戦役敗北扱いで幕間へ移行、ただし生存して帰還）
        c.phase = GamePhase.INTERMISSION
        c.morale = max(0, c.morale - 15)
        events.append(DomainEvent("TACTICAL_RETREAT", {"day": c.day}))

    return events

def advance_to_next_day(state: GameState) -> list[DomainEvent]:
    """夜営を終えて食糧を消費し、翌朝の戦闘フェーズへ移行する（ここで日が跨ぐ）"""
    p = state.player
    c = state.campaign
    events: list[DomainEvent] = []

    c.day += 1
    if p.items.get("食糧(日分)", 0) >= 1.0:
        p.items["食糧(日分)"] = round(p.items["食糧(日分)"] - 1.0, 1)
        events.append(DomainEvent("DAY_PASSED_FED", {"day": c.day, "food": p.items["食糧(日分)"]}))
    else:
        c.morale = max(0, c.morale - 10)
        p.fatigue = min(100, p.fatigue + 10)
        events.append(DomainEvent("DAY_PASSED_STARVING", {"day": c.day, "morale": c.morale}))

    c.phase = GamePhase.BATTLE
    c.sector.engagement_range = "至近距離（槍先1.5m・穂先が交錯する間合い）"
    c.sector.frontline_note = f"第{c.day}日の夜明けとともに、再び開戦の角笛が鳴り響いた！"
    return events
