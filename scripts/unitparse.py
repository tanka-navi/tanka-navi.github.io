"""商品名から総容量（g または ml）を読み取る。

読み取りに自信がない商品は None を返し、ランキングから外す。
誤った単価を載せるより、載せないほうが安全という方針。
"""
from __future__ import annotations

import math
import re
import unicodedata

_UNIT_FACTORS = {
    "kg": ("weight", 1000.0),
    "キロ": ("weight", 1000.0),
    "g": ("weight", 1.0),
    "グラム": ("weight", 1.0),
    "l": ("volume", 1000.0),
    "リットル": ("volume", 1000.0),
    "ℓ": ("volume", 1000.0),
    "ml": ("volume", 1.0),
    "cc": ("volume", 1.0),
}

_COUNTERS = r"(?:本|袋|個|缶|箱|パック|ケース|セット|入り?|p|pc|pcs|コ)"
_NUM = r"(\d+(?:\.\d+)?)"
_UNIT = r"(kg|キロ|ml|cc|l|ℓ|g|グラム|リットル)"
# 容量の直後に続く「×24本」「x2袋」を任意回数
_MULT = rf"(?:\s*[×x\*]\s*(\d+)\s*{_COUNTERS}?)"
_SIZE_RE = re.compile(rf"{_NUM}\s*{_UNIT}(?![a-wyz])((?:{_MULT})*)")
_MULT_RE = re.compile(rf"[×x\*]\s*(\d+)")
_TOTAL_RE = re.compile(rf"(?:計|合計|総量|総重量|総容量)\s*[:：]?\s*{_NUM}\s*{_UNIT}(?![a-wyz])")
# 容量と離れた位置にある「24本入」「2袋セット」
_COUNT_RE = re.compile(r"(\d+)\s*(?:本|袋|缶|個|パック|ケース|箱)\s*(?:入り?|セット|組)?")


def normalize(text: str) -> str:
    t = unicodedata.normalize("NFKC", text).lower()
    t = t.replace("✕", "×").replace("✖", "×").replace("ｘ", "x")
    t = t.replace(",", "")
    # 「1セット（1個×6）」は6個のこと
    t = re.sub(r"1セット\s*\(\s*1[個袋本箱]\s*[×x]\s*(\d+)\s*[個袋本箱]?\s*\)", r" \1個 ", t)
    # 「1・5kg」のように「・」を小数点として使う書き方
    t = re.sub(r"(\d)・(\d)", r"\1.\2", t)
    # 「お一人様2袋限り」「3個まで」などの購入制限は数量ではないので消す
    t = re.sub(r"(お一人様|おひとり様|お1人様|1人|一人)\s*\d+\s*\S{0,3}?\s*(限り|まで)", " ", t)
    t = re.sub(r"\d+\s*(個|点|袋|本|セット|ケース)\s*(限り|まで)", " ", t)
    return t


def _to_base(num: str, unit: str) -> tuple[str, float]:
    kind, factor = _UNIT_FACTORS[unit]
    return kind, float(num) * factor


def _resolve_counts(counts: set[int]) -> int | None:
    """商品名に出てくる個数が矛盾しないときだけ、総個数を返す。
    例: {48, 24, 2}（48本 = 24本×2ケース）→ 48、{10, 1}（1ケース10本）→ 10、{6, 10} → 判断できない"""
    c = set(counts)
    if len(c) > 1:
        c.discard(1)  # 「1ケース」「1袋」は数に影響しない
    if len(c) == 1:
        return c.pop()
    top = max(c)
    rest = sorted(c - {top})
    for i, a in enumerate(rest):
        for b in rest[i + 1:]:
            if a * b == top:
                return top
    return None


# 長さ・組数・枚数で比べる日用品。(1つ分の量の書き方, 1単位を内部の数にする倍率, 1つ分としてありえる範囲)
# 単価はどの種類も「内部の数 1000 あたり」で計算する。長さは100m、組は100組、枚は10枚がちょうど1000になる
PIECES = {
    "length": (r"(?:m|メートル)(?![a-z0-9²])", 10.0, (10, 400)),
    "pair": (r"組", 10.0, (50, 400)),
    "sheet": (r"枚(?!重ね|仕立|合わせ)", 100.0, (5, 1000)),
}
_PIECE_COUNTER = r"(?:ロール|巻(?!き)|r(?![a-z])|個|コ|パック|pk?(?![a-z])|袋|箱|ケース|セット|冊|束|本)"


def _parse_pieces(t: str, kind: str) -> tuple[float, int] | None:
    """「50m×12ロール×8パック（96ロール）」のような商品名から（1つ分の量, 個数）を返す。
    個数どうしの関係が商品名の中で確かめられないとき（「12ロール 6パック」など）は None。"""
    word, _, (lo, hi) = PIECES[kind]
    token = re.compile(rf"(?P<n>\d+(?:\.\d+)?)\s*(?:(?P<size>{word})|(?P<cnt>{_PIECE_COUNTER}))?")
    chains: list[tuple[list[float], list[float]]] = []  # 「×」でつながった数のまとまり
    end = None
    for m in token.finditer(t):
        linked = end is not None and re.fullmatch(r"\s*(?:入り?|巻き?|セット|パック)?\s*[×x\*]\s*", t[end:m.start()])
        if not m["size"] and not m["cnt"] and not linked:
            continue
        if not linked:
            chains.append(([], []))
        chains[-1][0 if m["size"] else 1].append(float(m["n"]))
        end = m.end()
    sizes = {s for c in chains for s in c[0]}
    values: set[int] = set()  # 商品名に出てくる個数と、「×」でつないだ積
    chain: set[int] = set()   # 「×」でつながった個数
    confirmed: set[int] = set()
    for ss, cs in chains:
        if len(ss) > 1 or any(c != int(c) or c <= 0 for c in cs):
            return None
        cs = [int(c) for c in cs if c != 1]
        if not cs:
            continue
        p = math.prod(cs)
        values.add(p)
        if len(cs) > 1:
            confirmed.add(p)
            chain |= set(cs)
    if not values or not sizes or len(confirmed) > 1:
        return None
    n = max(values)
    rest = values - {n}
    if confirmed:
        # 「×」の積がいちばん大きく、ほかの個数はその内訳に出てくるものだけ
        if n not in confirmed or rest - chain - {a * b for a in chain for b in chain}:
            return None
    elif rest and n not in {a * b for a in rest for b in rest if a != b}:
        return None
    if len(sizes) == 2:  # 「50m 4800m 96ロール」のように総量も書かれている
        small, big = sorted(sizes)
        if abs(small * n - big) > 1e-6:
            return None
        sizes = {small}
    if len(sizes) != 1:
        return None
    size = sizes.pop()
    return (size, n) if lo <= size <= hi and n <= 2000 else None


def piece_label(name: str, kind: str) -> str:
    """「75m×48ロール」のように、総量より分かりやすい書き方。"""
    got = _parse_pieces(normalize(name), kind) if kind in ("length", "pair") else None
    return f"{got[0]:g}{'m' if kind == 'length' else '組'}×{got[1]}{'ロール' if kind == 'length' else '個'}" if got else ""


def pack_label(name: str, kind: str, total: float) -> str:
    """「2L×6本」「500g×2袋」のように、1つの量と個数での書き方。商品名の数から総量ちょうどになる組が1つに決まるときだけ返す。"""
    if kind == "ml100":  # 内部の数は ml の10倍
        return pack_label(name, "volume", total / 10)
    t = normalize(name)
    sizes = {v for m in _SIZE_RE.finditer(t) for k, v in [_to_base(m.group(1), m.group(2))] if k == kind}
    counts = {int(n): word for n, word in re.findall(r"[×x\*]\s*(\d+)()", t)}
    counts.update({int(n): word for n, word in re.findall(r"(\d+)\s*(本|袋|缶|個|箱)", t)})
    found = [(v, n) for v in sizes for n in counts if n > 1 and abs(v * n - total) < 1e-6]
    if len(found) != 1:
        return ""
    v, n = found[0]
    big, small = ("kg", "g") if kind == "weight" else ("L", "ml")
    return f"{v / 1000:g}{big}×{n}{counts[n]}" if v >= 1000 else f"{v:g}{small}×{n}{counts[n]}"


# 「本体900ml+詰替800ml×4」「1kg×4袋+5L容器」のように、違う量や容器を足した商品は総量を決められない
_MIXED_SET_RE = re.compile(r"\d\s*(?:ml|l|kg|g)(?![a-wyz])[^+]*\+[^+]{0,8}?\d\s*(?:ml|l|kg|g)(?![a-wyz])", re.I)


_EACH_RE = re.compile(rf"各\s*{_NUM}\s*{_UNIT}(?![a-wyz])(?!\s*[×x\*]?\s*\d)")


def parse_single_pack(name: str) -> float | None:
    """「フェイスマスク 30枚入」のように、枚数が1種類だけで、個数やセットの書き方がない商品の枚数（内部の数）。"""
    t = normalize(name)
    sizes = {int(n) for n in re.findall(r"(\d+)\s*枚", t)}
    if len(sizes) != 1 or re.search(r"[×x*]\s*\d|\d\s*(?:個|袋|箱|点|種|セット|パック|ケース|ヶ|回分)|セット|まとめ買い", t):
        return None
    n = sizes.pop()
    ps = {int(x) for x in re.findall(r"(\d+)\s*p(?![a-z])", t)}
    return n * 100.0 if 5 <= n <= 1000 and ps <= {n} else None


def parse_total(name: str, kind: str) -> float | None:
    """商品名から総量を返す（weight→g, volume→ml, それ以外は PIECES の内部の数）。読み取れなければ None。"""
    if kind == "ml100":  # 化粧品は100mlあたりで比べる。100ml がちょうど内部の数 1000 になる
        ml = parse_total(name, "volume")
        return None if ml is None else round(ml * 10, 3)
    t = normalize(name)
    if kind in PIECES:
        got = _parse_pieces(t, kind)
        return round(got[0] * got[1] * PIECES[kind][1], 3) if got else None

    if _MIXED_SET_RE.search(t):
        return None
    # 「赤・青・金/各500g」は、何種類入っているかを数字から読めない
    if _EACH_RE.search(t):
        return None

    # 1) 「計10kg」のように合計が明記されていれば最優先
    totals = set()
    for m in _TOTAL_RE.finditer(t):
        k, v = _to_base(m.group(1), m.group(2))
        if k == kind:
            totals.add(round(v, 3))
    if len(totals) == 1:
        return totals.pop()
    if len(totals) > 1:
        return None

    # 2) 容量トークン（直後の掛け算込み）を集める
    candidates = []  # (total, has_multiplier, raw_size)
    for m in _SIZE_RE.finditer(t):
        k, v = _to_base(m.group(1), m.group(2))
        if k != kind or v <= 0:
            continue
        mult = 1
        tail = m.group(3) or ""
        for mm in _MULT_RE.finditer(tail):
            mult *= int(mm.group(1))
        candidates.append((round(v * mult, 3), mult > 1, round(v, 3)))

    if not candidates:
        return None

    explicit = {c[0] for c in candidates if c[1]}
    if len(explicit) == 1:
        total = explicit.pop()
        # 掛け算付きの値より大きい単独表記があれば矛盾の可能性 → 不採用
        others = {c[0] for c in candidates if not c[1]}
        if any(o > total for o in others):
            return None
        return total
    if len(explicit) > 1:
        return None

    sizes = {c[0] for c in candidates}
    if len(sizes) == 1:
        size = sizes.pop()
        # 3) 離れた位置の「24本入」などを1つだけ見つけたら掛ける
        counts = {int(m.group(1)) for m in _COUNT_RE.finditer(t)}
        counts.discard(0)
        if not counts:
            return size
        n = _resolve_counts(counts)
        if n is None:
            return None
        return round(size * n, 3) if n <= 200 else None

    # 4) 「15kg … 5kg 3袋」のように、総量と内訳が離れて書かれている場合。
    #    サイズが2種類で、離れた個数が1つだけあり、小さいサイズ×個数＝大きいサイズなら総量とみなす
    if len(sizes) == 2:
        small, big = sorted(sizes)
        counts = {int(m.group(1)) for m in _COUNT_RE.finditer(t)}
        if len(counts) == 1 and abs(small * counts.pop() - big) < 1e-6:
            return big
    # 5) それ以外（「選べる」など）→ 判断できないので不採用
    return None
