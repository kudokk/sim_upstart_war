from core.models import GameState
from data.master import SHOP_ITEMS

def render_intermission_menu(state: GameState) -> None:
    p = state.player
    print("\n" + "=" * 68)
    print(f"⛺【戦間期・野営地駐屯】次の進軍まで残り【{state.campaign.day}日】")
    print(f"状態：{p.status}｜疲労：{p.fatigue}/100｜識字：{p.literacy}｜武功：{p.merit}pt｜所持金：銅貨 {p.money_copper}枚")
    print(f"能力：{p.stats}（熟練度：{p.exp}）")
    eq_str = " / ".join(f"{k}:{v.name}({v.wear}%{'[破壊]' if v.broken else ''})" for k, v in p.equipment.items())
    print(f"装備：{eq_str}")
    print("-" * 68)
    print("【日数を消費する行動（1日経過）】")
    print("  [1] 徹底休養・救護治療（疲労大幅回復・負傷治癒）")
    print("  [2] 識字学習・軍略研究（識字0→2習得 / 軍曹昇進条件・知略強化）")
    print("  [3] 練兵場で個人鍛錬（白兵・耐久の熟練度上昇）")
    print("  [4] 分隊・小隊の連携訓練（指揮熟練度上昇・部下の練度強化）")
    print("【日数を消費しない行動（即時実行）】")
    print("  [5] 従軍鍛冶屋で装備を一括修繕する")
    print("  [6] 従軍商人から武具・治療具を購入する")
    print("  [7] 休養を切り上げて次の戦役へ即時進軍する  [s] セーブ  [q] 終了")
    print("=" * 68)

def prompt_intermission_choice() -> str:
    return input("戦間期コマンド > ").strip()

def render_and_prompt_shop(state: GameState) -> str:
    print("\n" + "-" * 68)
    print(f"🛒【従軍商人・武具店】所持金：銅貨 {state.player.money_copper}枚")
    for item in SHOP_ITEMS:
        print(f"  [{item['id']}] {item['name']}（銅貨 {item['price']}枚） - {item['desc']}")
    print("  [0] 戻る")
    print("-" * 68)
    return input("購入する番号 > ").strip()
