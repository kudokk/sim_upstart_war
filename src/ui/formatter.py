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

_COMBAT_EVENT_TEMPLATES: dict[str, str] = {
    "STAT_LEVEL_UP": "【成長】『{stat}』が **{value}** に上昇した！",
    "EQUIPMENT_BROKEN": "【装備損壊】{slot}『{name}』が激しい衝撃で破損した！",
    "STANCE_BROKEN": "【体勢崩れ】敵の圧力に足元が滑り、体勢を崩した！（次ターンの判定に -4 ペナルティ／さらに追撃を受けると負傷の危険）",
    "STANCE_RECOVERED": "【体勢立て直し】踏みとどまって盾と足場を構え直し、体勢を立て直した！",
    "NARROW_ESCAPE": "【危機一髪】体勢を崩しながらも紙一重で刃をやり過ごし、直撃を免れた！",
    "PLAYER_KILLED": "【戦死】{part}に致命傷を受け、戦場の泥に倒れた……。",
    "SQUAD_MEMBER_INJURED": "【分隊被害】隊員 **{name}** が{part}に一撃を受け、『{status}』となった。",
    "SQUAD_MEMBER_KILLED": "【分隊戦死】隊員 **{name}** が{part}に致命傷を負い、戦死した……。",
    "ENEMY_WAVE_SHIFT": "【敵陣形変化】{note}",
    "COMRADE_ASSIST": "【戦友援護】戦友が背中を庇い、連携を補った。",
    "MERIT_STOLEN": "【武功横領】上官 **{officer}** が報告を書き換え、武功 {stolen} を己の手柄にした（獲得武功：{kept}）。",
    "ORDER_ISSUED": "【上官命令】**{officer}** から『{order}』が下達された！",
    "ORDER_FULFILLED": "【命令達成】**{officer}** の命令を果たし、追加武功 +2 を得た。",
    "ORDER_FAILED": "【命令不履行】**{officer}** の命令を果たせず、部隊士気が低下した。",
    "ANTI_TACTIC_TRIGGERED": "【敵の戦術対策】敵が『{tag}』を警戒しており、目標DCが +{pen} された！",
    "EQUIPMENT_RECLAIMED": "【戦場回収】倒れた戦友の遺品から使える{slot}を拾い上げ、装備を立て直した（{name}・損耗45%）！",
    "SUPPLY_RECLAIMED": "【戦場回収】倒れた戦友の腰袋から予備の『{item}』を回収した！",
    "ALLY_STEPPED_UP": "【戦列補充】前衛の穴を埋めるため、第2列の{name}が「{position}」へ一歩踏み出した！",
    "ENEMY_STEPPED_UP": "【敵陣再編】倒れた前衛を踏み越え、敵の{label}が「{position}」へ前進して盾を構えた！",
    "OBSERVE_FOCUS_GAINED": "【観察集中】呼吸を整えて敵の肩と足元の動きを見極めた（次の1合、観察眼 +2）！",
    "ENEMY_OFF_BALANCE": "【体勢崩れ】こちらの応手によって『{label}』が大きく体勢を崩した（次の1合、目標DC -3）！",
}

_CAMP_AND_NIGHT_EVENT_TEMPLATES: dict[str, str] = {
    "DAY_PASSED_FED": "【日没・第{day}日へ】野営で食糧を1日分消費した（残り食糧：{food}日分）。",
    "DAY_PASSED_STARVING": "【日没・飢餓】食糧が尽きており、飢えと寒さで士気が低下した（現在士気：{morale}）。",
    "PROMOTED": "【昇進】武功と実力が認められ、**{rank_name}** へ昇進した！",
    "PROMOTION_BLOCKED_LITERACY": "【昇進見送り】{next_rank} への昇進条件を満たしているが、識字率が不足している（必要:{req_lit} / 現在:{cur_lit}）。",
    "PROMOTION_BLOCKED_STATS": "【昇進見送り】{next_rank} への昇進に必要な能力値がまだ不足している。",
    "FIRST_AID_NO_ITEM": "【応急処置失敗】包帯を持っていない。",
    "FIRST_AID_NOT_NEEDED": "【応急処置不要】現在、負傷も体勢崩れもない。",
    "FIRST_AID_USED": "【応急処置】包帯を使って傷を手当てし、体勢を整えた（現在状態：{status} / 残り包帯：{left}）。",
    "CAMP_REST_TRAIN": "【休養と訓練】十分に身体を休めつつ基礎訓練を行い、槍術・盾術・持久力の経験値を得た（現在疲労：{fatigue}/100｜部隊士気：{morale}/100）。",
    "CAMP_NO_MONEY": "【資金不足】銅貨が足りない（必要額：銅貨 {cost} 枚）。",
    "CAMP_STUDY": "【識字学習】銅貨 {cost} 枚を払い、従軍書記から読み書きと戦術の初歩を学んだ（識字率：{literacy}/100）。",
    "CAMP_SOCIALIZE": "【陣中交流】銅貨 {cost} 枚で酒を振る舞い、戦友や軍曹との信頼と部隊士気を高めた（部隊士気：{morale}/100）。",
    "CAMP_HEAL_NOT_NEEDED": "【治療不要】現在、治療が必要な傷も体勢の乱れもない。",
    "CAMP_HEALED": "【軍医の治療】銅貨 {cost} 枚を払い、軍医の処置を受けて傷を癒やした（現在状態：{status}）。",
    "ITEM_BOUGHT": "【物資購入】銅貨 {price} 枚で『{item}』を購入した（現在所持数：{count}）。",
    "EQUIPMENT_REPAIRED": "【装備修理】銅貨 {cost} 枚で{slot}『{name}』を鍛え直し、損耗を完全に修復した。",
    "SQUAD_REPLACED": "【分隊補充】後方の補充兵から新たに {count} 名の徴募兵が分隊へ配属された。",
    "CAMPAIGN_PAY_RECEIVED": "【俸給支給】休養期間分の俸給として銅貨 {pay} 枚を受け取った。",
    "NEXT_CAMPAIGN_DEPLOYED": "【次期戦役出陣】部隊を再編し、新たな戦地『**{name}**』へ出陣した！",
    "NIGHTFALL_REACHED": "【日没・第{day}日終了】日が暮れ、両軍は戦線を下げて夜営に入った。",
    "NIGHT_REST": "【夜営休息】焚き火のそばで身体を休め、疲労が回復した（現在疲労：{fatigue}/100）。",
    "NIGHT_WATCH": "【夜間歩哨】闇夜の警戒にあたり、観察の経験値と部隊の安心感を得た（部隊士気：{morale}/100）。",
    "TACTICAL_RETREAT": "【戦線撤退】第{day}日の夜陰に紛れ、部隊をまとめて後方の陣地へ撤退した。",
    "NIGHT_EQUIPMENT_ISSUED": "【夜間補給】輜重隊から破損した{slot}『{name}』の代替品（官給品・損耗65%）が支給された。",
    "NIGHT_SQUAD_REPLACED": "【夜間補充】後方の予備隊から新たに {count} 名の補充兵が分隊へ合流した。",
    "NIGHT_ENEMY_REINFORCED": "【敵軍再編】対岸の帝国軍陣地にも松明の列が近づき、敵前衛に {count} 名の補充兵が送り込まれたようだ。",
}

_ALL_EVENT_TEMPLATES: dict[str, str] = {
    **_COMBAT_EVENT_TEMPLATES,
    **_CAMP_AND_NIGHT_EVENT_TEMPLATES,
}


def _format_dynamic_event(ev: DomainEvent) -> str | None:
    """デフォルト値補完など動的な組み立てが必要なイベントだけを整形する"""
    p = ev.params
    match ev.code:
        case "PLAYER_INJURED":
            reason = f"（{p['reason']}）" if p.get("reason") else ""
            return f"【被弾・負傷】{reason}{p['part']}に一撃を受け、『{p['status']}』を負った！"
        case "ENEMY_KILLED":
            killer = p.get("killer", "主人公")
            return f"【敵兵撃破】{killer}が『{p['name']}（{p['weapon']}）』の{p['part']}を突き通し、確実に仕留めた！"
        case "ENEMY_INJURED":
            killer = p.get("killer", "主人公")
            return f"【敵兵負傷】{killer}が『{p['name']}』の{p['part']}に一撃を入れ、『{p['status']}』を負わせた！"
        case _:
            return None


def format_event(ev: DomainEvent) -> str:
    """ドメインイベントを画面表示用の日本語テキストへ変換する"""
    dynamic_msg = _format_dynamic_event(ev)
    if dynamic_msg is not None:
        return dynamic_msg

    template = _ALL_EVENT_TEMPLATES.get(ev.code)
    if template is not None:
        return template.format(**ev.params)

    return f"【記録】{ev.code}: {ev.params}"

def format_turn_summary(res: TurnResult) -> str:
    macro_labels = {
        "MACRO_BREAKTHROUGH": "戦線突破（味方主力前進）",
        "MACRO_ADVANCE": "戦線押し上げ（優勢）",
        "MACRO_HOLD": "戦線膠着（前線維持）",
        "MACRO_PUSHED_BACK": "戦線後退（押され気味）",
        "MACRO_COLLAPSE": "戦線崩壊の危機（側面圧迫）",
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
