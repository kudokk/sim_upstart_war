def prompt_start_mode() -> tuple[str, str]:
    print("[1] 新規ゲーム開始（二等槍兵・武功0から成り上がる）")
    print("[2] セーブデータから再開（save_data.json）")
    while True:
        choice = input("選択 > ").strip()
        if choice == "1":
            name = input("主人公の名前（空欄で『カイン』） > ").strip() or "カイン"
            return "new", name
        if choice == "2":
            return "load", ""
        print("1 または 2 を入力してください。")

def prompt_battle_menu() -> str:
    print("[1] 行動・号令を入力してターン進行  [2] 戦場応急処置  [3] セーブ  [4] LLM描写プロンプト出力  [q] 終了")
    return input("コマンド > ").strip()

def prompt_action_text() -> str:
    return input("戦場での行動・号令を入力 > ").strip()