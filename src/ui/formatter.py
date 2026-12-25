from core.models import DomainEvent, RollBreakdown, TurnResult

def format_sub_roll(index: int, rb: RollBreakdown) -> str:
    res_label = "成功" if rb.success else "失敗"
    fric_label = "（摩擦・消耗あり）" if rb.friction else ""
    extra = " ｜ ".join(x for x in [rb.partner_note, rb.enemy_note] if x)
    extra_str = f" / {extra}" if extra else ""
    return (
        f"- **行動{index} [{rb.sub_action} / {rb.stat_used.value}]**（戦術:{rb.tactic_tag}）："
        f"`1d20[{rb.raw}] + 能力[{rb.stat}] + 協力[{rb.squad}] + 工夫[{rb.tactic}] "
        f"+ 士気[{rb.morale_mod}] + 疲労[{rb.fatigue}] + 傷/体勢[{rb.injury}] + 盾[{rb.shield}]` "
        f"= **{rb.total}** vs 目標DC **{rb.target_dc}**（対策補正 `-{rb.anti_tactic_pen}`）"
        f" → **{res_label}{fric_label}**{extra_str}"
    )

def format_event(ev: DomainEvent) -> str:
    p = ev.params
    match ev.code:
        case "STAT_LEVEL_UP":
            return f"【成長】『{p['stat']}』が **{p['value']}** に上昇した！"
        case "EQUIPMENT_BROKEN":
            return f"【装備損壊】{p['slot']}『{p['name']}』が激しい衝撃で破損した！"
        case "STANCE_BROKEN":
            return "【体勢崩れ】敵の圧力に足元が滑り、体勢を崩した！（次ターンの判定に -4 ペナルティ／さらに追撃を受けると負傷の危険）"
        case "STANCE_RECOVERED":
            return "【体勢立て直し】踏みとどまって盾と足場を構え直し、体勢を立て直した！"
        case "NARROW_ESCAPE":
            return "【危機一髪】体勢を崩しながらも紙一重で刃をやり過ごし、直撃を免れた！"
        case "PLAYER_INJURED":
            reason = f"（{p['reason']}）" if p.get("reason") else ""
            return f"【被弾・負傷】{reason}{p['part']}に一撃を受け、『{p['status']}』を負った！"
        case "PLAYER_KILLED":
            return f"【戦死】{p['part']}に致命傷を受け、戦場の泥に倒れた……。"
        case "SQUAD_MEMBER_INJURED":
            return f"【分隊被害】隊員 **{p['name']}** が{p['part']}に一撃を受け、『{p['status']}』となった。"
        case "SQUAD_MEMBER_KILLED":
            return f"【分隊戦死】隊員 **{p['name']}** が{p['part']}に致命傷を負い、戦死した……。"
        case "ENEMY_KILLED":
            killer = p.get("killer", "主人公")
            return f"【敵兵撃破】{killer}が『{p['name']}（{p['weapon']}）』の{p['part']}を突き通し、確実に仕留めた！"
        case "ENEMY_INJURED":
            killer = p.get("killer", "主人公")
            return f"【敵兵負傷】{killer}が『{p['name']}』の{p['part']}に一撃を入れ、『{p['status']}』を負わせた！"
        case "ENEMY_WAVE_SHIFT":
            return f"【敵陣形変化】{p['note']}"
        case "COMRADE_ASSIST":
            return "【戦友援護】戦友が背中を庇い、連携を補った。"
        case "MERIT_STOLEN":
            return f"【武功横領】上官 **{p['officer']}** が報告を書き換え、武功 {p['stolen']} を己の手柄にした（獲得武功：{p['kept']}）。"
        case "ORDER_ISSUED":
            return f"【上官命令】**{p['officer']}** から『{p['order']}』が下達された！"
        case "ORDER_FULFILLED":
            return f"【命令達成】**{p['officer']}** の命令を果たし、追加武功 +2 を得た。"
        case "ORDER_FAILED":
            return f"【命令不履行】**{p['officer']}** の命令を果たせず、部隊士気が低下した。"
        case "ANTI_TACTIC_TRIGGERED":
            return f"【敵の戦術対策】敵が『{p['tag']}』を警戒しており、目標DCが +{p['pen']} された！"
        case "DAY_PASSED_FED":
            return f"【日没・第{p['day']}日へ】野営で食糧を1日分消費した（残り食糧：{p['food']}日分）。"
        case "DAY_PASSED_STARVING":
            return f"【日没・飢餓】食糧が尽きており、飢えと寒さで士気が低下した（現在士気：{p['morale']}）。"
        case "PROMOTED":
            return f"【昇進】武功と実力が認められ、**{p['rank_name']}** へ昇進した！"
        case "PROMOTION_BLOCKED_LITERACY":
            return f"【昇進見送り】{p['next_rank']} への昇進条件を満たしているが、識字率が不足している（必要:{p['req_lit']} / 現在:{p['cur_lit']}）。"
        case "PROMOTION_BLOCKED_STATS":
            return f"【昇進見送り】{p['next_rank']} への昇進に必要な能力値がまだ不足している。"
        case "FIRST_AID_NO_ITEM":
            return "【応急処置失敗】包帯を持っていない。"
        case "FIRST_AID_NOT_NEEDED":
            return "【応急処置不要】現在、負傷も体勢崩れもない。"
        case "FIRST_AID_USED":
            return f"【応急処置】包帯を使って傷を手当てし、体勢を整えた（現在状態：{p['status']} / 残り包帯：{p['left']}）。"
        case "CAMP_REST_TRAIN":
            return f"【休養と訓練】十分に身体を休めつつ基礎訓練を行い、槍術・盾術・持久力の経験値を得た（現在疲労：{p['fatigue']}/100｜部隊士気：{p['morale']}/100）。"
        case "CAMP_NO_MONEY":
            return f"【資金不足】銅貨が足りない（必要額：銅貨 {p['cost']} 枚）。"
        case "CAMP_STUDY":
            return f"【識字学習】銅貨 {p['cost']} 枚を払い、従軍書記から読み書きと戦術の初歩を学んだ（識字率：{p['literacy']}/100）。"
        case "CAMP_SOCIALIZE":
            return f"【陣中交流】銅貨 {p['cost']} 枚で酒を振る舞い、戦友や軍曹との信頼と部隊士気を高めた（部隊士気：{p['morale']}/100）。"
        case "CAMP_HEAL_NOT_NEEDED":
            return "【治療不要】現在、治療が必要な傷も体勢の乱れもない。"
        case "CAMP_HEALED":
            return f"【軍医の治療】銅貨 {p['cost']} 枚を払い、軍医の処置を受けて傷を癒やした（現在状態：{p['status']}）。"
        case "ITEM_BOUGHT":
            return f"【物資購入】銅貨 {p['price']} 枚で『{p['item']}』を購入した（現在所持数：{p['count']}）。"
        case "EQUIPMENT_REPAIRED":
            return f"【装備修理】銅貨 {p['cost']} 枚で{p['slot']}『{p['name']}』を鍛え直し、損耗を完全に修復した。"
        case "SQUAD_REPLACED":
            return f"【分隊補充】後方の補充兵から新たに {p['count']} 名の徴募兵が分隊へ配属された。"
        case "CAMPAIGN_PAY_RECEIVED":
            return f"【俸給支給】休養期間分の俸給として銅貨 {p['pay']} 枚を受け取った。"
        case "NEXT_CAMPAIGN_DEPLOYED":
            return f"【次期戦役出陣】部隊を再編し、新たな戦地『**{p['name']}**』へ出陣した！"
        case "NIGHTFALL_REACHED":
            return f"【日没・第{p['day']}日終了】日が暮れ、両軍は戦線を下げて夜営に入った。"
        case "NIGHT_REST":
            return f"【夜営休息】焚き火のそばで身体を休め、疲労が回復した（現在疲労：{p['fatigue']}/100）。"
        case "NIGHT_WATCH":
            return f"【夜間歩哨】闇夜の警戒にあたり、観察の経験値と部隊の安心感を得た（部隊士気：{p['morale']}/100）。"
        case "TACTICAL_RETREAT":
            return f"【戦線撤退】第{p['day']}日の夜陰に紛れ、部隊をまとめて後方の陣地へ撤退した。"
        case "NIGHT_EQUIPMENT_ISSUED":
            return f"【夜間補給】輜重隊から破損した{p['slot']}『{p['name']}』の代替品（官給品・損耗65%）が支給された。"
        case "NIGHT_SQUAD_REPLACED":
            return f"【夜間補充】後方の予備隊から新たに {p['count']} 名の補充兵が分隊へ合流した。"
        case "NIGHT_ENEMY_REINFORCED":
            return f"【敵軍再編】対岸の帝国軍陣地にも松明の列が近づき、敵前衛に {p['count']} 名の補充兵が送り込まれたようだ。"
        case "EQUIPMENT_RECLAIMED":
            return f"【戦場回収】倒れた戦友の遺品から使える{p['slot']}を拾い上げ、装備を立て直した（{p['name']}・損耗45%）！"
        case "SUPPLY_RECLAIMED":
            return f"【戦場回収】倒れた戦友の腰袋から予備の『{p['item']}』を回収した！"
        case "ALLY_STEPPED_UP":
            return f"【戦列補充】前衛の穴を埋めるため、第2列の{p['name']}が「{p['position']}」へ一歩踏み出した！"
        case "ENEMY_STEPPED_UP":
            return f"【敵陣再編】倒れた前衛を踏み越え、敵の{p['label']}が「{p['position']}」へ前進して盾を構えた！"
        case _:
            return f"【記録】{ev.code}: {p}"

def format_turn_summary(res: TurnResult) -> str:
    macro_labels = {
        "MACRO_BREAKTHROUGH": "味方主力が敵戦線を押し込み始めた（全体戦況有利）",
        "MACRO_ADVANCE": "味方前線がじわりと押し返した",
        "MACRO_PUSHED_BACK": "敵の圧力に押され、戦線がわずかに後退した",
        "MACRO_COLLAPSE": "隣接部隊が崩れ始め、戦線全体が押し込まれた",
    }
    macro_desc = macro_labels.get(res.macro_code, res.macro_code)
    lines = [
        f"### 第{res.day_number}日・第{res.turn_number}ターン結果：**{res.outcome.value}**",
        f"- **実行行動**：{res.action_text}",
    ]
    for idx, rb in enumerate(res.sub_rolls, start=1):
        lines.append(format_sub_roll(idx, rb))
    lines.extend([
        f"- **獲得武功**：`+{res.merit_gained}` ｜ **局地寄与**：`{res.local_war_impact:+.1f}%`",
        f"- **全体戦況判定（マクロ）**：`1d50[{res.macro_roll}] + 戦場補正[{res.macro_penalty}]` → **{macro_desc}**（`{res.macro_delta:+.1f}%`）",
        f"- **現在戦況ゲージ**：**{res.new_ally_gauge}%**（士気：**{res.new_morale}/100**）",
    ])
    if res.events:
        lines.append("#### 発生イベント")
        for ev in res.events:
            lines.append(f"- {format_event(ev)}")
    return "\n".join(lines)
