"""販売先（ショッピングモール）ごとの公式API呼び出しと、共通形式への変換。

共通形式の商品:
  code, name, price, free_shipping(bool), url, image, review_avg, review_count, point_rate, shop
"""
from __future__ import annotations

import html
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request


def _get_json(url: str, headers: dict | None = None) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "tanka-navi/1.0", **(headers or {})})
    waits = (20, 40, 60)  # 回数制限（429）は1分ほど続くことがあるので、長めに待って取り直す（2026-12-22の実行で確認）
    for attempt in range(len(waits) + 1):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")[:300]
            if e.code == 429 and attempt < len(waits):
                time.sleep(waits[attempt])
                continue
            if e.code == 404:
                return {}
            raise RuntimeError(f"API error {e.code}: {detail}") from None
    return {}


def clean_name(name: str) -> str:
    """商品名に混ざった HTML の記号やタグ（&amp; や <br>）を、ふつうの文字に直す。"""
    return re.sub(r"\s+", " ", re.sub(r"</?[a-zA-Z][^<>]*>", " ", html.unescape(name))).strip()


class Yahoo:
    """Yahoo!ショッピング 商品検索（v3）。
    仕様: https://developer.yahoo.co.jp/webapi/shopping/v3/itemsearch.html
    環境変数: YAHOO_APP_ID（Client ID、必須）, YAHOO_VC_AFFILIATE_ID（バリューコマースのアフィリエイトID、任意）
    """

    name = "Yahoo!ショッピング"
    required_env = ("YAHOO_APP_ID",)
    endpoint = "https://shopping.yahooapis.jp/ShoppingWebService/V3/itemSearch"
    # (並び順, 開始位置)。利用制限は1クエリー/秒だが、1.2秒間隔でも回数制限にかかったため2秒空ける
    main_combos = (("-score", 1), ("-score", 51), ("-review_count", 1))
    sub_combos = (("-score", 1), ("-review_count", 1))
    interval = 2.0

    def search(self, keyword: str, combo: tuple) -> list[dict]:
        sort, start = combo
        params = {
            "appid": os.environ["YAHOO_APP_ID"],
            "query": keyword,
            "results": "50",
            "start": str(start),
            "sort": sort,
            "in_stock": "true",
            "shipping": "free",
            "condition": "new",
            "image_size": "146",
        }
        aff = os.environ.get("YAHOO_VC_AFFILIATE_ID")
        if aff:
            params["affiliate_type"] = "vc"
            params["affiliate_id"] = aff
        body = _get_json(self.endpoint + "?" + urllib.parse.urlencode(params))
        return [self.normalize(h) for h in body.get("hits", [])]

    @staticmethod
    def normalize(h: dict) -> dict:
        img = (h.get("exImage") or {}).get("url") or (h.get("image") or {}).get("medium") or ""
        review = h.get("review") or {}
        point = h.get("point") or {}
        return {
            "code": h.get("code") or "",
            "name": clean_name(h.get("name") or ""),
            "price": int(h.get("price") or 0),
            # 送料条件コード 2:送料無料（3:条件付き送料無料は、条件次第で送料がかかるため対象外）
            "free_shipping": (h.get("shipping") or {}).get("code") == 2,
            "url": h.get("url") or "",
            "image": img,
            "review_avg": float(review.get("rate") or 0),
            "review_count": int(review.get("count") or 0),
            "point_rate": int(point.get("lyLimitedBonusTimes") or 0),
            "shop": (h.get("seller") or {}).get("name") or "",
        }


class Rakuten:
    """楽天市場 商品検索API（保留中：D21）。
    環境変数: RAKUTEN_APP_ID, RAKUTEN_ACCESS_KEY（必須）, RAKUTEN_AFFILIATE_ID（任意）
    """

    name = "楽天市場"
    required_env = ("RAKUTEN_APP_ID", "RAKUTEN_ACCESS_KEY")
    endpoint = os.environ.get(
        "RAKUTEN_ENDPOINT", "https://openapi.rakuten.co.jp/ichibams/api/IchibaItem/Search/20220601"
    )
    main_combos = (("standard", 1), ("standard", 2), ("-reviewCount", 1))
    sub_combos = (("standard", 1), ("-reviewCount", 1))
    interval = 1.2

    def search(self, keyword: str, combo: tuple) -> list[dict]:
        sort, page = combo
        params = {
            "applicationId": os.environ["RAKUTEN_APP_ID"],
            "accessKey": os.environ["RAKUTEN_ACCESS_KEY"],
            "format": "json",
            "formatVersion": "2",
            "keyword": keyword,
            "hits": "30",
            "page": str(page),
            "sort": sort,
            "availability": "1",
            "imageFlag": "1",
        }
        aff = os.environ.get("RAKUTEN_AFFILIATE_ID")
        if aff:
            params["affiliateId"] = aff
        headers = {}
        site = os.environ.get("SITE_URL", "").rstrip("/")
        if site:  # 2026年の仕様変更で Referer が必要とされる
            headers["Referer"] = site + "/"
        body = _get_json(self.endpoint + "?" + urllib.parse.urlencode(params), headers)
        return [self.normalize(h) for h in body.get("Items", [])]

    @staticmethod
    def normalize(it: dict) -> dict:
        imgs = it.get("mediumImageUrls") or []
        img = ""
        if imgs:
            first = imgs[0]
            img = first.get("imageUrl", "") if isinstance(first, dict) else str(first)
            img = img.replace("?_ex=128x128", "?_ex=200x200")
        return {
            "code": it.get("itemCode") or "",
            "name": it.get("itemName") or "",
            "price": int(it.get("itemPrice") or 0),
            "free_shipping": it.get("postageFlag") == 0,
            "url": it.get("affiliateUrl") or it.get("itemUrl") or "",
            "image": img,
            "review_avg": float(it.get("reviewAverage") or 0),
            "review_count": int(it.get("reviewCount") or 0),
            "point_rate": int(it.get("pointRate") or 0),
            "shop": it.get("shopName") or "",
        }


PROVIDERS = {"yahoo": Yahoo, "rakuten": Rakuten}


def get(name: str):
    return PROVIDERS[name]()
