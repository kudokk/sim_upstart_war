from core.models import GameState, Equipment
from core.progression import grant_exp, check_and_apply_promotion
from data.master import CAMPAIGNS, CAMPAIGN_REWARD_COPPER, INTERMISSION_DAYS_DEFAULT, SHOP_ITEMS

def enter_intermission(state: GameState, campaign_index: int) -> list[str]:
    """戦役勝利後、戦間期（論功行賞・水筒補給・フェーズ切替）へ移行する"""
    p = state.player
    c = state.campaign
    logs: list[str] = []

    reward = CAMPAIGN_REWARD_COPPER.get(p.rank, 15)
    p.money_copper += reward
    p.items["水筒(%)"] = 100
    c.phase = "intermission"
    c.day = INTERMISSION_DAYS_DEFAULT  # 残り行動日数を保持

    logs.append(f"🏆【戦役勝利】『{c.name}』に勝利した！")
    logs.append(f"💰 戦功報奨金として【銅貨 {reward}枚分】が支給された（所持金：銅貨 {p.money_copper}枚）。")
    logs.append("💧 野営地の水桶で革水筒を満タン（100%）に補給した。")
    check_and_apply_promotion(state, logs)
    logs.append(f"⛺ 次の進軍まで【残り {c.day}日間】の戦間期（休養・整備・訓練期間）に入ります。")
    return logs

def advance_to_next_campaign(state: GameState, next_campaign_index: int) -> list[str]:
    """戦間期を終了し、次の戦役へ進軍する"""
    logs: list[str] = []
    if next_campaign_index >= len(CAMPAIGNS):
        state.campaign.phase = "completed"
        logs.append("👑 全戦役を制覇し、王国軍の勝利とともに戦乱は終結した！")
        return logs

    next_camp = CAMPAIGNS[next_campaign_index]
    state.campaign.name = next_camp["name"]
    state.campaign.day = 1
    state.campaign.turn = 1
    state.campaign.ally_gauge = next_camp["ally_gauge"]
    state.campaign.enemy_defense_mod = next_camp["enemy_defense_mod"]
    state.campaign.phase = "battle"

    # 負傷していた生き残り部下も戦間期を経て戦列復帰
    for m in state.squad:
        if m.status in ("軽傷", "重傷"):
            m.status = "健康"

    logs.append(f"🎺 戦間期が終了！ 次なる戦場『{state.campaign.name}』へ進軍を開始する！")
    return logs

def action_rest_and_heal(state: GameState) -> list[str]:
    """1日を消費して徹底休養・治療を行う"""
    p = state.player
    logs: list[str] = []

    # 薬草酒があれば追加回復
    wine_bonus = 0
    if p.items.get("薬草酒(本)", 0) > 0:
        p.items["薬草酒(本)"] -= 1
        wine_bonus = 20
        logs.append("🍷 薬草酒を服用し、治癒と疲労回復が促進された。")

    old_fatigue = p.fatigue
    p.fatigue = max(0, p.fatigue - (45 + wine_bonus))
    logs.append(f"🛏 野営地で丸一日休養した（疲労度：{old_fatigue} → {p.fatigue}）。")

    if p.status == "重傷":
        p.status = "軽傷"
        logs.append("🩹 救護テントでの治療により、『重傷』から『軽傷』まで回復した。")
    elif p.status == "軽傷":
        p.status = "健康"
        logs.append("✨ 傷口が塞がり、『軽傷』から『健康』へ完全回復した！")

    state.campaign.day -= 1
    return logs

def action_study_literacy_and_tactics(state: GameState) -> list[str]:
    """1日を消費して識字学習（識字0→2）または軍略研究（知略経験値）を行う"""
    p = state.player
    logs: list[str] = []

    if p.literacy < 2:
        p.literacy += 1
        logs.append(f"📖 古参の下士官や書記兵に文字と軍用書類の読み書きを教わり、【識字レベルが {p.literacy - 1} → {p.literacy}】に上がった！")
        if p.literacy == 1:
            logs.append("   （※一等槍兵・伍長への昇進に必要な識字条件を達成！）")
        elif p.literacy == 2:
            logs.append("   （※軍曹・曹長への昇進に必要な識字条件を達成！）")
    else:
        grant_exp(p, "知略", 35, logs)
        logs.append("🗺 戦術図と過去の戦訓を読み込み、軍略の知見を深めた（知略熟練度 +35）。")

    p.fatigue = min(100, p.fatigue + 10)
    check_and_apply_promotion(state, logs)
    state.campaign.day -= 1
    return logs

def action_train_combat_and_command(state: GameState, focus: str) -> list[str]:
    """1日を消費して実戦訓練（白兵・耐久 or 指揮・分隊連携）を行う"""
    p = state.player
    logs: list[str] = []

    if focus == "combat":
        grant_exp(p, "白兵", 25, logs)
        grant_exp(p, "耐久", 20, logs)
        logs.append("⚔ 練兵場で槍の突きと盾受けの反復訓練を行った（白兵熟練度 +25 / 耐久熟練度 +20）。")
    else:
        grant_exp(p, "指揮", 30, logs)
        for m in state.squad:
            if m.status == "健康":
                m.skill = min(3, m.skill + 1)
        logs.append("📣 隊列移動と密集盾壁の連携訓練を指揮した（指揮熟練度 +30 / 分隊練度上昇）。")

    p.fatigue = min(100, p.fatigue + 15)
    check_and_apply_promotion(state, logs)
    state.campaign.day -= 1
    return logs

def repair_all_equipment(state: GameState) -> list[str]:
    """日数を消費せず、所持金で損傷した装備を鍛冶屋で一括修繕する"""
    p = state.player
    logs: list[str] = []
    total_cost = 0
    targets = []

    for slot, eq in p.equipment.items():
        if eq.wear > 0 or eq.broken:
            cost = max(1, (eq.wear + 19) // 20) + (3 if eq.broken else 0)
            total_cost += cost
            targets.append((slot, eq, cost))

    if not targets:
        return ["🔧 修繕が必要な装備はありません。"]

    if p.money_copper < total_cost:
        return [f"❌ 資金不足です（一括修繕費：銅貨 {total_cost}枚 / 所持金：銅貨 {p.money_copper}枚）。"]

    p.money_copper -= total_cost
    for slot, eq, cost in targets:
        eq.wear = 0
        eq.broken = False
        logs.append(f"🔨 『{eq.name}』を完全修繕した（費用：銅貨 {cost}枚）。")
    logs.append(f"💰 残金：銅貨 {p.money_copper}枚")
    return logs

def buy_shop_item(state: GameState, item_id: str) -> list[str]:
    """日数を消費せず、従軍商人から武具や治療品を購入する"""
    p = state.player
    item = next((x for x in SHOP_ITEMS if x["id"] == item_id), None)
    if not item:
        return ["❌ 無効な商品番号です。"]

    if p.money_copper < item["price"]:
        return [f"❌ 資金不足です（必要：銅貨 {item['price']}枚 / 所持金：銅貨 {p.money_copper}枚）。"]

    p.money_copper -= item["price"]
    if item["category"] == "equip":
        slot = item["slot"]
        p.equipment[slot] = Equipment(name=item["name"], wear=0, broken=False)
        return [f"🛡 『{item['name']}』を購入し、[{slot}]に装備した！（残金：銅貨 {p.money_copper}枚）"]
    else:
        key = item["key"]
        p.items[key] = p.items.get(key, 0) + item["amount"]
        return [f"🎒 『{item['name']}』を購入した！（現在の所持数：{p.items[key]} / 残金：銅貨 {p.money_copper}枚）"]
