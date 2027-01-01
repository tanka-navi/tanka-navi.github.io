"""リール動画（縦 1080x1920・AI音声つき）の台本・音声・時間割を、その日のデータから作る。

使い方: python scripts/reel/build.py <カテゴリslug|--daily> <作業フォルダ>
  続けて node scripts/reel/render.mjs <作業フォルダ> で動画（reel.mp4）になる。
  --daily はその日の順番のカテゴリと型で作る（毎日）。
  最後に python scripts/reel/build.py --publish <作業フォルダ> で site/ig/ に置く（投稿は scripts/ig_publish.py --reel）。
環境変数 VV_DIR: VOICEVOX CORE の置き場所（ort/, dic/, vvm/<使う声のファイル>）。voicevox_core が必要。
ルール: 数値はすべて data/ の実データ（D08）。PR表記を常に表示。商品画像は使わない。
音声のクレジット「VOICEVOX:名前」を、動画とキャプションの両方に必ず書く（音声モデル利用規約）。
"""
from __future__ import annotations

import datetime as dt
import io
import json
import math
import os
import re
import shutil
import statistics
import struct
import sys
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ig_build import active, pick_category  # noqa: E402
from build import JST, OUT, ROOT, SEASONS, UNIT_LABEL, amount, price_chart, quiz, season_of, size_of, wakeari, with_pr  # noqa: E402

# 動画の声（運営者が30種類から選んだ、D54）。クレジットは動画と投稿文の両方に出る。
# 変えるときは「VOICEVOX:名前」と書けば商用で使える声だけにし（音声モデル利用規約）、daily.sh の vvm も同じ番号にする
VVM, STYLE_ID, SPEAKER = "15.vvm", 46, "小夜/SAYO"
SPEED, PITCH, VOLUME = 1.42, 0.0, 1.0
CREDIT = f"VOICEVOX:{SPEAKER}"
RATE = 48000
REEL_START = dt.date(2026, 12, 23)  # 通し番号の起点。12/24 から毎日投稿
READING = {"お米": "おこめ", "コーヒー豆・粉": "コーヒー", "鶏むね肉": "とりむねにく", "猫砂": "ねこずな",
           "野菜・トマトジュース": "野菜ジュースとトマトジュース"}  # 音声ソフトが読み間違える名前（お米→オベエ）
SPOKEN = {"weight": "いちキロ", "volume": "いちリットル", "length": "ひゃくメートル", "pair": "ひゃっくみ", "sheet": "じゅうまい", "ml100": "ひゃくミリ"}

# 音声ソフトが付けたアクセント（' の直前の音で下がる、/ は区切り）の直し。NHK式の読み方に合わせる（D55）
ACCENT = [(re.compile(a), b) for a, b in (
    (r"(イ|カッタ)/ノワ'", r"\1ノワ"),  # 「安い・のは」と切らない
    (r"ジュウ'(?=エン|/)", "ジュ'ウ"), (r"キュウ'(?=エン|キロ)", "キュ'ウ"), (r"セン'エン", "セ'ンエン"),
    (r"(?<![ァ-ヴー])ジュ'ウ/(?=[ニヨゴハロ])", "ジュウ"),  # 12・18 などをひと続きに読む
    (r"ナ'ナジュウ", "ナナ'ジュウ"), (r"ヨン'キロ", "ヨ'ンキロ"), (r"ジュッ'キロ", "ジュ'ッキロ"), (r"ロッ'キロ", "ロ'ッキロ"),
    (r"チュウオオチ'", "チュウオ'オチ"), (r"ト'リ/ムネ'ニ/ク'", "トリムネ'ニク"), (r"ネ'/コ'ズナ", "ネコズナ'"),
    (r"ショッキ'ヨオ/センザイ'", "ショッキヨオセ'ンザイ"), (r"ジュウナン'ザイ", "ジュウナ'ンザイ"), (r"タンサン'スイ", "タンサ'ンスイ"),
    (r"ワ'ケ/アリ'ヒンデ", "ワケアリヒンデ'"), (r"イチ'バン/", "イチバン'/"),
    (r"タ'ンカナビ", "タンカナ'ビ"),
    (r"_シテ'/イキマ'", "_シテイキマ'"), (r"_シテネ'", "_シテ'ネ"),
)]


def fix_accent(kana: str) -> str:
    for a, b in ACCENT:
        kana = a.sub(b, kana)
    return kana


# 最後の呼びかけ（運営者の指示、D43）。どの型でも同じ
# サイトへの案内（D57）。最安値は「比べた送料無料の商品の中で」なので、画面に必ずその注記を出す
SITE = ("site", "いまの最安値は、単価ナビで見つかるよ！プロフィールから、見てね。", "")
ENDING = ("cta", "これからも最安値を追求していきます。いいねと、フォローしてね！", "")
ASK = "これからも最安値を追求していきます。参考になったら、いいねとフォローをお願いします。\n\n"


def make_script(cat: dict, data: dict) -> dict | None:
    """台本と画面に出す数値。比較にならない日は None（作らない）。"""
    items, prices = data.get("items") or [], data.get("all_unit_prices") or []
    best: dict[int, dict] = {}  # 同じ値段の店が並ぶ日があるため、値段ごとに1件にして「安い値段の上位3つ」を出す
    for i in items:
        best.setdefault(round(i["unit_price"]), i)
    items = [best[p] for p in sorted(best)[:3]]
    if len(items) < 3 or len(prices) < 5:
        return None
    unit, per = UNIT_LABEL[cat["unit"]]
    say = SPOKEN[cat["unit"]]
    updated = dt.datetime.fromisoformat(data["updated"]).astimezone(JST)
    top = [
        {"price": round(i["unit_price"]), "total": size_of(i, cat["unit"]),
         "pay": i["price"], "shop": ("訳あり品・" if wakeari(i) else "") + i["shop"], "note": wakeari(i)}
        for i in items[:3]
    ]
    med = round(statistics.median(prices))
    off = round((1 - items[0]["unit_price"] / statistics.median(prices)) * 100)
    n, name = len(prices), cat["name"]
    nl = lambda x: "\n" + x["note"] if x["note"] else ""  # noqa: E731  注記は改行して、途中で折り返さない
    lines = [  # (場面, 読み上げ, 字幕)
        ("hook", f"{READING.get(name, name)}、{say}{med}円で、買ってない？", ""),
        ("count", f"送料無料の{n}商品を、{say}あたりで比べました。", f"送料無料の{n}商品を\n{per}の値段で比べました"),
        ("r3", f"3位、{top[2]['price']}円。", f"3位は {top[2]['price']:,}円{nl(top[2])}"),
        ("r2", f"2位、{top[1]['price']}円。", f"2位は {top[1]['price']:,}円{nl(top[1])}"),
        ("r1", f"いちばん安かったのは、{'訳あり品で、' if top[0]['note'] else ''}{top[0]['price']}円！", f"いちばん安かったのは {top[0]['price']:,}円{nl(top[0])}"),
        ("bar", f"中央値より、{off}パーセント安い計算です。", f"中央値 {med:,}円より\n{off}%安い計算です"),
        SITE,
        ENDING,
    ]
    return {"category": cat["slug"], "name": name, "unit": unit, "unit_key": cat["unit"], "per": per, "amount": amount(cat["unit"]), "count": n, "median": med, "off": off,
            "top": top, "date": f"{updated.month}月{updated.day}日", "credit": CREDIT,
            "lines": [{"scene": s, "say": a, "sub": b} for s, a, b in lines]}


def ask_variant(day: dt.date) -> str:
    """ランキングの冒頭の言い方を、出す回ごとに交互に変えて比べる（D57）。a=買ってない？ b=いくらで買ってる？"""
    return "b" if (reel_index(day) or 0) // 3 % 2 == 0 else "a"


def with_ask(reel: dict, variant: str) -> dict:
    if variant == "b":
        name = READING.get(reel["name"], reel["name"])
        say = reel["lines"][0]["say"].split("、")[-2].removesuffix(f"{reel['median']}円で")
        reel["lines"][0]["say"] = f"{name}、{say}の中央値は{reel['median']}円。あなたは、いくらで買ってる？"
    return {**reel, "ask": variant}


DETECTIVE_FROM = dt.date(2026, 12, 31)  # この日から、毎日の夜の早見表とランキングの出だしを刑事にする（D81）
CAST = {"det": (82, "青山龍星", 1.42, 1.55), "small": (76, "ずんだもん", 1.5, 1.2)}  # 刑事と商品の声。寸劇と同じ


def with_detective(reel: dict) -> dict:
    """早見表とランキングの出だしを、寸劇の刑事の問いかけに替える（D81）。中身と数字はそのまま。"""
    fmt = reel.get("format", "ranking")
    if fmt == "quiz":
        return reel
    name = READING.get(reel["name"], reel["name"])
    hook, body, *rest = reel["lines"]
    if fmt == "chart":
        row = reel["rows"][0]
        total, pay, size = row["total"], row["mid"], _spoken_size(row["total"])
        body = {**body, "say": body["say"].replace("じつはこれ、中央値。", f"いいえ。{size}{pay}円は、中央値。")}
    else:
        total, pay, size = reel["per"], reel["median"], SPOKEN[reel["unit_key"]]
        body = {**body, "say": f"いいえ。{name}{size}{pay}円は、中央値。{reel['count']}商品を、比べました。"}
    credit = "・".join([reel["credit"], *(f"VOICEVOX:{v[1]}" for v in CAST.values())])
    # 決めゼリフを最初の1秒に置く。値段は値札で見せ、読み上げは次の場面にまわす
    opening = [{**hook, "say": "お前、本当に安いのか？", "sub": "お前、本当に安いのか？", "voice": "det"},
               {"scene": "deny", "say": "安いですよ！", "sub": "安いですよ！", "voice": "small"}]
    return {**reel, "credit": credit, "ask": "", "lines": [*opening, body, *rest], "detective": {"total": total, "pay": pay}}


def detective_scene(reel: dict, track: list[int]) -> dict:
    """出だしの場面を skit.html で描くためのデータ。使わない場面は、始まらない時刻にしておく。"""
    (hook, deny), step = reel["lines"][:2], RATE // 30
    end = int(reel["lines"][2]["start"] * RATE)
    env = [round(min(1, max(map(abs, track[i:i + step]), default=0) / 16000), 2) for i in range(0, end, step)]
    side = {**reel["detective"], "price": reel["detective"]["pay"]}
    rest = [{"scene": s, "who": "", "say": "", "sub": "", "start": 9999, "voice_end": 9999} for s in ("press", "confess", "next", "reply", "twist", "site", "cta")]
    return {**{k: reel[k] for k in ("name", "per", "date", "credit", "count")}, **skit().look({"slug": reel["category"], "unit": reel["unit_key"]}),
            "format": "skit", "title": reel.get("series") or "値札の取り調べ", "no": 0, "side": {"small": side, "big": side}, "env": env + [0],
            "name": reel["name"].replace("豆・粉", ""), "lines": [{**hook, "who": "det"}, {**deny, "who": "small"}, *rest]}


def skit():
    """寸劇の部品（絵の選び方と効果音）。skit.py がこのファイルを読むので、使うときにだけ読む。"""
    import importlib.util
    spec = importlib.util.spec_from_file_location("reel_skit", Path(__file__).with_name("skit.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def _spoken_size(size: str) -> str:
    if "×" in size:  # 75m×48ロール
        a, b = size.split("×")
        return a.replace("m", "メートル").replace("組", "くみ") + b
    for a, b in (("kg", "キロ"), ("ml", "ミリリットル"), ("mL", "ミリリットル"), ("L", "リットル"), ("g", "グラム")):
        if size.endswith(a):
            return size[: -len(a)].replace(",", "") + b
    return size


def _short_pause(q, n: int, sec: float = .16) -> None:
    """n 番目（0から）の「、」の間を sec 秒にする。"""
    phrases = q.accent_phrases
    a = [x for x in phrases if x.pause_mora][n]
    if isinstance(a.pause_mora, dict):
        a.pause_mora["vowel_length"] = sec * SPEED
    else:
        a.pause_mora.vowel_length = sec * SPEED
    q.accent_phrases = phrases


def make_quiz(cat: dict, data: dict, day: dt.date) -> dict | None:
    """「どっちが安い？」の台本。冒頭＝意外性、中盤＝共感と問いかけ、最後＝役立つ計算（team/rules/sns-principles.md）。"""
    base, q = make_script(cat, data), quiz(data, day, cat.get("kinds"))
    if not base or not q:
        return None
    unit, per, name, say = base["unit"], base["per"], base["name"], SPOKEN[cat["unit"]]
    kana = {"A": "エー", "B": "ビー"}
    side = {k: {"price": round(q[k]["unit_price"]), "total": size_of(q[k], cat["unit"]),
                "pay": q[k]["price"], "shop": q[k]["shop"]} for k in "AB"}
    ok, ng = q["answer"], q["tag"]
    lines = [
        ("hook", f"{READING.get(name, name)}、{_spoken_size(side['A']['total'])}で{side['A']['pay']}円と、{_spoken_size(side['B']['total'])}で{side['B']['pay']}円。"
                 f"{say}で安いのは、どっち？", ""),
        ("think", "あなたなら、どっちを選ぶ？", f"値札が安いのは{ng}だけど…\nあなたなら、どっちを選ぶ？"),
        ("ans", f"正解は、{kana[ok]}！{say}、{side[ok]['price']}円です。", f"正解は{ok}！\n{per}{side[ok]['price']:,}円"),
        ("tip", f"値段わる{base['amount']}。これで比べられます。", f"買う前に「値段÷{base['amount']}」\nこれだけで比べられます"),
        SITE,
        ENDING,
    ]
    return {**base, "format": "quiz", "side": side, "answer": ok, "tag": ng,
            "lines": [{"scene": s, "say": a, "sub": b} for s, a, b in lines]}


def make_chart(cat: dict, data: dict) -> dict | None:
    """約10秒の「早見表」の台本。よく売られている量ごとに、安い値段と中央値を1画面で見せる。"""
    base = make_script(cat, data)
    if not base:
        return None
    c = price_chart(cat, data)
    if not c:
        return None
    rows, low, mid = c["rows"], c["low"], c["mid"]
    name = base["name"]
    lines = [
        ("hook", f"{READING.get(name, name)}、{_spoken_size(rows[0]['total'])}で{rows[0]['mid']}円。あなたは、安いと思う？", ""),
        ("sheet", f"じつはこれ、中央値。{_spoken_size(rows[0]['total'])}なら{rows[0]['low']}円、"
                  f"{_spoken_size(rows[1]['total'])}なら{rows[1]['low']}円までが、安い目安です。", ""),
        ("save", "保存して、買う前に見てくださいね。", ""),
        SITE,
        ENDING,
    ]
    return {**base, "format": "chart", "rows": rows, "low": round(low), "median": round(mid),
            "lines": [{"scene": s, "say": a, "sub": b} for s, a, b in lines]}


def shorten_chart(reel: dict) -> dict:
    """早見表の約15秒版。画面の表・注記はそのままで、読み上げだけを減らす（試作。--short を付けたときだけ使う）。"""
    hook, rows = reel["lines"][0], reel["rows"]
    lines = [("sheet", f"じつは、中央値。{rows[0]['low']}円までなら、安い目安です。"),
             ("site", "いまの最安値は、プロフィールの単価ナビで！"),
             ("cta", "これからも最安値を追求。いいねと、フォローしてね！")]
    return {**reel, "short": True, "lines": [hook] + [{"scene": s, "say": a, "sub": ""} for s, a in lines]}


def reel_index(day: dt.date) -> int | None:
    """投稿の通し番号。始める前の日は None。"""
    k = (day - REEL_START).days
    return k if k >= 0 else None


FORMATS = ("ranking", "quiz", "chart")


def pick_format(day: dt.date) -> str:
    """順位発表・どっちが安い？・早見表を順番に。3日で1周なので、同じ型が同じ曜日に偏らない。"""
    return FORMATS[(reel_index(day) or 0) % 3]


SEASON_START = dt.date(2026, 12, 26)
SERIES = "買う前の値段メモ"  # 12/26 を第1回とする続きもの（D48）


NIGHT_SKIT_FROM = dt.date(2026, 12, 31)  # この日から、夜の動画も寸劇まるごとにする（D86・D87）


def series_no(day: dt.date) -> int | None:
    n = (day - SEASON_START).days + 1
    return n if n >= 1 and day < NIGHT_SKIT_FROM else None


def pick_reel_category(cats: list[dict], day: dt.date) -> dict | None:
    """時期に合う商品を優先し、なければ順番に回す。直近5回と同じ商品、直近12回と同じ「商品×型」は出さない。"""
    k = reel_index(day)
    if k is None:
        return None
    done: list[str] = []
    pairs = [("rice", "ranking")]  # 12/22 の1本目
    for n in range(k + 1):  # 直近が何だったかは、最初の回から順にたどって求める
        date = REEL_START + dt.timedelta(days=n)
        usable = active(cats, date)
        keep = min(5, len(usable) - 2)
        if date >= SEASON_START:
            rest = [usable[(n + i) % len(usable)]["slug"] for i in range(len(usable))]
            wish = [s for s in (season_of(date) or {}).get("slugs", []) if s in rest] + rest
            done.append(next((s for s in wish if s not in done[-keep:] and (s, pick_format(date)) not in pairs[-12:]),
                             next(s for s in rest if s not in done[-keep:])))
            pairs.append((done[-1], pick_format(date)))
            continue
        avoid = {*done[-keep:], pick_category(cats, REEL_START + dt.timedelta(days=n))["slug"]}
        done.append(next(c["slug"] for i in range(len(usable)) if (c := usable[(n + i) % len(usable)])["slug"] not in avoid))
        pairs.append((done[-1], pick_format(date)))
    return next(c for c in cats if c["slug"] == done[-1])


WHERE = {"instagram": "いまの最安値のお店は、プロフィールのリンク（単価ナビ）から見られます。",
         "tiktok": "いまの最安値のお店は、単価ナビ（tanka-navi.github.io）で見られます。"}  # TikTok はリンクを置けないことがある


def make_quiz_caption(r: dict, sns: str) -> str:
    tag, u, s, ok, ng = r["name"].replace("豆・粉", ""), r["unit"], r["side"], r["answer"], r["tag"]
    return with_pr(
        f"{tag}、{r['per']}で安いのはどっち？\n\n"
        f"A　{s['A']['total']} {s['A']['pay']:,}円\nB　{s['B']['total']} {s['B']['pay']:,}円\n\n"
        f"値札が安いのは{ng}、{r['per']}で安いのは{ok}でした。\nA {s['A']['price']:,}円/{u}、B {s['B']['price']:,}円/{u}（{r['date']}時点）\n\n"
        f"買う前に「値段÷{r['amount']}」。覚えておくと、お店でもそのまま使えます。あとで見返せるように保存しておくと便利です。\n\n"
        "少しずつ買う派ですか？まとめ買い派ですか？コメントで教えてください。\n\n"
        f"{ASK}{WHERE[sns]}\n"
        "Yahoo!ショッピングの送料無料商品で計算しています。価格は変わるので、購入前に販売ページで確認してください。\n"
        "\n"
        f"音声：{r['credit']}\n\n#{tag.split()[0].replace('・', '')} #{tag.split()[0].replace('・', '')}比較 #節約"
    )


def make_chart_caption(r: dict, sns: str) -> str:
    tag = r["name"].replace("豆・粉", "")
    table = "\n".join(f"{x['total']}　安い {x['low']:,}円／中央値 {x['mid']:,}円" for x in r["rows"])
    return with_pr(
        f"{tag}{r['rows'][0]['total']}、{r['rows'][0]['mid']:,}円。あなたは安いと思いますか？\n\nじつはこれ、中央値です。安い目安はこちら。\n\n{table}\n\n"
        f"「安い」は、送料無料の{r['count']}商品を安い順に並べて、前から4分の1に入る値段です。"
        f"{r['per']}{r['low']:,}円、中央値は{r['median']:,}円として量をかけました（{r['date']}時点・Yahoo!ショッピング）。\n\n"
        "保存しておくと、買う前に見返せます。\n\n"
        f"{ASK}{WHERE[sns]}\n価格は変わるので、購入前に販売ページで確認してください。\n\n"
        f"音声：{r['credit']}\n\n#{tag.split()[0].replace('・', '')} #{tag.split()[0].replace('・', '')}比較 #節約"
    )


def make_caption(r: dict, sns: str = "instagram") -> str:
    text = _caption(r, sns)
    if r.get("next"):
        text = text.replace(ASK, f"次回は「{r['next']}」です。{ASK}")
    head = "\n".join(filter(None, [r.get("series"), r.get("season") and f"{r['season']}、値段の目安をまとめました。"]))
    if not head:
        return text
    first, _, rest = text.partition("\n")
    return f"{first}\n\n{head}\n{rest}"


def _caption(r: dict, sns: str) -> str:
    if r.get("format") == "chart":
        return make_chart_caption(r, sns)
    if r.get("format") == "quiz":
        return make_quiz_caption(r, sns)
    u, top = r["unit"], r["top"][0]
    tag = r["name"].replace("豆・粉", "")
    size = r["per"].removesuffix("あたり")
    first = f"{tag}、{size}いくらで買っていますか？中央値は{r['median']:,}円です。" if r.get("ask") == "b" else f"{tag}、{size}{r['median']:,}円で買ってない？"
    return with_pr(
        f"{first}\n\n"
        f"Yahoo!ショッピングの送料無料の{r['count']}商品を{r['per']}の値段で比べると、{r['date']}時点の最安は"
        f"{top['price']:,}円/{u}（{top['total']}・{top['pay']:,}円）{top['note']}。中央値{r['median']:,}円/{u}より{r['off']}%安い計算です。\n\n"
        f"{ASK}{WHERE[sns]}\n"
        "価格は変わるので、購入前に販売ページで確認してください。\n"
        "\n"
        f"音声：{r['credit']}\n\n"
        f"#{tag.split()[0].replace('・', '')} #{tag.split()[0].replace('・', '')}比較 #節約"
    )


def publish(work: Path) -> int:
    """できた動画を公開用フォルダに置き、投稿用のメタ情報を書く。"""
    r = json.loads((work / "reel.json").read_text(encoding="utf-8"))
    if r.get("format") == "skit":
        return skit().publish(work, "reel")
    d = OUT / "ig" / r["day"]
    d.mkdir(parents=True, exist_ok=True)
    shutil.copy(work / "reel.mp4", d / "reel.mp4")
    base = os.environ["SITE_URL"].rstrip("/")  # 空だと動画のURLが壊れるので必須にする
    if not base.startswith("https://"):
        raise SystemExit("reel: SITE_URL が正しくありません")
    meta = {"date": r["day"], "category": r["category"], "format": r.get("format", "ranking"), "season": r.get("season", ""), "ask": r.get("ask", ""), "caption": make_caption(r), "caption_tiktok": make_caption(r, "tiktok"),
            "video": f"{base}/ig/{r['day']}/reel.mp4"}
    (OUT / "ig/reel.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"reel: {r['day']} {r['category']} を公開用に置きました")
    return 0


def _samples(wav: bytes) -> list[int]:
    with wave.open(io.BytesIO(wav)) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, RATE), w.getparams()
        raw = w.readframes(w.getnframes())
    return list(struct.unpack(f"<{len(raw) // 2}h", raw))


def _pop(freqs: list[float], gain: float) -> list[int]:
    """自作の短い効果音（減衰する正弦波）。外部の音源は使わない。"""
    out = []
    for i in range(int(RATE * 0.45)):
        t = i / RATE
        v = sum(math.sin(2 * math.pi * f * (t - k * 0.07)) * math.exp(-11 * (t - k * 0.07))
                for k, f in enumerate(freqs) if t >= k * 0.07)
        out.append(int(gain * 32767 * min(1, t / 0.004) * v))
    return out


def main() -> int:
    slug, out = sys.argv[1], Path(sys.argv[2])
    if slug == "--publish":
        return publish(out)
    day = dt.datetime.now(JST).date()
    cats = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))["categories"]
    slug_daily = slug == "--daily"
    cat = pick_reel_category(cats, day) if slug_daily else next(c for c in cats if c["slug"] == slug)
    if not cat:
        print("reel: 今日は投稿日ではありません")
        return 0
    if slug_daily and day >= NIGHT_SKIT_FROM and skit().make(cats, day, out, True):
        return 0  # 寸劇に合う商品がない日だけ、下の今までの型で作る
    slug = cat["slug"]
    data = json.loads((ROOT / f"data/items/{slug}.json").read_text(encoding="utf-8"))
    # 3つの型を順番に出し、反応を比べる。--quiz / --chart / --ranking で指定もできる。作れない日は順位発表
    want = next((f for f in FORMATS if f"--{f}" in sys.argv), None) or pick_format(day)
    reel = {"quiz": lambda: make_quiz(cat, data, day), "chart": lambda: make_chart(cat, data),
            "ranking": lambda: None}[want]() or make_script(cat, data)
    if not reel:
        print("::warning::リール用のデータが足りないため作りませんでした")
        return 0
    from voicevox_core.blocking import Onnxruntime, OpenJtalk, Synthesizer, VoiceModelFile

    if reel.get("format", "ranking") == "ranking":
        reel = with_ask(reel, next((v for v in "ab" if f"--ask-{v}" in sys.argv), None) or ask_variant(day))
    if "--short" in sys.argv and reel.get("format") == "chart":
        reel = shorten_chart(reel)
    if "--detective" in sys.argv or slug_daily and day >= DETECTIVE_FROM:
        reel = with_detective(reel)
    reel["day"] = day.isoformat()
    if slug_daily and (n := series_no(day)):
        reel["series"] = f"{SERIES} 第{n}回"
        reel["next"] = pick_reel_category(cats, day + dt.timedelta(days=1))["name"].replace("豆・粉", "")
    s = season_of(day)
    reel["season"] = s["label"] if s and slug in s["slugs"] else ""
    out.mkdir(parents=True, exist_ok=True)
    vv = Path(os.environ["VV_DIR"])
    ort = Onnxruntime.load_once(filename=str(next(vv.glob("ort/**/libvoicevox_onnxruntime.so*"))))
    syn = Synthesizer(ort, OpenJtalk(str(next(vv.glob("dic/open_jtalk_dic*")))))
    with VoiceModelFile.open(str(vv / "vvm" / VVM)) as m:
        syn.load_voice_model(m)

    gap = {"hook": .35, "count": .3, "r3": .35, "r2": .45, "r1": .7, "bar": .5, "cta": 1.4,
           "qa": .2, "qb": .25, "think": 1.2, "ans": .9, "tip": .5, "sheet": .3, "save": .8, "site": .7}
    track: list[int] = [0] * int(RATE * .15)
    marks = []
    for ln in reel["lines"]:
        det = CAST.get(ln.get("voice"))
        sid = det[0] if det else STYLE_ID
        q = syn.create_audio_query_from_kana(fix_accent(syn.create_audio_query(ln["say"], sid).kana), sid)
        if reel.get("format") == "chart" and ln["scene"] == "hook" and not det:  # 商品名と量の間は、ほんの少しだけあける
            _short_pause(q, READING.get(reel["name"], reel["name"]).count("、"))
        q.speed_scale, q.pitch_scale, q.intonation_scale = det[2] if det else SPEED, PITCH, det[3] if det else 1.0
        q.volume_scale = VOLUME
        q.output_sampling_rate, q.output_stereo = RATE, False
        q.pre_phoneme_length = q.post_phoneme_length = 0.05
        ln["start"] = round(len(track) / RATE, 3)
        print(ln["scene"], q.kana)
        wav = _samples(syn.synthesis(q, sid))
        peak = max(map(abs, wav), default=0) or 1
        track += [int(v * 22000 / peak) for v in wav] if det else wav
        ln["voice_end"] = round(len(track) / RATE, 3)
        # 早見表は問いかけのあと、見た人が考える間を少しとる
        if reel.get("short"):
            gap |= {"sheet": .25, "site": .25, "cta": .5}
        track += [0] * int(RATE * ((.12 if ln["voice"] == "det" else .3) if det else (.35 if reel.get("short") else .8) if reel.get("format") == "chart" and ln["scene"] == "hook" else gap[ln["scene"]]))
        marks.append((ln["scene"], ln["start"]))
    for scene, start in marks:
        fx = {"r3": _pop([523], .10), "r2": _pop([659], .10), "r1": _pop([784, 1047, 1319], .10),
              "qa": _pop([523], .10), "qb": _pop([659], .10), "ans": _pop([784, 1047, 1319], .10)}.get(scene)
        for i, v in enumerate(fx or []):
            p = int(start * RATE) + i
            if p < len(track):
                track[p] = max(-32768, min(32767, track[p] + v))
    if reel.get("detective"):
        reel["scene0"] = detective_scene(reel, track)
        for i, v in enumerate(skit()._noise(.25, .45, 20, .35)):  # 場面が変わる音
            p = int((reel["lines"][2]["start"] - .12) * RATE) + i
            track[p] = max(-32768, min(32767, track[p] + v))
    if reel.get("detective"):
        del reel["lines"][1]  # 言い返す場面は出だし（scene0）の中だけで描く
    reel["duration"] = round(len(track) / RATE, 3)
    with wave.open(str(out / "voice.wav"), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(RATE)
        w.writeframes(struct.pack(f"<{len(track)}h", *track))
    (out / "reel.json").write_text(json.dumps(reel, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"reel: {slug} {reel['duration']}秒")
    return 0


if __name__ == "__main__":
    sys.exit(main())
