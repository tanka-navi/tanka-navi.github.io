"""寸劇の動画「値札の取り調べ」の台本・音声を作る（D72）。人も商品も自作のイラスト（skit.html）で、声の大きさに口の動きを合わせる。

使い方: python scripts/reel/skit.py <カテゴリslug|--daily> <作業フォルダ>  → 続けて node scripts/reel/render.mjs <作業フォルダ> → --publish <作業フォルダ> で site/ig/ に置く（毎日、昼の2本目。D73）
数字は実データの「どっちが安い？」の組（値札は安いが単価は高い商品と、その逆）。実在の店名・商品名・商品写真は出さない。
商品写真を使わない理由: Yahoo!ショッピングのアフィリエイトガイドライン第5が、切り取り・合成・加工と、リンクなしの掲載を認めていないため。
"""
from __future__ import annotations

import datetime as dt
import importlib.util
import json
import math
import os
import random
import re
import shutil
import struct
import sys
import wave
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path[:] = [str(HERE.parent)] + [p for p in sys.path if Path(p or ".").resolve() != HERE]  # scripts/build.py と同じ名前なので、場所を指定して読む
_spec = importlib.util.spec_from_file_location("reel_build", HERE / "build.py")
rb = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(rb)
RATE, READING, SPOKEN, make_script, quiz, size_of = rb.RATE, rb.READING, rb.SPOKEN, rb.make_script, rb.quiz, rb.size_of
with_pr = rb.with_pr
_pop, _samples, _spoken_size, fix_accent = rb._pop, rb._samples, rb._spoken_size, rb.fix_accent

# 声はどれも 15.vvm の中。青山龍星は「個人」の利用なら、クレジットを書けば商用でも使える（音声モデル利用規約）
# (声の番号, 名前, 速さ, 抑揚)。刑事は棒読みに聞こえないよう、せりふごとに 不機嫌・熱血・しっとり を使い分ける（D85）
VOICES = {"det": (82, "青山龍星", 1.42, 1.55), "det!": (81, "青山龍星", 1.3, 1.35), "det-": (84, "青山龍星", 1.22, 1.45), "small": (76, "ずんだもん", 1.5, 1.2),
          "big": (6, "四国めたん", 1.32, 1.35), "big!": (6, "四国めたん", 1.2, 1.35), "small-": (76, "ずんだもん", 1.1, 1.2), "nar": (46, "小夜/SAYO", 1.6, 1.0), "night": (46, "小夜/SAYO", 1.3, 1.0),
          "judge": (13, "青山龍星", 1.22, 1.35, -.05), "judge!": (81, "青山龍星", 1.2, 1.4, -.05)}  # 裁判長は低く、ゆっくり
CREDIT = "VOICEVOX:青山龍星・VOICEVOX:ずんだもん・VOICEVOX:四国めたん・VOICEVOX:小夜/SAYO"
GAP = {"hook": .15, "deny": .15, "press": .3, "confess": .55, "next": .15, "reply": .7, "twist": 1.5, "tease": .55, "site": .2, "cta": .6}
PAUSE = .55  # せりふの中の「、」の間を縮める（白状の「うう…」は縮めない）
ENV_FPS = 30


START = dt.date(2026, 12, 30)  # 第1回
# 毎回同じに聞こえないよう、言い方を日ごとに変える。{pay} {name} {say} {p} は実データが入る
HOOK = ("{pay}円の{name}。お前、本当に安いのか？", "{pay}円の{name}。なぜ呼ばれたか、わかるな？", "{pay}円の{name}。安いふりを、してないか？",
        "{pay}円の{name}。その値札、誰に書かせた？", "{pay}円の{name}。目を見て、もう一度、安いと言え。")
# 小さいほうの言い返し。刑事の問いかけ（HOOK の同じ順番）にかみ合う言い方を3つずつ（D97）
DENY = (("安いですよ！値札を見て！", "も、もちろん！自信、あります！", "疑うなら、値札に聞いて！"),
        ("え、安すぎたからですか？", "わかりません！安いだけです！", "ぼく、何も、してません！"),
        ("ふりじゃ、ないです！", "ぎくっ。し、してません！", "この値札が、証拠です！"),
        ("お、お店の人です！", "生まれつき、この値段です！", "そ、それは、言えません！"),
        ("や、安い、です。たぶん。", "安い！安い！ほら、安い！", "目は、そらしてません！"))
PRESS = ("値札はいい。{say}、いくらだ。", "ごまかすな。{say}、いくらだ。")
CONFESS = ("うう…、{p}円、です。", "{p}円、です。ごめんなさい！", "ば、ばれたか…、{p}円、です。", "もう、だめだ…、{p}円、です。", "い、言います…、{p}円、です。")
REPLY = ("見くびらないで。", "あら、中身を見て？", "計算が、あまいわね。", "見せかけの安さには、負けないわ。", "大きいだけじゃ、ないのよ。")
# 大きいほうの、その商品らしいひとこと（D97）。効き目や品質の良さは言わない。介護用品には冗談を付けず、REPLY を使う
OWN = {"water": "頭を、冷やして？", "tea": "お茶でも飲んで、落ち着いて？", "sparkling": "はじける話、聞かせてあげる。", "vegetable-juice": "顔が、赤いわよ？",
       "coffee": "そんな苦い顔、しないで？", "rice": "かんでから、話して？", "pasta": "話が、からまってるわ。", "chicken": "胸を張って、言うわ。", "oatmeal": "朝まで、話す？",
       "nuts": "頭が、かたいわね。", "honey": "考えが、甘いわね。", "olive-oil": "口が、すべったわね。", "protein": "話が、軽いわね。", "detergent": "その疑い、洗い流すわ。",
       "toilet-double": "水に、流してあげる。", "toilet-single": "話は、長くなるわよ？", "tissue": "涙は、これで拭いて？", "dish-soap": "その疑い、きれいにするわ。",
       "hand-soap": "手を洗って、出直して？", "body-soap": "その疑い、泡と消えるわ。", "softener": "頭を、やわらかくして？", "garbage-bag": "その推理、捨てたら？",
       "dog-food": "ほえても、むだよ？", "cat-food": "猫なで声は、通じないわ。", "cat-litter": "猫の手でも、借りたら？", "gloves": "指紋は、出ないわよ？"}
SAID = ("円よ！", "円なの！", "円。どう？")  # 単価の言い方
# 驚いたあと、急に態度が変わるオチ。1つめを言い、一拍おいて2つめを言う（D85）
TWIST = ((("det!", "なにっ！？"), ("det-", "お前、見た目で、損してるな。")),
         (("det!", "なにっ！？"), ("det!", "逮捕だ。俺の、買い物かごにな！")),
         (("det!", "なにっ！？"), ("det-", "カツ丼、食うか？")),
         (("det!", "なにっ！？"), ("det-", "疑って、すまん。うちに、来い。")),
         (("det!", "なにっ！？"), ("det-", "犯人は、この値札か。")),
         (("det!", "なにっ！？"), ("det-", "釈放だ。家まで、送ろう。")),
         (("det!", "なにっ！？"), ("det-", "弁護士を、呼べ。俺のだ。")))  # 7種類なので、昼と夜のどちらを見ている人にも全部が回る
BEAT = .5  # 驚きとオチの間
# 取り調べを受ける商品の絵。中身の色も商品に合わせる
SHAPE = {"oatmeal": "pouch", "nuts": "pouch", "protein": "pouch", "coffee": "pouch", "cat-food": "pouch", "honey": "jar", "cat-litter": "bag", "toilet-double": "roll", "toilet-single": "roll", "tissue": "tissue", "detergent": "bag"}
TINT = {"tea": "#c9c25a", "vegetable-juice": "#e8694a", "olive-oil": "#d8c33c", "dish-soap": "#9fd88a", "hand-soap": "#f3b8c4", "body-soap": "#f3cfa6", "softener": "#cdb6e6",
        "coffee": "#a9744f", "rice": "#f3ecd8", "pasta": "#f0c75a", "chicken": "#f4b9ae", "oatmeal": "#e3c79a", "nuts": "#d9a066", "honey": "#f2b632", "protein": "#b9a4dc",
        "detergent": "#9ec3ee", "garbage-bag": "#c3cad0", "dog-food": "#e0a878", "cat-food": "#dba6d6", "cat-litter": "#b9cbdc"}


FAMILY = {"toilet-double": "paper", "toilet-single": "paper", "tissue": "paper", "detergent": "wash", "softener": "wash", "body-soap": "soap", "hand-soap": "soap", "dish-soap": "soap", "cat-food": "pet", "dog-food": "pet", "cat-litter": "pet",
          "water": "drink", "sparkling": "drink", "tea": "drink", "vegetable-juice": "drink", "rice": "grain", "oatmeal": "grain", "pasta": "grain"}  # 似た商品。直近3本と同じ仲間は、なるべく続けない
ROOMS = ("board", "mirror", "night")  # 部屋。証拠の貼り紙の壁・マジックミラー・夜の窓。回ごとに変える（D87）
KEEP = 16  # 直近のこの本数（約8日ぶん）と同じ商品は出さない
FIXED = {(dt.date(2026, 12, 31), False): "dish-soap", (dt.date(2026, 12, 31), True): "sparkling", (dt.date(2027, 1, 1), False): "oatmeal",
         (dt.date(2027, 1, 3), True): "rice"}  # 予告ずみの商品
VARIANT = {(dt.date(2026, 12, 31), True): 225}


def posted() -> dict:
    """投稿ずみの動画の記録（Instagram と TikTok）。{(日付, 夜か): {"category", "next"}}"""
    got: dict = {}
    for name in ("tiktok", "ig"):
        p = rb.ROOT / f"data/{name}_posted.json"
        for key, v in (json.loads(p.read_text(encoding="utf-8")) if p.exists() else {}).items():
            if (m := re.fullmatch(r"(\d{4}-\d\d-\d\d)(-skit)?" + ("-reel" if name == "ig" else ""), key)) and v.get("category"):
                got[(dt.date.fromisoformat(m[1]), not m[2])] = {"category": v["category"], "next": v.get("next", "")}
    return got


def plan(cats: list[dict], day: dt.date, load, log: dict | None = None) -> list[dict]:
    """その日の昼・夜と、次の日の昼に出す商品（D87）。前の夜に予告した商品を最優先し、あとは最近出していないものから選ぶ。"""
    log = posted() if log is None else log
    used = [v["category"] for k, v in sorted(log.items()) if k[0] < day]
    promised = log.get((day - dt.timedelta(days=1), True), {}).get("next")
    out = []
    for d, night in ((day, False), (day, True), (day + dt.timedelta(days=1), False)):
        active = rb.active(cats, d)
        now = (rb.season_of(d) or {}).get("slugs", [])
        recent = used[-min(KEEP, len(active) - 5):]
        order = sorted((c for c in active if c["slug"] not in recent),
                       key=lambda c: (FAMILY.get(c["slug"], c["slug"]) in {FAMILY.get(u, u) for u in used[-3:]}, c["slug"] not in now, used.count(c["slug"]), (d.toordinal() * 7 + sum(map(ord, c["slug"])) * 13) % 101, c["slug"]))
        first = FIXED.get((d, night)) or (promised if (d, night) == (day, False) else None)
        order = [c for c in cats if c["slug"] == first] + order
        cat = next((c for c in order if (x := load(c)) and make_skit(c, x, d, night=night)), None)
        if not cat:
            return out
        if first and cat["slug"] != first:
            print(f"::warning::予告した商品（{first}）で作れないため、{cat['slug']} に替えました")
        out.append(cat)
        used.append(cat["slug"])
    return out


def look(cat: dict) -> dict:
    return {"slug": cat["slug"], "shape": SHAPE.get(cat["slug"], "bottle" if cat["unit"] == "volume" else "bag"), "tint": TINT.get(cat["slug"], "#9ed6e8")}


def make_skit(cat: dict, data: dict, day: dt.date, nxt: dict | None = None, night: bool = False) -> dict | None:
    base, q = make_script(cat, data), quiz(data, day, cat.get("kinds"))
    if not base or not q:
        return None
    side = {k: {"pay": q[x]["price"], "total": size_of(q[x], cat["unit"]), "price": round(q[x]["unit_price"])}
            for k, x in (("small", q["tag"]), ("big", q["answer"]))}
    if side["small"]["pay"] >= side["big"]["pay"] or side["small"]["price"] <= side["big"]["price"]:
        return None
    s, b, say, per = side["small"], side["big"], SPOKEN[cat["unit"]], base["per"]
    name, show = READING.get(cat["name"], cat["name"]), cat["name"].replace("豆・粉", "")
    no = max(1, 2 * (day - START).days + night)  # 昼と夜を通した回の番号（12/30 昼が第1回、12/31 から1日2回）
    n = VARIANT.get((day, night), max(0, no - 2))
    use = lambda options: options[n % len(options)]  # noqa: E731
    lines = []

    def add(scene: str, who: str, text: str, sub: str) -> None:
        """sub は画面に出す短い言葉。せりふの一部だけを使い、言っていないことは書かない（D74）。"""
        spoken = text.format(pay=(b if scene == "next" else s)["pay"], name=name, say=say, p=s["price"])
        lines.append({"scene": scene, "who": who.rstrip("!"), "voice": who, "say": spoken, "sub": sub})

    last = lambda t: re.findall(r"[^。！？]+[。！？]", t)[-1]  # noqa: E731  せりふの最後の一文
    hook, deny, press, confess, twist = use(HOOK), use(DENY)[n // len(HOOK) % 3], use(PRESS), CONFESS[(n + n // len(HOOK)) % len(CONFESS)], use(TWIST)
    own = OWN.get(cat["slug"]) or use(REPLY)
    add("hook", "det", hook, last(hook).removeprefix("お前、"))
    add("deny", "small", deny, deny if len(deny) <= 14 else last(deny))
    add("press", "det", press, last(press).format(say=per))
    add("confess", "small", confess, confess.split("、{p}")[0] if "…" in confess else last(confess))  # 金額は黄色いカードで見せる
    add("next", "det", "次。{pay}円？お前は高いな。", "お前は高いな。")
    add("reply", "big", f"{own}{_spoken_size(b['total'])}で、{say}、{b['price']}{SAID[n // 2 % 3]}", own)
    add("twist", "det!", "".join(x for _, x in twist), last(twist[1][1]) if len(twist[1][1]) > 14 else twist[1][1])
    lines[-1] |= {"segs": [list(x) for x in twist], "sub0": twist[0][1]}
    if "カツ丼" in twist[1][1]:
        lines[-1]["prop"] = "katsudon"
    if nxt:  # 次回の予告。お願いではなく、続きが見たいからフォローする流れにする（D79）
        add("tease", "det", f"次の容疑者は、{READING.get(nxt['name'], nxt['name'])}。フォローして、待て。", "フォローして、待て。")
    add("site", "nar", "最安値は、プロフィールの単価ナビで！", "")
    add("cta", "nar", "これからも最安値を追求していきます。いいねと、フォローしてね！", "")
    return {**base, "format": "skit", "template": "skit.html", "name": show, "side": side, "credit": CREDIT, "day": day.isoformat(), "no": no, "room": ROOMS[no % 3],
            **look(cat), "lines": lines, **({"next_slug": nxt["slug"], "tease": {"name": nxt["name"].replace("豆・粉", ""), **look(nxt)}} if nxt else {})}


def caption(r: dict, sns: str) -> str:
    s, b = r["side"]["small"], r["side"]["big"]
    tag = r["name"].split()[0].replace("・", "")
    return with_pr(
        f"{s['pay']:,}円の{r['name']}、本当に安い？\n\n値札の取り調べ 第{r['no']}回\n\n"
        f"{s['total']} {s['pay']:,}円 → {r['per']}{s['price']:,}円\n{b['total']} {b['pay']:,}円 → {r['per']}{b['price']:,}円\n\n"
        f"値札が高いほうが、{r['per']}では安い組み合わせでした（{r['date']}時点・Yahoo!ショッピングの送料無料商品）。量が多いので、置き場所と使い切れるかも確かめてください。\n\n"
        f"{'次の容疑者は「' + r['tease']['name'] + '」です。' if r.get('tease') else ''}次に取り調べてほしい商品を、コメントで教えてください。\n\n"
        f"{rb.ASK}{rb.WHERE[sns]}\n価格は変わるので、購入前に販売ページで確認してください。\n\n"
        f"人と商品はイラストです。\n音声：{r['credit']}\n\n#{tag} #節約 #買い物")


def publish(work: Path, slot: str = "skit") -> int:
    r = json.loads((work / "reel.json").read_text(encoding="utf-8"))
    base = os.environ["SITE_URL"].rstrip("/")
    if not base.startswith("https://"):
        raise SystemExit("skit: SITE_URL が正しくありません")
    d = rb.OUT / "ig" / r["day"]
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "reel.mp4", d / f"{slot}.mp4")
    meta = {"date": r["day"], "category": r["category"], "format": "skit", "season": "", "ask": "", "next": r.get("next_slug", ""), "caption": caption(r, "instagram"), "caption_tiktok": caption(r, "tiktok"),
            "video": f"{base}/ig/{r['day']}/{slot}.mp4"}
    (rb.OUT / f"ig/{slot}.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{slot}: {r['day']} {r['category']} を公開用に置きました")
    return 0


def _noise(sec: float, gain: float, decay: float, soft: float, rise: float = .002) -> list[int]:
    """自作の雑音の効果音。soft が小さいほどこもった音になる。毎回同じ音になるよう種を固定する。"""
    rnd, y, out = random.Random(7), 0.0, []
    for i in range(int(RATE * sec)):
        t = i / RATE
        y += soft * (rnd.uniform(-1, 1) - y)
        out.append(int(gain * 32767 * min(1, t / rise) * math.exp(-decay * t) * y))
    return out


def _tone(freqs: list[float], sec: float, gain: float, decay: float, drop: float = 0) -> list[int]:
    out = []
    for i in range(int(RATE * sec)):
        t = i / RATE
        v = sum(math.sin(2 * math.pi * f * (t - drop * t * t / 2)) + .3 * math.sin(4 * math.pi * f * (t - drop * t * t / 2)) for f in freqs) / len(freqs)
        out.append(int(gain * 32767 * min(1, t / .006) * math.exp(-decay * t) * v))
    return out


def sounds(at: dict) -> list[tuple[float, list[int]]]:
    """効果音と、取り調べ中の低い音の伴奏。どれも計算で作った音で、外部の音源は使わない。"""
    slam = [(0, _noise(.3, .55, 22, .35)), (0, _tone([70, 140], .4, .5, 12, .9))]
    ding = _pop([784, 1047, 1319], .12)
    twist = at["twist"]["start"]
    stamp = at["twist"].get("cut", twist + .95) + .35
    out = [(at["press"]["start"] - .02 + d, s) for d, s in slam]
    out += [(at["confess"]["voice_end"] - .75, _tone([233, 277], .5, .16, 5, .35)),                       # 白状: 下がる音
            (at["next"]["start"] + .1, _noise(.45, .22, 5, .12, .2)),                                    # 入れかわる風の音
            (at["reply"]["voice_end"] - 1.0, ding),                                                       # 答えの金額
            (twist - .02, _tone([110, 139, 165, 220], .9, .34, 4)), (twist - .02, _noise(.25, .3, 18, .5)),  # 驚き
            (stamp, _noise(.14, .5, 34, .3)), (stamp, _tone([180], .14, .35, 26, 1.5)),         # 「安い」のはんこ
            (at["site"]["start"] - .05, _pop([659, 988], .10)), (at["cta"]["voice_end"] - 1.0, _pop([1047, 1319], .08))]
    if "tease" in at:  # 予告: 扉が開く低い音と、心臓の音
        t0 = at["tease"]["start"]
        out += [(t0 - .05, _tone([73, 110], 1.1, .4, 3)), (t0 - .05, _noise(.5, .2, 6, .1, .15))]
        out += [(t0 + 1.0 + k * .95 + d, _tone([82], .16, g, 20, .8)) for k in range(int((at["tease"]["voice_end"] + .4 - t0 - 1) / .95) + 1) for d, g in ((0, .4), (.2, .28))]
    line, step, t, i = [146.8, 174.6, 196.0, 207.7, 220.0, 207.7, 196.0, 174.6], .36, .0, 0  # 低い弦を歩くように。スマホのスピーカーで聞こえる高さにする
    while t < twist - .5:  # 驚く直前に止めて、静けさを作る
        if not at["press"]["voice_end"] < t < at["confess"]["start"] + .2:
            out.append((t, _tone([line[i % 8]], .34, .09, 7)))
            if i % 2:
                out.append((t, _noise(.07, .05, 60, .9)))
        t, i = t + step, i + 1
    return out


def voicevox():
    """VOICEVOX で1せりふを話す関数を返す。"""
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

    vv = Path(os.environ["VV_DIR"])
    syn = Synthesizer(Onnxruntime.load_once(filename=str(next(vv.glob("ort/**/libvoicevox_onnxruntime.so*")))), OpenJtalk(str(next(vv.glob("dic/open_jtalk_dic*")))))
    for f in (rb.VVM, "0.vvm"):  # 0.vvm は四国めたん
        with VoiceModelFile.open(str(vv / "vvm" / f)) as m:
            syn.load_voice_model(m)

    def say(scene: str, k: int, who: str, text: str) -> list[int]:
        style, _, speed, tone, *pitch = VOICES[who]
        q = syn.create_audio_query_from_kana(fix_accent(syn.create_audio_query(text, style).kana), style)
        q.pitch_scale = pitch[0] if pitch else 0.0
        q.speed_scale, q.intonation_scale, q.output_sampling_rate, q.output_stereo = speed, tone, RATE, False
        if scene != "confess":
            for ph in q.accent_phrases:
                m = ph.pause_mora
                p = .9 if who == "det-" else PAUSE  # しみじみ言うせりふは、間を残す
                if isinstance(m, dict):  # 音声ソフトの版によって、辞書のときと部品のときがある
                    m["vowel_length"] *= p
                elif m:
                    m.vowel_length *= p
        q.pre_phoneme_length = q.post_phoneme_length = .05
        print(scene, q.kana)
        return _samples(syn.synthesis(q, style))
    return say


def voice(reel: dict, out: Path, fx=None, say=None) -> None:
    """せりふと効果音を合わせる。行の hold は「この行の始まりから次の行までの最短の秒数」、fx は効果音の作り方、say は声の作り方（ないときは VOICEVOX）。"""
    say = say or voicevox()
    track = [0] * int(RATE * .15)
    for ln in reel["lines"]:
        ln["start"] = round(len(track) / RATE, 3)
        track += [0] * int(RATE * ln.get("lead", 0))  # 先に絵を見せてから話す
        for k, (who, text) in enumerate(ln.get("segs") or [(ln["voice"], ln["say"])]):
            if k:
                track += [0] * int(RATE * ln.get("beat", BEAT))
                ln["cut"] = round(len(track) / RATE, 3)
            wav = say(ln["scene"], k, who, text)
            peak = max(map(abs, wav)) or 1  # 声ごとの大きさの差をそろえる
            track += [int(v * 22000 / peak) for v in wav]
        ln["voice_end"] = round(len(track) / RATE, 3)
        track += [0] * int(RATE * ln.get("gap", GAP.get(ln["scene"], .2)))
        track += [0] * max(0, int(RATE * (ln["start"] + ln.get("hold", 0))) - len(track))
    step = RATE // ENV_FPS
    env = [max(map(abs, track[i:i + step]), default=0) for i in range(0, len(track), step)]
    reel["env"] = [round(min(1, v / 16000), 2) for v in env]
    at = {ln["scene"]: ln for ln in reel["lines"]}
    for sec, wav in (fx or sounds)(at):
        p0 = max(0, int(sec * RATE))
        for i, v in enumerate(wav):
            if p0 + i >= len(track):
                break
            track[p0 + i] = max(-32768, min(32767, track[p0 + i] + v))
    reel["duration"] = round(len(track) / RATE, 3)
    with wave.open(str(out / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(track)}h", *track))


def load(cat: dict) -> dict | None:
    f = rb.ROOT / f"data/items/{cat['slug']}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else None


def save(reel: dict, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    voice(reel, out)
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"skit: 第{reel['no']}回 {reel['category']} {reel['duration']}秒 次は {reel.get("next_slug", "なし")}")
    return 0


def make(cats: list[dict], day: dt.date, out: Path, night: bool) -> bool:
    """その日の昼か夜の寸劇を作る。昼は夜の、夜は次の日の昼の商品を予告する。"""
    got = plan(cats, day, load)
    if len(got) <= night:
        print("::warning::寸劇に合う組み合わせがないため作りませんでした")
        return False
    cat, nxt = got[night], got[night + 1] if len(got) > night + 1 else None
    save(make_skit(cat, load(cat), day, nxt, night), out)
    return True


def main() -> int:
    slug, out = sys.argv[1], Path(sys.argv[2])
    if slug == "--publish":
        return publish(out)
    cats = json.loads((rb.ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    day = dt.datetime.now(rb.JST).date()
    if slug == "--daily":
        make(cats, day, out, "--night" in sys.argv)
        return 0
    cat = next(c for c in cats if c["slug"] == slug)
    reel = make_skit(cat, load(cat), day)
    if not reel:
        print("::warning::寸劇に合う組み合わせがないため作りませんでした")
        return 0
    return save(reel, out)


if __name__ == "__main__":
    sys.exit(main())
