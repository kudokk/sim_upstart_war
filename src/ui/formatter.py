from core.models import DomainEvent


def format_macro_message(code: str, delta: float) -> str:
    match code:
        case "MACRO_BREAKTHROUGH":
            return f"他戦線が大突破！ ({delta:+}%)"
        case "MACRO_ADVANCE":
            return f"隣の小隊・他戦線がじりじりと前進。 ({delta:+}%)"
        case "MACRO_PUSHED_BACK":
            return f"隣の分隊や他戦線が敵の反撃で押し戻される！ ({delta:+}%)"
        case "MACRO_COLLAPSE":
            return f"⚠ 味方他部隊が猛攻で崩れ、戦線全体に危機！ ({delta:+}%)"
        case _:
            return f"戦線変動 ({delta:+}%)"


def format_event(ev: DomainEvent) -> str:
    p = ev.params
    match ev.code:
        case "STAT_UP":
            return f"【能力成長】『{p['stat']}』が {p['old']} → {p['new']} に上昇！"
        case "RANK_UP":
            return f"【昇進達成】累計武功 {p['merit']}pt 到達！『{p['rank_name']}』へ昇進（指揮規模 {p['squad_max']}名）！"
        case "RANK_HOLD":
            return f"【昇進保留】武功 {p['req_merit']}pt 到達も、条件（{p['req_desc']}）が未達成。"
        case "SQUAD_REPLENISHED":
            return f"【部隊編成】直属の部下 {p['added']}名 が新たに配属された（計 {p['total']}名）。"
        case "EQUIP_BROKEN":
            return f"【装備破壊】『{p['name']}』が限界を超えて破壊された！"
        case "SQUAD_CASUALTY":
            return f"【部下損害】{p['name']} が『{p['status']}』となった！"
        case "PLAYER_HIT":
            return f"【被弾・負傷(1d50={p['roll']})】敵の攻撃を受け『{p['status']}』を負った！"
        case "PLAYER_DEAD":
            return f"【戦死(1d50={p['roll']})】致命傷を受け、戦場に散った……。"
        case "PLAYER_EVADED":
            return f"【被弾回避(1d50={p['roll']})】直撃を防御・回避し無傷。"
        case "DRANK_WATER":
            return f"真水を飲み、疲労が回復した（現在疲労：{p['fatigue']}/100）。"
        case "TREATED_LIGHT_INJURY":
            return "包帯と軟膏で応急処置を行い、『軽傷』が回復した！"
        case "NO_AID_AVAILABLE":
            return "ℹ 使用できる応急処置物資がないか、処置の必要がありません。"
        case "CAMPAIGN_WON":
            return f"【戦役勝利】『{p['name']}』に勝利！ 報奨金 銅貨{p['reward']}枚支給（所持金：{p['money']}枚 / 戦間期 {p['days']}日間）。"
        case "ALL_CAMPAIGNS_COMPLETED":
            return "全戦役を制覇し、王国軍の勝利とともに戦乱は終結した！"
        case "NEXT_CAMPAIGN_STARTED":
            return f"戦間期が終了！ 次なる戦場『{p['name']}』へ進軍を開始する！"
        case "USED_HERBAL_WINE":
            return "薬草酒を服用し、治癒と疲労回復が促進された。"
        case "RESTED":
            return f"野営地で丸一日休養した（疲労度：{p['old_fatigue']} → {p['new_fatigue']}）。"
        case "INJURY_RECOVERED":
            return f"治療により状態が『{p['status']}』へ回復した！"
        case "LITERACY_UP":
            return f"文字と軍用書類を学び、【識字レベルが {p['old']} → {p['new']}】に上がった！"
        case "STUDIED_TACTICS":
            return f"戦術図を読み込み、軍略の知見を深めた（知略熟練度 +{p['exp_gain']}）。"
        case "TRAINED_COMBAT":
            return "練兵場で個人鍛錬を行った（白兵熟練度 +25 / 耐久熟練度 +20）。"
        case "TRAINED_COMMAND":
            return "密集盾壁と隊列移動の連携訓練を指揮した（指揮熟練度 +30 / 分隊練度上昇）。"
        case "NO_REPAIR_NEEDED":
            return "修繕が必要な装備はありません。"
        case "INSUFFICIENT_FUNDS":
            return f"資金不足です（必要：銅貨 {p['required']}枚 / 所持金：銅貨 {p['current']}枚）。"
        case "ALL_EQUIP_REPAIRED":
            return f"損傷装備 {p['count']}点を一括修繕した（費用：銅貨 {p['cost']}枚 / 残金：{p['money']}枚）。"
        case "BOUGHT_EQUIP":
            return f"『{p['name']}』を購入し、[{p['slot']}]に装備した！（残金：銅貨 {p['money']}枚）"
        case "BOUGHT_ITEM":
            return f"『{p['name']}』を購入した！（所持数：{p['count']} / 残金：銅貨 {p['money']}枚）"
        case _:
            return f"[{ev.code}] {p}"
