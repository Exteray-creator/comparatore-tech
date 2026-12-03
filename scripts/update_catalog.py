#!/usr/bin/env python3
"""Validate the curated catalog and refresh active eBay.it listings when configured."""

from __future__ import annotations

import base64
import hashlib
import json
import math
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
CURATED_PATH = ROOT / "data" / "curated.json"
LIVE_PATH = ROOT / "data" / "live_ebay.json"
STATUS_PATH = ROOT / "data" / "status.json"
EBAY_API = "https://api.ebay.com"
MARKETPLACE_ID = "EBAY_IT"
SEARCHES = (
    ("ThinkPad T14 laptop", "laptop", "ricondizionati-usati"),
    ("MacBook Air M1", "laptop", "ricondizionati-usati"),
    ("gaming PC RTX 5060", "desktop", "preassemblato-gaming"),
    ("gaming monitor 1440p 144Hz", "monitor", "gaming-qhd"),
)
REQUIRED_FIELDS = {
    "id",
    "title",
    "category",
    "subcategory",
    "platform",
    "condition",
    "price",
    "price_type",
    "url",
    "amazon_search_url",
    "ebay_search_url",
    "subito_search_url",
    "image_url",
    "specs",
    "pros",
    "cons",
    "score",
}
VALID_CATEGORIES = {"laptop", "desktop", "monitor", "periferiche"}
VALID_PLATFORMS = {"amazon", "ebay", "subito"}
VALID_CONDITIONS = {"nuovo", "ricondizionato", "usato"}


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def read_json(path: Path) -> Any:
    try:
        with path.open("r", encoding="utf-8") as file:
            return json.load(file)
    except (OSError, json.JSONDecodeError) as error:
        raise ValueError(f"Impossibile leggere JSON {path.relative_to(ROOT)}: {error}") from error


def write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_path = path.with_suffix(path.suffix + ".tmp")
    with temporary_path.open("w", encoding="utf-8", newline="\n") as file:
        json.dump(data, file, ensure_ascii=False, indent=2)
        file.write("\n")
    temporary_path.replace(path)


def validate_items(items: Any, source: str) -> list[dict[str, Any]]:
    if not isinstance(items, list):
        raise ValueError(f"{source}: atteso un array di prodotti")

    seen_ids: set[str] = set()
    for index, item in enumerate(items):
        label = f"{source}[{index}]"
        if not isinstance(item, dict):
            raise ValueError(f"{label}: atteso un oggetto")
        missing = REQUIRED_FIELDS - item.keys()
        if missing:
            raise ValueError(f"{label}: campi mancanti: {', '.join(sorted(missing))}")
        if not isinstance(item["id"], str) or not item["id"].strip():
            raise ValueError(f"{label}: id vuoto o non testuale")
        if item["id"] in seen_ids:
            raise ValueError(f"{label}: id duplicato {item['id']!r}")
        seen_ids.add(item["id"])
        if item["category"] not in VALID_CATEGORIES:
            raise ValueError(f"{label}: categoria non valida {item['category']!r}")
        if item["platform"] not in VALID_PLATFORMS:
            raise ValueError(f"{label}: piattaforma non valida {item['platform']!r}")
        if item["condition"] not in VALID_CONDITIONS:
            raise ValueError(f"{label}: condizione non valida {item['condition']!r}")
        if item["price_type"] not in {"indicativo", "live_api"}:
            raise ValueError(f"{label}: price_type non valido")
        price = item["price"]
        if isinstance(price, bool) or not isinstance(price, (int, float)) or not math.isfinite(price) or price <= 0:
            raise ValueError(f"{label}: prezzo deve essere un numero finito positivo")
        score = item["score"]
        if isinstance(score, bool) or not isinstance(score, (int, float)) or not 0 <= score <= 10:
            raise ValueError(f"{label}: score deve essere compreso tra 0 e 10")
        if not isinstance(item["subcategory"], str) or not item["subcategory"]:
            raise ValueError(f"{label}: sottocategoria vuota")
        if not isinstance(item["title"], str) or not item["title"].strip():
            raise ValueError(f"{label}: titolo vuoto")
        specs = item["specs"]
        if not isinstance(specs, dict) or len(specs) != 4 or any(
            not isinstance(key, str) or not key or not isinstance(value, str) or not value
            for key, value in specs.items()
        ):
            raise ValueError(f"{label}: specs deve contenere esattamente 4 coppie testuali")
        for field in ("pros", "cons"):
            if not isinstance(item[field], list) or not item[field] or any(
                not isinstance(entry, str) or not entry.strip() for entry in item[field]
            ):
                raise ValueError(f"{label}: {field} deve essere un array di testi non vuoti")
        for field in ("url", "amazon_search_url", "ebay_search_url", "subito_search_url"):
            if not isinstance(item[field], str) or not item[field].startswith(("https://", "assets/")):
                raise ValueError(f"{label}: {field} deve essere un URL HTTPS o un asset locale")
        if not isinstance(item["image_url"], str) or (
            item["image_url"] and not item["image_url"].startswith(("https://", "assets/"))
        ):
            raise ValueError(f"{label}: image_url deve essere HTTPS, un asset locale o vuoto")
        expected_searches = {
            "amazon_search_url": ("www.amazon.it", "/s", "k"),
            "ebay_search_url": ("www.ebay.it", "/sch/i.html", "_nkw"),
            "subito_search_url": (
                "www.subito.it",
                "/annunci-italia/vendita/informatica/",
                "q",
            ),
        }
        for field in ("url", *expected_searches):
            parsed = urllib.parse.urlparse(item[field])
            if parsed.scheme != "https" or parsed.username or parsed.password or parsed.fragment:
                raise ValueError(f"{label}: {field} deve essere HTTPS, senza credenziali o fragment")
            if field in expected_searches:
                host, path, query_key = expected_searches[field]
                query = urllib.parse.parse_qs(parsed.query)
                if (
                    parsed.hostname != host
                    or parsed.path != path
                    or set(query) != {query_key}
                    or not query[query_key][0].strip()
                ):
                    raise ValueError(f"{label}: {field} non valido o contiene parametri non consentiti")
        product_url = urllib.parse.urlparse(item["url"])
        expected_host = {"amazon": "www.amazon.it", "ebay": "www.ebay.it", "subito": "www.subito.it"}[item["platform"]]
        if product_url.hostname != expected_host:
            raise ValueError(f"{label}: url non corrisponde alla piattaforma {item['platform']}")
        product_query = urllib.parse.parse_qs(product_url.query)
        if item["platform"] == "amazon":
            valid_product_url = product_url.path == "/s" and set(product_query) == {"k"} and bool(product_query["k"][0].strip())
        elif item["platform"] == "subito":
            valid_product_url = (
                product_url.path == "/annunci-italia/vendita/informatica/"
                and set(product_query) == {"q"}
                and bool(product_query["q"][0].strip())
            )
        elif item["price_type"] == "live_api":
            valid_product_url = product_url.path.startswith("/itm/") and not product_query
        else:
            valid_product_url = (
                product_url.path == "/sch/i.html"
                and set(product_query) == {"_nkw"}
                and bool(product_query["_nkw"][0].strip())
            )
        if not valid_product_url:
            raise ValueError(f"{label}: url non valido o contiene parametri non consentiti")
    return items


def request_json(url: str, *, data: bytes | None = None, headers: dict[str, str] | None = None) -> Any:
    request = urllib.request.Request(url, data=data, headers=headers or {})
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        details = error.read(2048).decode("utf-8", errors="replace")
        raise RuntimeError(f"API eBay HTTP {error.code}: {details}") from error
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(f"Richiesta API eBay non riuscita: {error}") from error


def get_ebay_token(client_id: str, client_secret: str) -> str:
    credentials = base64.b64encode(f"{client_id}:{client_secret}".encode("utf-8")).decode("ascii")
    body = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "scope": "https://api.ebay.com/oauth/api_scope",
    }).encode("ascii")
    payload = request_json(
        f"{EBAY_API}/identity/v1/oauth2/token",
        data=body,
        headers={
            "Authorization": f"Basic {credentials}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Accept": "application/json",
        },
    )
    token = payload.get("access_token")
    if not isinstance(token, str) or not token:
        raise RuntimeError("OAuth eBay non ha restituito un access_token")
    return token


def clean_ebay_item_url(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != "https" or parsed.hostname not in {"www.ebay.it", "ebay.it"}:
        raise ValueError("La Browse API ha restituito un itemWebUrl eBay non valido")
    return urllib.parse.urlunsplit(("https", "www.ebay.it", parsed.path, "", ""))


def normalize_condition(raw: str) -> str:
    condition = raw.casefold()
    if "new" in condition or "nuovo" in condition:
        return "nuovo"
    if "refurbished" in condition or "ricondizionato" in condition or "remanufactured" in condition:
        return "ricondizionato"
    return "usato"


def live_item(summary: dict[str, Any], category: str, subcategory: str) -> dict[str, Any] | None:
    price_data = summary.get("price", {})
    try:
        price = float(price_data["value"])
    except (KeyError, TypeError, ValueError):
        return None
    if price <= 0 or price_data.get("currency") != "EUR":
        return None

    title = summary.get("title")
    item_url = summary.get("itemWebUrl")
    item_id = summary.get("itemId")
    if not isinstance(title, str) or not title or not isinstance(item_url, str) or not item_url.startswith("https://"):
        return None
    if not isinstance(item_id, str) or not item_id:
        return None

    end_date = summary.get("itemEndDate")
    if isinstance(end_date, str):
        try:
            if datetime.fromisoformat(end_date.replace("Z", "+00:00")) <= datetime.now(timezone.utc):
                return None
        except ValueError:
            pass

    condition = normalize_condition(str(summary.get("condition", "")))
    image = summary.get("image", {})
    image_url = image.get("imageUrl", "") if isinstance(image, dict) else ""
    seller = summary.get("seller", {})
    seller_name = seller.get("username", "Venditore eBay") if isinstance(seller, dict) else "Venditore eBay"
    safe_id = hashlib.sha256(item_id.encode("utf-8")).hexdigest()[:16]
    amazon_search = urllib.parse.urlencode({"k": title})
    search = urllib.parse.urlencode({"_nkw": title})
    subito = urllib.parse.urlencode({"q": title})
    return {
        "id": f"ebay-{safe_id}",
        "title": title,
        "category": category,
        "subcategory": subcategory,
        "platform": "ebay",
        "condition": condition,
        "price": round(price, 2),
        "price_type": "live_api",
        "url": clean_ebay_item_url(item_url),
        "amazon_search_url": f"https://www.amazon.it/s?{amazon_search}",
        "ebay_search_url": f"https://www.ebay.it/sch/i.html?{search}",
        "subito_search_url": f"https://www.subito.it/annunci-italia/vendita/informatica/?{subito}",
        "image_url": image_url if isinstance(image_url, str) and image_url.startswith("https://") else "",
        "specs": {
            "Prezzo": f"{price:.2f} EUR",
            "Condizione": condition.capitalize(),
            "Venditore": str(seller_name),
            "Marketplace": "eBay Italia",
        },
        "pros": ["Prezzo e disponibilità acquisiti da eBay"],
        "cons": ["Controllare descrizione, spedizione e condizioni dell'annuncio"],
        "score": 0,
    }


def fetch_ebay_items(token: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    seen_ids: set[str] = set()
    for query, category, subcategory in SEARCHES:
        params = urllib.parse.urlencode({
            "q": query,
            "limit": 25,
            "sort": "NEWLY_LISTED",
            "filter": "buyingOptions:{FIXED_PRICE}",
        })
        payload = request_json(
            f"{EBAY_API}/buy/browse/v1/item_summary/search?{params}",
            headers={
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
                "X-EBAY-C-MARKETPLACE-ID": MARKETPLACE_ID,
                "X-EBAY-C-ENDUSERCTX": "contextualLocation=country=IT,zip=00100",
            },
        )
        summaries = payload.get("itemSummaries", [])
        if not isinstance(summaries, list):
            raise RuntimeError("La Browse API eBay ha restituito itemSummaries non valido")
        for summary in summaries:
            if not isinstance(summary, dict):
                continue
            item = live_item(summary, category, subcategory)
            if item and item["id"] not in seen_ids:
                seen_ids.add(item["id"])
                items.append(item)
    return sorted(items, key=lambda item: item["id"])


def main() -> int:
    curated = validate_items(read_json(CURATED_PATH), "curated.json")
    live_data = read_json(LIVE_PATH) if LIVE_PATH.exists() else {"updated_at": None, "items": []}
    if (
        not isinstance(live_data, dict)
        or "updated_at" not in live_data
        or (live_data["updated_at"] is not None and not isinstance(live_data["updated_at"], str))
        or not isinstance(live_data.get("items"), list)
    ):
        raise ValueError("live_ebay.json deve contenere updated_at e un array items")
    cached_live = validate_items(live_data["items"], "live_ebay.json")
    if any(item["platform"] != "ebay" or item["price_type"] != "live_api" for item in cached_live):
        raise ValueError("live_ebay.json accetta solo annunci eBay con price_type live_api")

    client_id = os.environ.get("EBAY_CLIENT_ID", "").strip()
    client_secret = os.environ.get("EBAY_CLIENT_SECRET", "").strip()
    if client_id and client_secret:
        token = get_ebay_token(client_id, client_secret)
        fresh_items = fetch_ebay_items(token)
        fresh_items = validate_items(fresh_items, "annunci eBay appena acquisiti")
        if fresh_items != sorted(cached_live, key=lambda item: item["id"]) or not live_data.get("updated_at"):
            live_updated_at = utc_now()
            live_data = {"updated_at": live_updated_at, "items": fresh_items}
            write_json(LIVE_PATH, live_data)
            live_items = fresh_items
        else:
            live_updated_at = live_data["updated_at"]
            live_items = cached_live
        refresh_state = "aggiornato"
    else:
        live_items = cached_live
        live_updated_at = live_data.get("updated_at")
        refresh_state = "segreti eBay assenti; uso la cache disponibile"

    all_items = curated + live_items
    category_counts = dict(sorted(Counter(item["category"] for item in all_items).items()))
    platform_counts = dict(sorted(Counter(item["platform"] for item in all_items).items()))
    condition_counts = dict(sorted(Counter(item["condition"] for item in all_items).items()))
    catalog_hash = hashlib.sha256(
        json.dumps(all_items, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    previous_status = read_json(STATUS_PATH) if STATUS_PATH.exists() else {}
    if not isinstance(previous_status, dict):
        previous_status = {}
    status_changed = (
        previous_status.get("catalog_hash") != catalog_hash
        or previous_status.get("category_counts") != category_counts
        or previous_status.get("platform_counts") != platform_counts
        or previous_status.get("condition_counts") != condition_counts
        or previous_status.get("live_refresh") != refresh_state
    )
    status = {
        "updated_at": utc_now() if status_changed else previous_status.get("updated_at", utc_now()),
        "curated_count": len(curated),
        "live_count": len(live_items),
        "total_count": len(all_items),
        "category_counts": category_counts,
        "platform_counts": platform_counts,
        "condition_counts": condition_counts,
        "live_updated_at": live_updated_at,
        "live_refresh": refresh_state,
        "catalog_hash": catalog_hash,
    }
    if status != previous_status:
        write_json(STATUS_PATH, status)
    print(
        f"Catalogo valido: {len(curated)} prodotti curati, "
        f"{len(live_items)} annunci eBay live; stato aggiornato."
    )
    if refresh_state != "aggiornato":
        print(f"Aggiornamento eBay non eseguito: {refresh_state}.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (ValueError, RuntimeError) as error:
        print(f"Errore aggiornamento catalogo: {error}", file=sys.stderr)
        raise SystemExit(1)
