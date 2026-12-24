import random
from core.enums import HealthStatus
from core.models import BattlefieldSector, EnemySoldier, SquadMember

FIRST_NAMES = [
    "ガレン", "トマス", "ロルフ", "ハンス", "バルド",
    "ヨハン", "エリック", "クルト", "ヴィクトル", "ルカス",
    "オットー", "マティアス", "ペーター", "ディルク", "コンラート",
]

SOLDIER_TRAITS = [
    "元農民の徴募兵（気弱だが粘り強い）",
    "元鍛冶屋の徒弟（腕力はあるが槍は不慣れ）",
    "古参の二等兵（生き残る嗅覚だけは鋭い）",
    "村の猟師出身（目と耳が利く）",
    "借金のかたに徴兵された元町人",
    "家族を養うため志願した真面目な青年",
    "口は悪いが盾の扱いだけは上手い男",
]

TRAIT_INITIAL_QUOTES: dict[str, list[str]] = {
    "農民": [
        "「畑の鍬より重てえや……だが、絶対に生きて村へ帰るぞ」",
        "「足が震えるが、隣のあんたがいるなら踏ん張れる」",
        "「合図をくれ、言われた通りに盾を押し出すからよ」",
    ],
    "鍛冶屋": [
        "「ハンマーを振る腕には自信がある。正面の打ち合いなら任せろ」",
        "「支給の盾は造りが甘いな……まあ、俺が力任せに支えてやるよ」",
        "「鉄の匂いには慣れてるんだ、今さらビビるもんか」",
    ],
    "古参": [
        "「新入り、首をすくめろ。矢は忘れた頃に飛んでくるぞ」",
        "「生き残るコツは無理をしないことだ。俺の呼吸に合わせろ」",
        "「……嫌な風だな。合図一つでいつでも引けるようにしておけ」",
    ],
    "猟師": [
        "「風向きと敵の足音は俺が拾う。隙ができたらすぐに教えるぞ」",
        "「獣も帝国兵も同じだ、焦って動いた方から先に獲られる」",
        "「盾の隙間から狙うのは得意なんだ、合図を頼む」",
    ],
    "借金": [
        "「ちくしょう、こんな所で死んだら借金もチャラにならねえや……」",
        "「手柄を立てて銭を稼ぐしかねえんだ、俺にも一突きさせろよ」",
        "「後ろから突き飛ばすなよ、ちゃんと前を見てるからな」",
    ],
    "家族": [
        "「故郷で妹たちが待ってるんだ……ここを通すわけにはいかない」",
        "「どんな命令でもやり遂げてみせる、隣は俺に任せてくれ」",
        "「手が汗で滑るな……よし、深呼吸だ。いつでもいけるぞ」",
    ],
    "盾の扱い": [
        "「槍は下手だが、盾で受け止めるのだけは誰にも負けねえよ」",
        "「ビビるな、俺の大盾の陰に隠れてりゃ矢くらい防いでやる」",
        "「ほら、盾の縁をぴたりと重ねろ。隙間を空けたら終わりだぞ」",
    ],
}

POSITION_INITIAL_QUOTES: dict[str, list[str]] = {
    "最前列": [
        "「最前列かよ……だが俺が崩れたら後ろも終わりだ、踏ん張るぞ」",
        "「敵の息遣いまで聞こえる距離だ、合図に合わせて盾をぶつけるぞ」",
    ],
    "第2列": [
        "「前列の肩越しに槍を突き出す、隙ができたらすぐに穴を埋めるぞ」",
        "「後ろの備えは俺に任せろ、前の連中を孤立させはしない」",
    ],
}

SQUAD_POSITIONS = [
    ("最前列・右隣", "大盾を主人公の盾と重ね、正面の槍衾を支えている"),
    ("最前列・左隣", "低い姿勢で槍を構え、左翼側からの回り込みを警戒している"),
    ("第2列・右斜め後ろ", "前列の肩越しに長槍を突き出し、敵の踏み込みを牽制している"),
    ("第2列・左斜め後ろ", "予備の投槍を握り締め、敵の隊列が乱れる瞬間を窺っている"),
    ("第2列・中央後ろ", "倒れた兵の隙間をいつでも埋められるよう腰を落として待機している"),
]

BATTLE_PREFIXES = [
    "アッシュフォード", "ヴァルグリム", "赤土の", "灰霧の",
    "鉄十字", "枯れ谷の", "泥濘の", "黒森北端の",
]

BATTLE_SUFFIXES = [
    "大平原の会戦", "渡河作戦", "防衛戦", "丘陵争奪戦", "突破戦",
]

TERRAINS = [
    ("ぬかるんだ大平原", -2),
    ("浅瀬の広がる河川敷", -4),
    ("緩やかな赤土の丘陵", -2),
    ("視界の悪い霧の荒野", -3),
    ("廃村の石垣と泥道", -4),
]

WEATHERS = [
    "曇天・冷たい小雨",
    "鉛色の厚い雲・強風",
    "朝霧が立ち込める肌寒い晴天",
    "ぬかるみを凍らせる冷雨",
    "土埃が舞う乾燥した曇り空",
]

ENEMY_UNITS_TIER1 = [
    "帝国軍・第4徴募歩兵連隊（約3,500名）",
    "帝国軍・辺境徴募槍兵旅団（約3,800名）",
    "帝国軍・第9動員軽装歩兵連隊（約3,200名）",
]

ENEMY_UNITS_ELITE = [
    "帝国軍・第2重装槍兵師団（約4,500名）",
    "帝国軍・鉄兜突撃旅団（約4,200名）",
    "帝国軍・黒鷲古参歩兵連隊（約5,000名）",
]

FLANK_STATUSES = [
    "膠着状態（盾壁を維持）",
    "敵の圧力を受けて数歩後退",
    "一進一退の激しい槍撃戦",
    "味方弓兵の援護で持ちこたえ中",
    "負傷者が出始め隊列が乱れ気味",
]

ENEMY_CONSCRIPT_ARCHETYPES = [
    ("帝国徴募新兵", "木盾と粗末な長槍", "正面最前列", 0),
    ("帝国軽装槍兵", "丸盾と短槍", "前列・左寄り", 0),
    ("帝国農民徴発兵", "皮盾と長槍", "前列・右寄り", 0),
    ("帝国軽装斧兵", "手斧と丸盾", "第2列・突撃待機", 1),
    ("帝国古参分隊長", "鉄縁大盾と長槍", "第2列・監督役", 2),
]

ENEMY_ELITE_ARCHETYPES = [
    ("帝国熟練槍兵", "鉄張大盾と長槍", "正面最前列", 2),
    ("帝国盾槍兵", "タワーシールドと短槍", "前列・左寄り", 2),
    ("帝国鉄兜突撃兵", "重戦斧と鉄兜", "前列・右寄り", 3),
    ("帝国精鋭槍兵", "長槍と板金胸甲", "第2列・突撃待機", 3),
    ("帝国精鋭投槍兵", "投槍（ピルム）と短剣", "第2列・援護位置", 2),
]

def _pick_initial_quote(
    trait: str,
    skill: int,
    position: str,
    r: random.Random,
) -> str:
    candidates: list[str] = []
    for key, quotes in TRAIT_INITIAL_QUOTES.items():
        if key in trait:
            candidates.extend(quotes)
            break
    for pos_key, quotes in POSITION_INITIAL_QUOTES.items():
        if pos_key in position:
            candidates.extend(quotes)
            break
    if skill >= 2:
        candidates.extend([
            "「呼吸を整えろ、俺が合図を出すまで勝手に飛び出すなよ」",
            "「敵の陣形が甘い……焦らず引きつけてから一気に押し返すぞ」",
        ])
    elif skill == 0:
        candidates.extend([
            "「……合図をくれ、隣は俺が必死で支えるから」",
            "「喉がカラカラだ……おい、本当にこれで防げるんだよな？」",
        ])
    return r.choice(candidates) if candidates else "「……合図をくれ、隣は俺が支える」"


def generate_squad(count: int = 5, rng: random.Random | None = None) -> list[SquadMember]:
    r = rng or random.Random()
    names = r.sample(FIRST_NAMES, k=min(count, len(FIRST_NAMES)))
    squad: list[SquadMember] = []
    for idx, name in enumerate(names):
        skill = r.choices([0, 1, 2], weights=[60, 30, 10], k=1)[0]
        rank_title = "上等槍兵" if skill >= 2 else ("一等槍兵" if skill == 1 else "二等槍兵")
        pos, act = SQUAD_POSITIONS[idx % len(SQUAD_POSITIONS)]
        trait = r.choice(SOLDIER_TRAITS)
        quote = _pick_initial_quote(trait, skill, pos, r)
        squad.append(
            SquadMember(
                name=name,
                status=HealthStatus.HEALTHY,
                skill=skill,
                rank_title=rank_title,
                trait=trait,
                weapon_wear=r.randint(8, 22),
                injury_detail="なし",
                position=pos,
                current_action=act,
                quote=quote,
            )
        )
    return squad


def generate_enemy_squad(
    wave: int = 1,
    campaign_index: int = 0,
    rng: random.Random | None = None,
) -> list[EnemySoldier]:
    r = rng or random.Random()
    count = 5
    pool = ENEMY_CONSCRIPT_ARCHETYPES if campaign_index == 0 else ENEMY_ELITE_ARCHETYPES
    squad: list[EnemySoldier] = []
    for idx in range(count):
        arch, weapon, pos, base_skill = pool[idx % len(pool)]
        skill = base_skill + (1 if wave >= 3 and idx == 0 else 0)
        label = f"{arch}{idx + 1}"
        if "最前列" in pos or "前列" in pos:
            move = (
                "震える手で盾を構え、必死に槍を突き出そうとしている"
                if skill == 0
                else "大盾を斜めに構え、隙を窺いながら一歩踏み込もうとしている"
            )
        else:
            move = "前列の仲間の肩越しに様子を窺い、穴が空けば前に出る構えを見せている"
        squad.append(
            EnemySoldier(
                label=label,
                weapon=weapon,
                position=pos,
                skill=skill,
                status=HealthStatus.HEALTHY,
                injury_detail="なし",
                next_move=move,
            )
        )
    return squad


def generate_battlefield(
    campaign_index: int,
    rng: random.Random | None = None,
) -> tuple[str, float, int, BattlefieldSector]:
    r = rng or random.Random()
    prefix = "アッシュフォード" if campaign_index == 0 else r.choice(BATTLE_PREFIXES)
    suffix = "大平原の会戦" if campaign_index == 0 else r.choice(BATTLE_SUFFIXES)
    name = f"第{campaign_index + 1}次戦役：{prefix}{suffix}"

    ally_gauge = round(r.uniform(42.0, 46.0), 1)
    enemy_defense_mod = -campaign_index
    terrain_name, def_pen = r.choice(TERRAINS)

    ally_init = r.randint(5200, 5800) + campaign_index * 800
    enemy_init = r.randint(6500, 7200) + campaign_index * 900
    left_men = r.randint(44, 52)
    right_men = r.randint(42, 50)

    enemy_sq = generate_enemy_squad(wave=1, campaign_index=campaign_index, rng=r)
    unit_pool = ENEMY_UNITS_TIER1 if campaign_index == 0 else ENEMY_UNITS_ELITE

    sector = BattlefieldSector(
        terrain=terrain_name,
        weather=r.choice(WEATHERS),
        left_flank=f"左翼（第1小隊・{left_men}名）：{r.choice(FLANK_STATUSES)}",
        right_flank=f"右翼（第3小隊・{right_men}名）：{r.choice(FLANK_STATUSES)}",
        enemy_unit=r.choice(unit_pool),
        frontline_note="数千の槍衾がぶつかり合い、見渡す限りの戦列で怒号と金属音が響いている。",
        defense_penalty=def_pen,
        engagement_range="至近距離（槍先1.5m・穂先が交錯する間合い）",
        enemy_immediate_move=f"{enemy_sq[0].label}が{enemy_sq[0].next_move}",
        enemy_squad=enemy_sq,
        enemy_wave=1,
        ally_total_initial=ally_init,
        enemy_total_initial=enemy_init,
        ally_total_alive=ally_init,
        enemy_total_alive=enemy_init,
        left_flank_men=left_men,
        right_flank_men=right_men,
    )
    return name, ally_gauge, enemy_defense_mod, sector

def update_battlefield_sector(
    sector: BattlefieldSector,
    ally_gauge: float,
    macro_code: str,
    campaign_index: int = 0,
    rng: random.Random | None = None,
) -> list[str]:
    r = rng or random.Random()
    notes: list[str] = []

    ally_loss_factor = max(0.35, 0.55 + (ally_gauge / 100.0) * 0.45)
    enemy_loss_factor = max(0.30, 0.55 + ((100.0 - ally_gauge) / 100.0) * 0.45)
    sector.ally_total_alive = min(sector.ally_total_alive, int(sector.ally_total_initial * ally_loss_factor))
    sector.enemy_total_alive = min(sector.enemy_total_alive, int(sector.enemy_total_initial * enemy_loss_factor))

    if r.randint(1, 100) <= 45 and sector.left_flank_men > 12:
        sector.left_flank_men -= r.randint(1, 2)
    if r.randint(1, 100) <= 45 and sector.right_flank_men > 12:
        sector.right_flank_men -= r.randint(1, 2)

    if r.randint(1, 100) <= 60:
        sector.left_flank = f"左翼（第1小隊・残{sector.left_flank_men}名）：{r.choice(FLANK_STATUSES)}"
    if r.randint(1, 100) <= 60:
        sector.right_flank = f"右翼（第3小隊・残{sector.right_flank_men}名）：{r.choice(FLANK_STATUSES)}"

    if not sector.enemy_squad:
        sector.enemy_squad = generate_enemy_squad(wave=sector.enemy_wave, campaign_index=campaign_index, rng=r)

    alive_enemies = [e for e in sector.enemy_squad if e.status != HealthStatus.DEAD]

    if not alive_enemies:
        sector.enemy_wave += 1
        sector.enemy_squad = generate_enemy_squad(wave=sector.enemy_wave, campaign_index=campaign_index, rng=r)
        alive_enemies = sector.enemy_squad
        notes.append(f"目の前の敵分隊を撃破した直後、後続の『第{sector.enemy_wave}波・敵増援分隊』が死体を乗り越えて押し寄せてきた！")

    front_alive = [e for e in alive_enemies if "前列" in e.position]
    back_alive = [e for e in alive_enemies if "第2列" in e.position]
    if not front_alive and back_alive:
        promoted = back_alive[0]
        promoted.position = "正面最前列（穴埋め前進）"
        notes.append(f"前列が崩れた穴を埋めるため、後列にいた『{promoted.label}（{promoted.weapon}）』が最前列へ飛び出してきた！")

    for e in alive_enemies:
        if e.status == HealthStatus.HEAVY_INJURY:
            e.next_move = f"{e.injury_detail}から激しく出血し、片膝をついて後列へ下がろうとしている"
        elif e.status == HealthStatus.LIGHT_INJURY:
            e.next_move = f"{e.injury_detail}の傷を庇いながらも、歯を食いしばって盾を構え直している"
        elif "斧" in e.weapon:
            e.next_move = "前列の槍兵の隙間から斧を振りかぶり、こちらの盾の縁を叩き割ろうとしている"
        elif "投槍" in e.weapon:
            e.next_move = "一歩下がって投槍を肩に担ぎ、こちらの隊列の切れ目を狙って狙いを定めている"
        elif e.skill == 0:
            e.next_move = r.choice([
                "恐怖で腰が引けつつも、周囲の怒号に押されて槍を闇雲に突き出そうとしている",
                "木盾の陰に身を縮め、隙を見て主人公の足元を突こうと穂先を下げている",
                "隣の兵と盾をぶつけ合いながら、ぎこちない足取りで一歩踏み込もうとしている",
            ])
        else:
            e.next_move = r.choice([
                "大盾の縁を隣と重ね、主人公の喉元と左膝を同時に突こうと腰を落としている",
                "長い槍の柄でこちらの槍先を叩き落とし、懐へ踏み込むタイミングを計っている",
                "盾を正面に突き出して体重を浴びせ、こちらの陣列を力任せに押し割ろうとしている",
            ])

    lead = alive_enemies[0]
    sector.engagement_range = r.choice([
        "至近距離（槍先1.5m・穂先が交錯する間合い）",
        "密着乱戦（0.5m・盾と盾が激しく押し合う距離）",
        "至近距離（槍先2m・足元の泥と死体を踏みしめる間合い）",
    ])
    sector.enemy_immediate_move = f"【{lead.label}（{lead.position}／練度{lead.skill}／{lead.status.value}）】が{lead.next_move}"

    if macro_code == "MACRO_BREAKTHROUGH":
        sector.frontline_note = "味方主力が敵戦線の一角を押し込み始めた！だが敵予備兵力も穴埋めに動いている。"
    elif macro_code == "MACRO_COLLAPSE":
        sector.frontline_note = "隣接連隊が押し込まれて側面が危うい！隊列を乱さず踏ん張る瀬戸際だ！"
    elif ally_gauge >= 68.0:
        sector.frontline_note = "敵軍の隊列が乱れ始めたが、敵将の監督部隊が踏みとどまっている。"
    elif ally_gauge <= 32.0:
        sector.frontline_note = "自軍の損耗が嵩み、陣形維持に必死な消耗戦となっている。"
    else:
        sector.frontline_note = "数千の兵が泥に足を取られながら押し合う、一進一退の消耗戦が続いている。"

    return notes

def update_squad_quotes_and_wear(
    squad: list[SquadMember],
    ally_gauge: float,
    morale: int,
    rng: random.Random | None = None,
) -> None:
    r = rng or random.Random()
    for m in squad:
        if m.status == HealthStatus.DEAD:
            continue

        m.weapon_wear = min(100, m.weapon_wear + r.randint(1, 3))

        if m.status == HealthStatus.HEAVY_INJURY:
            m.current_action = "戦列の後ろへ這いずり、傷口を押さえてうずくまっている"
            m.quote = r.choice([
                "「ぐっ……頼む、置いていかないでくれ……！」",
                "「血が止まらん……母さん……俺はもう……」",
                "「寒い……なんでこんなに体が冷たいんだ……誰か……」",
                "「水……少しだけでいい、水をくれ……！」",
                "「俺のことはいい、早く陣形を立て直せ……！」",
            ])
        elif m.status == HealthStatus.LIGHT_INJURY:
            m.current_action = "血を流しながらも片膝をついて盾を支え、必死に前線を維持している"
            m.quote = r.choice([
                "「かすり傷だ、まだ槍は握れる……！」",
                "「ちくしょう、痛むがここで引いたら背中を斬られる！」",
                "「血で槍の柄が滑る……誰か布を貸してくれ！」",
                "「腕が痺れるが、盾だけは絶対に下ろさんぞ！」",
                "「この程度の傷、故郷の畑仕事に比べりゃマシだ……！」",
            ])
        elif ally_gauge <= 30.0 or morale <= 30:
            m.current_action = "浮足立ちながらも後方への退路を気にしつつ、半身で盾を構えている"
            m.quote = r.choice([
                "「隣の小隊が崩れたぞ！俺たちも包囲される！」",
                "「貴族の旦那はどこだ！？俺たちを捨て石にする気か！」",
                "「もう限界だ、早く退却命令を出してくれ！」",
                "「敵の数が多すぎる……押し潰されるぞ！」",
                "「おい、後ろを見ろ！味方が逃げ始めてるぞ！」",
                "「こんな所で犬死にはごめんだ……！」",
            ])
        elif m.weapon_wear >= 75:
            m.current_action = "ひび割れた盾を斜めに傾け、直撃を避けながら隙を伺っている"
            m.quote = r.choice([
                "「盾の板が割れそうだ、もう一撃受けたら持たんぞ！」",
                "「槍先が曲がっちまった！予備の武器はないのか！？」",
                "「鎧の革紐が切れた……次は防ぎきれんかもしれん！」",
            ])
        elif ally_gauge >= 62.0 and morale >= 65:
            m.current_action = "主人公の呼吸に合わせて一歩踏み込み、敵の盾の隙間へ槍を突き入れている"
            m.quote = r.choice([
                "「敵の足並みが乱れたぞ！今のうちに押し込め！」",
                "「いけるぞ、あんたの指揮通り動けば勝てる！」",
                "「帝国兵どもが怯んでる！一気に突き崩すぞ！」",
            ])
        elif m.skill >= 1:
            m.current_action = "主人公の死角をカバーする位置取りを保ち、低い姿勢で敵の動きを見極めている"
            m.quote = r.choice([
                "「指示をくれ、あんたの背中は俺が預かる！」",
                "「敵の第二波が来るぞ、深呼吸して足場を固めろ！」",
                "「新兵ども、ビビるな！前の奴の盾に体を寄せろ！」",
                "「敵の指揮官が何か合図を送っている……動きが変わるぞ！」",
            ])
        else:
            m.current_action = "泥に足を取られないよう踏ん張り、主人公の隣で必死に槍を突き出している"
            m.quote = r.choice([
                "「泥だらけだが、まだ戦える！次はどう動く！？」",
                "「喉がカラカラだ……だが指示通り動く！」",
                "「死にたくない……あんたについていけば生き残れるか！？」",
                "「前が見えねえ……合図だけはデカい声で頼む！」",
                "「足がガクガクする……でも槍だけは離さないぞ！」",
            ])
