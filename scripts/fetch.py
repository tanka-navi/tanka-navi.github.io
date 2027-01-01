"""販売先の公式APIから商品を取得し、単価ランキングを data/ に保存する。

販売先は config/categories.json の site.marketplace で選ぶ（yahoo / rakuten）。
必要な環境変数は scripts/providers.py の各クラスを参照（GitHub の Secrets に登録する）。
"""
from __future__ import annotations

import datetime as dt
import json
import os
import re
import statistics
import sys
import time
from pathlib import Path

import providers
from claims import GROUPS, strip_claims
from unitparse import normalize, parse_single_pack, parse_total, piece_label

ROOT = Path(__file__).resolve().parents[1]
JST = dt.timezone(dt.timedelta(hours=9))
RANK_SIZE = 30
# 1つだけ買うと送料がかかる・ほかの商品と一緒でないと買えない商品。送料無料の値段として比べられない
CONDITIONAL = re.compile("円以上で(?:送料|注文|購入)|(?:あわせ|合わせ|合せ)買い|条件付き?送料")
OUTLIER_RATIO = 0.2  # カテゴリごとに config の outlier_ratio で変更できる（0で無効）


def keep_most_reviewed(items: list[dict], key) -> list[dict]:
    """key が同じ商品の中で、レビュー件数がいちばん多い1件だけを残す。並び順は変えない。"""
    best: dict[tuple, dict] = {}
    for x in items:
        if (k := key(x)) not in best or x["review_count"] > best[k]["review_count"]:
            best[k] = x
    return [x for x in items if best[key(x)] is x]


def build_ranking(cat: dict, items: list[dict]) -> tuple[list[dict], dict]:
    """共通形式の商品リストから、単価の安い順のランキングを作る。"""
    seen = set()
    ranked = []
    stats = {"fetched": len(items), "ng": 0, "unparsed": 0, "postage": 0, "out_of_range": 0}
    for it in items:
        code = it.get("code")
        if not code or code in seen:
            continue
        seen.add(code)
        name = it.get("name", "")
        norm = normalize(name)
        if any(normalize(w) in norm for w in cat["ng_words"]):
            stats["ng"] += 1
            continue
        if CONDITIONAL.search(norm):
            stats["conditional"] = stats.get("conditional", 0) + 1
            continue
        # カテゴリ外の商品（例：お米の検索に出てくる鳥の餌）を除くため、必須の語を含むものだけにする
        if cat.get("must_include") and not any(normalize(w) in norm for w in cat["must_include"]):
            stats["off_category"] = stats.get("off_category", 0) + 1
            continue
        if cat.get("require") and not any(normalize(w) in norm for w in cat["require"]):
            stats["off_category"] = stats.get("off_category", 0) + 1
            continue
        # 送料無料でない商品は、実際の単価が分からないので除外
        if not it.get("free_shipping"):
            stats["postage"] += 1
            continue
        total = parse_total(name, cat["unit"])
        if cat.get("single"):
            total = parse_single_pack(name) or total
        if total is None:
            stats["unparsed"] += 1
            stats.setdefault("unparsed_samples", [])
            if len(stats["unparsed_samples"]) < cat.get("samples", 15):
                stats["unparsed_samples"].append(name[:120])
            continue
        if not (cat["min_total"] <= total <= cat["max_total"]):
            stats["out_of_range"] += 1
            continue
        price = int(it.get("price") or 0)
        if price <= 0 or not it.get("url"):
            continue
        ranked.append(
            {
                "code": code,
                "name": strip_claims(name) if cat.get("group") in GROUPS else name,  # 量と種類を読み取った後で外す
                "shop": it.get("shop", ""),
                "price": price,
                "total": total,
                **({"label": label} if (label := piece_label(name, cat["unit"])) else {}),
                "unit_price": round(price / (total / 1000.0), 1),  # 円/kg または 円/L
                "url": it["url"],
                "image": it.get("image", ""),
                "review_avg": float(it.get("review_avg") or 0),
                "review_count": int(it.get("review_count") or 0),
                "point_rate": int(it.get("point_rate") or 0),
            }
        )
    ranked.sort(key=lambda x: (x["unit_price"], -x["review_count"]))
    # 同じ店の同じ価格・容量の出品と、別の店の同じ商品名・価格・容量の出品（D56）は、レビューの多い1件だけ残す
    deduped = keep_most_reviewed(ranked, lambda x: (x["shop"], x["price"], x["total"]))
    deduped = keep_most_reviewed(deduped, lambda x: ("".join(normalize(x["name"]).split()), x["price"], x["total"]))
    stats["duplicates"] = len(ranked) - len(deduped)
    # 中央値の2割未満の単価は容量の読み間違いの可能性が高いので、載せずに記録だけ残す
    ratio = cat.get("outlier_ratio", OUTLIER_RATIO)
    if ratio and len(deduped) >= 10:
        med = statistics.median(x["unit_price"] for x in deduped)
        outliers = [x for x in deduped if x["unit_price"] < med * ratio]
        if outliers:
            stats["outliers"] = len(outliers)
            stats["outlier_samples"] = [f'{x["unit_price"]:.0f}円 {x["name"][:100]}' for x in outliers[:10]]
            deduped = [x for x in deduped if x["unit_price"] >= med * ratio]
    # 日用品は「パック数の読み落とし」で高く出ることがあるので、中央値から離れすぎたものも外す
    if (high := cat.get("outlier_high")) and len(deduped) >= 10:
        med = statistics.median(x["unit_price"] for x in deduped)
        stats["outliers_high"] = [f'{x["unit_price"]:.0f}円 {x["name"][:100]}' for x in deduped if x["unit_price"] > med * high][:20]
        deduped = [x for x in deduped if x["unit_price"] <= med * high]
    return deduped, stats


def select_sub(items: list[dict], sub: dict) -> list[dict]:
    """サブページの条件（含む語・除外語・総量）で絞り込む。"""
    out = []
    for it in items:
        name = normalize(it["name"])
        if sub.get("include") and not any(normalize(w) in name for w in sub["include"]):
            continue
        if sub.get("exclude") and any(normalize(w) in name for w in sub["exclude"]):
            continue
        if "total" in sub and abs(it["total"] - sub["total"]) > 1e-6:
            continue
        if "min_total" in sub and it["total"] < sub["min_total"]:
            continue
        if "max_total" in sub and it["total"] > sub["max_total"]:
            continue
        if it.get("review_avg", 0) < sub.get("min_review_avg", 0):
            continue
        if it.get("review_count", 0) < sub.get("min_review_count", 0):
            continue
        out.append(it)
    if sub.get("sort") == "review_count":
        # 件数が同じなら単価の安い順（items は単価順なので安定ソートで保たれる）
        out = sorted(out, key=lambda x: -x.get("review_count", 0))
    return out[:RANK_SIZE]


BUDGETS = (1000, 2000, 3000)  # 1回の支払い額の上限（円）


def pick_budget(ranked: list[dict]) -> dict[str, dict]:
    """支払い額の上限ごとに、単価がいちばん安い商品を1件ずつ選ぶ。ranked は単価の安い順。買えるものがない上限は入れない。"""
    picks = {str(b): next((x for x in ranked if x["price"] <= b), None) for b in BUDGETS}
    return {b: x for b, x in picks.items() if x}


def small_data(ranked: list[dict], small: dict) -> dict:
    """少量買いページの材料。載せるのは30件までなので、件数と中央値はここで全件から計算しておく。"""
    prices = [x["unit_price"] for x in ranked if x["total"] <= small["max_total"]]
    return {"budget": pick_budget(ranked), "small": {"count": len(prices), "median": statistics.median(prices) if prices else None}}


def main() -> int:
    config = json.loads((ROOT / "config/categories.json").read_text(encoding="utf-8"))
    provider = providers.get(config["site"].get("marketplace", "yahoo"))
    for var in provider.required_env:
        if not os.environ.get(var):
            # キー登録前でもサイトの枠組みは公開できるよう、失敗扱いにしない
            print(f"::warning::{var} が未設定のため、商品の取得をスキップしました")
            return 0

    now = dt.datetime.now(JST)
    today = now.strftime("%Y-%m-%d")
    out_dir = ROOT / "data/items"
    out_dir.mkdir(parents=True, exist_ok=True)
    history_path = ROOT / "data/history.json"
    history = json.loads(history_path.read_text(encoding="utf-8")) if history_path.exists() else {}
    stats_path = ROOT / "data/stats.json"
    all_stats = json.loads(stats_path.read_text(encoding="utf-8")) if stats_path.exists() else {}
    vc = config["site"].get("valuecommerce") or {}
    if vc.get("sid") and vc.get("pid"):
        # API仕様で確認済みの形式（2026-12-18の実行で、URLがアフィリエイトリンクになることを確認）
        # ワークフローは未登録のSecretを空文字で渡すため、空なら設定ファイルの値を使う
        if not os.environ.get("YAHOO_VC_AFFILIATE_ID"):
            os.environ["YAHOO_VC_AFFILIATE_ID"] = (
                f"//ck.jp.ap.valuecommerce.com/servlet/referral?sid={vc['sid']}&pid={vc['pid']}&vc_url=")
    day_stats = {"_marketplace": provider.name}

    def search(kw: str, combos) -> list[dict]:
        got: list[dict] = []
        for combo in combos:
            try:
                got += provider.search(kw, combo)
            except RuntimeError as e:
                print(f"{kw} {combo}: {e}", file=sys.stderr)
            time.sleep(provider.interval)
        return got

    # drafts は公開前の下書き。データだけ集め、中身を確かめてから categories に移す（サイトとSNSには出ない）
    drafts = config.get("drafts", [])
    if "--drafts" in sys.argv:  # 下書きだけを取り直す。その日のほかの記録は残す
        day_stats = {**all_stats.get(today, {}), **day_stats}
        config["categories"] = []
    for cat in config["categories"] + drafts:
        items: list[dict] = []
        for kw in cat["keywords"]:
            items += search(kw, provider.main_combos)
        for sub in cat.get("subpages", []):
            if sub.get("keyword"):  # ないものは、集めた商品から選ぶだけ
                items += search(sub["keyword"], provider.sub_combos)
        small = cat.get("small")
        if small:
            items += search(small["keyword"], provider.sub_combos)
        ranked, stats = build_ranking(cat, items)
        subs = {sub["slug"]: select_sub(ranked, sub)
                for sub in cat.get("subpages", []) + config["site"].get("rankings", [])}
        if small:
            subs["shoryo"] = select_sub(ranked, {"max_total": small["max_total"]})
            stats["shoryo"] = sum(x["total"] <= small["max_total"] for x in ranked)
        stats["ranked"] = len(ranked)
        stats["affiliate_links"] = sum(1 for x in ranked if "valuecommerce" in x["url"] or "hb.afl.rakuten" in x["url"])
        stats["subpages"] = {k: len(v) for k, v in subs.items()}
        day_stats[cat["slug"]] = stats
        print(f"[{cat['slug']}] fetched={stats['fetched']} ranked={len(ranked)} unparsed={stats['unparsed']} subs={stats['subpages']}")
        if not ranked:
            print(f"[{cat['slug']}] 0件のため前回データを維持します", file=sys.stderr)
            continue
        (out_dir / f"{cat['slug']}.json").write_text(
            json.dumps(
                {"updated": now.isoformat(), "marketplace": provider.name, "pool_size": len(ranked),
                 "items": ranked if cat in drafts else ranked[:RANK_SIZE], "all_unit_prices": [x["unit_price"] for x in ranked], "sub": subs,
                 **(small_data(ranked, small) if small else {})},
                ensure_ascii=False, indent=1),
            encoding="utf-8",
        )
        history.setdefault(cat["slug"], {})[today] = ranked[0]["unit_price"]
        for k, v in subs.items():
            if v:
                history.setdefault(f"{cat['slug']}/{k}", {})[today] = min(x["unit_price"] for x in v)

    total = sum(v.get("ranked", 0) for k, v in day_stats.items() if isinstance(v, dict))
    aff = sum(v.get("affiliate_links", 0) for k, v in day_stats.items() if isinstance(v, dict))
    has_id = bool(os.environ.get("YAHOO_VC_AFFILIATE_ID") or os.environ.get("RAKUTEN_AFFILIATE_ID"))
    print(f"affiliate: id_set={has_id} links={aff}/{total}")
    if not has_id:
        print("::warning::アフィリエイトIDが未設定のため、リンクは通常URLです（報酬は発生しません）")
    elif total and aff == 0:
        print("::warning::アフィリエイトIDは設定済みですが、アフィリエイトURLになっていません。IDの形式を確認してください")
    all_stats[today] = day_stats
    for old in sorted(all_stats)[:-60]:
        del all_stats[old]
    stats_path.write_text(json.dumps(all_stats, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    history_path.write_text(json.dumps(history, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
