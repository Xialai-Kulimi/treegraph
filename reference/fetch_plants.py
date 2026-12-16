#!/usr/bin/env python3
"""Scrape NTUST campus plant guide pages and enrich with TaiCOL, Wikidata, and iNaturalist."""

from __future__ import annotations

import csv
import json
import re
import time
from html import unescape
from pathlib import Path
from typing import Any
from urllib.parse import urljoin

import requests

ENTRY_URL = "https://www.general.ntust.edu.tw/p/412-1054-7458.php?Lang=zh-tw"
BASE_URL = "https://www.general.ntust.edu.tw"
USER_AGENT = "ntust-dmkd-course-project/0.1"

TAI_COL_TAXON_URL = "https://api.taicol.tw/v2/taxon"
TAI_COL_HIGHER_TAXA_URL = "https://api.taicol.tw/v2/higherTaxa"
WIKIDATA_SPARQL_URL = "https://query.wikidata.org/sparql"
INAT_HISTOGRAM_URL = "https://api.inaturalist.org/v1/observations/histogram"
INAT_TAXA_URL = "https://api.inaturalist.org/v1/taxa"

ENRICHED_COLUMNS = [
    "site_chinese_name",
    "site_scientific_name",
    "page_url",
    "taicol_id",
    "accepted_name",
    "name_author",
    "chinese_name",
    "alt_names",
    "synonyms",
    "genus",
    "genus_zh",
    "family",
    "family_zh",
    "order",
    "order_zh",
    "alien_type",
    "is_endemic",
    "iucn",
    "redlist",
    "wikidata_qid",
    "wikidata_label_zh",
    "uses",
    "gbif_id",
    "inat_id",
    "flowering_months",
    "flowering_counts",
    "match_note",
]


class RateLimiter:
    """Enforce a minimum interval between requests per logical API bucket."""

    def __init__(self) -> None:
        self._last_call: dict[str, float] = {}

    def wait(self, bucket: str, min_interval: float) -> None:
        now = time.monotonic()
        last = self._last_call.get(bucket)
        if last is not None:
            elapsed = now - last
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
        self._last_call[bucket] = time.monotonic()


def request_with_retry(
    session: requests.Session,
    limiter: RateLimiter,
    bucket: str,
    url: str,
    *,
    min_interval: float = 1.05,
    params: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    timeout: int = 30,
    max_retries: int = 4,
) -> requests.Response:
    """Perform a GET request with per-API rate limiting and backoff retries."""
    merged_headers = {"User-Agent": USER_AGENT}
    if headers:
        merged_headers.update(headers)

    last_exc: Exception | None = None
    for attempt in range(max_retries):
        limiter.wait(bucket, min_interval)
        try:
            resp = session.get(url, params=params, headers=merged_headers, timeout=timeout)
            if resp.status_code in (429, 500, 502, 503, 504):
                time.sleep(2.0 * (attempt + 1))
                continue
            resp.raise_for_status()
            return resp
        except requests.RequestException as exc:
            last_exc = exc
            time.sleep(2.0 * (attempt + 1))
    raise RuntimeError(f"Request failed after {max_retries} attempts: {url}") from last_exc


def clean_html_text(fragment: str) -> str:
    """Strip HTML tags and normalize whitespace while preserving original text content."""
    text = re.sub(r"<[^>]+>", "", fragment)
    text = unescape(text)
    text = text.replace("\xa0", " ")
    text = re.sub(r"[ \t\r\n\u3000]+", " ", text)
    return text.strip()


def extract_sublist_links(html: str) -> list[tuple[str, str]]:
    """Extract (title, absolute_url) pairs from .module-sublist cards."""
    sublist_match = re.search(r'<div class="module module-sublist">(.*?)</div>\s*</div>\s*</section>|(<div class="module module-sublist">.*</section>)', html, re.S)
    scope = sublist_match.group(0) if sublist_match else html
    pairs: list[tuple[str, str]] = []
    seen: set[str] = set()
    for href, raw_title in re.findall(
        r'<div class="mtitle">\s*<a\s+href="([^"]+)"[^>]*>(.*?)</a>',
        scope,
        re.S,
    ):
        abs_url = urljoin(BASE_URL, unescape(href).strip())
        if abs_url in seen:
            continue
        seen.add(abs_url)
        pairs.append((clean_html_text(raw_title), abs_url))
    return pairs


def scrape_site(session: requests.Session, limiter: RateLimiter) -> list[dict[str, str]]:
    """Crawl the NTUST campus plants entry page, category pages, and all plant pages."""
    entry_resp = request_with_retry(session, limiter, "ntust", ENTRY_URL, min_interval=0.25)
    entry_resp.encoding = "utf-8"
    categories = extract_sublist_links(entry_resp.text)

    records: list[dict[str, str]] = []
    seen_plant_urls: set[str] = set()

    for cat_name, cat_url in categories:
        cat_resp = request_with_retry(session, limiter, "ntust", cat_url, min_interval=0.25)
        cat_resp.encoding = "utf-8"
        plant_links = extract_sublist_links(cat_resp.text)

        for _, plant_url in plant_links:
            if plant_url in seen_plant_urls:
                continue
            seen_plant_urls.add(plant_url)

            p_resp = request_with_retry(session, limiter, "ntust", plant_url, min_interval=0.25)
            p_resp.encoding = "utf-8"
            html = p_resp.text

            title_match = re.search(r'<h2 class="mt-title">(.*?)</h2>', html, re.S)
            page_title = clean_html_text(title_match.group(1)) if title_match else ""

            med_match = re.search(
                r'<div class="mpgdetail">.*?<div class="meditor">(.*?)</div>\s*</div>\s*</div>\s*</section>',
                html,
                re.S,
            )
            med_html = med_match.group(1) if med_match else ""

            img_match = re.search(r'<img[^>]+src="([^"]+)"', med_html)
            img_url = urljoin(BASE_URL, unescape(img_match.group(1)).strip()) if img_match else ""

            # Find the plant name heading paragraph inside meditor (first non-empty <p> text).
            body_title = ""
            for p_body in re.findall(r"<p[^>]*>(.*?)</p>", med_html, re.S):
                txt = clean_html_text(p_body)
                if txt:
                    body_title = txt
                    break

            fields: dict[str, str] = {
                "區域分類": cat_name,
                "名稱": page_title,
                "內文名稱": body_title,
                "學名": "",
                "別名": "",
                "特徵": "",
                "補充說明": "",
                "種植地點": "",
                "圖片網址": img_url,
                "page_url": plant_url,
            }

            extra_notes: list[str] = []
            for li_body in re.findall(r"<li[^>]*>(.*?)</li>", med_html, re.S):
                # Preserve <br> inside <li> as newline or space cleanly without altering text.
                li_clean = re.sub(r"<br\s*/?>", " ", li_body, flags=re.I)
                txt = clean_html_text(li_clean)
                if not txt:
                    continue
                if txt.startswith("學名："):
                    fields["學名"] = txt.split("學名：", 1)[1].strip()
                elif txt.startswith("別名："):
                    fields["別名"] = txt.split("別名：", 1)[1].strip()
                elif txt.startswith("特徵："):
                    fields["特徵"] = txt.split("特徵：", 1)[1].strip()
                elif txt.startswith("種植地點："):
                    fields["種植地點"] = txt.split("種植地點：", 1)[1].strip()
                else:
                    extra_notes.append(txt)

            fields["補充說明"] = " ".join(extra_notes)
            records.append(fields)

    return records


def normalize_scientific_queries(raw_sci: str) -> tuple[list[str], bool]:
    """Extract clean scientific-name query candidates from raw site scientific name."""
    s = raw_sci.replace("\u1d61", "×").replace("ᵡ", "×").strip()
    tokens = s.split()
    has_infra = any(tok in ("var.", "subsp.", "f.") for tok in tokens)

    queries: list[str] = []

    def add_q(q: str) -> None:
        q = q.strip()
        if q and q not in queries:
            queries.append(q)

    # Infraspecific name without cultivar/author
    for marker in ("var.", "subsp.", "f."):
        if marker in tokens:
            idx = tokens.index(marker)
            if idx >= 2 and idx + 1 < len(tokens):
                add_q(" ".join(tokens[: idx + 2]))

    # Hybrid binomial (Genus × epithet) and non-symbol fallback (Genus epithet)
    if len(tokens) >= 3 and tokens[1] in ("×", "x", "X"):
        add_q(f"{tokens[0]} × {tokens[2]}")
        add_q(f"{tokens[0]} {tokens[2]}")
    elif len(tokens) >= 2:
        add_q(f"{tokens[0]} {tokens[1]}")
    else:
        add_q(s)

    return queries, has_infra


def epithet_stem(name: str) -> str:
    """Return a rough Latin stem for epithet matching across grammatical genders."""
    parts = name.replace("×", " ").split()
    if len(parts) < 2:
        return name.lower()
    ep = parts[-1].lower()
    for suffix in ("us", "a", "um", "is", "e"):
        if len(ep) > 4 and ep.endswith(suffix):
            return ep[: -len(suffix)]
    return ep


def score_taicol_candidate(
    row: dict[str, Any],
    site_sci: str,
    site_zh: str,
    sci_queries: list[str],
    has_infra: bool,
) -> tuple[int, str]:
    """Rank TaiCOL candidate rows deterministically when multiple matches exist."""
    score = 0
    reasons: list[str] = []

    if row.get("taxon_status") == "accepted":
        score += 100
    else:
        score -= 100

    rank = row.get("rank") or ""
    if has_infra and rank in ("Variety", "Subspecies", "Form"):
        score += 20
    elif rank == "Species":
        score += 15
    elif rank in ("Variety", "Subspecies", "Form"):
        score += 10

    if (row.get("common_name_c") or "").strip() == site_zh:
        score += 5

    syns = (row.get("synonyms") or "").lower()
    misapplied = (row.get("misapplied") or "").lower()
    simple = (row.get("simple_name") or "").lower()

    for q in sci_queries:
        ql = q.lower()
        stem = epithet_stem(q)
        genus = q.split()[0].lower() if q.split() else ""
        if ql == simple:
            score += 50
            reasons.append("學名完全符合正名")
            break
        if ql in syns or (genus and stem and f"{genus} {stem}" in syns):
            score += 30
            reasons.append("網站學名吻合 TaiCOL 異名")
            break
        if stem and stem in syns:
            score += 20
            reasons.append("網站種小名詞幹吻合 TaiCOL 異名")
            break

    for q in sci_queries:
        ql = q.lower()
        stem = epithet_stem(q)
        genus = q.split()[0].lower() if q.split() else ""
        if ql in misapplied or (genus and stem and f"{genus} {stem}" in misapplied):
            score -= 20
            reasons.append("網站學名為該分類群之誤用名(misapplied)")
            break

    return score, "；".join(reasons)


def fetch_taicol(
    session: requests.Session,
    limiter: RateLimiter,
    site_zh: str,
    site_sci: str,
) -> tuple[dict[str, Any] | None, list[str]]:
    """Query TaiCOL v2 taxon API (and higherTaxa if needed) for a plant."""
    notes: list[str] = []
    sci_queries, has_infra = normalize_scientific_queries(site_sci)

    rows: list[dict[str, Any]] = []
    matched_via = ""
    for q in sci_queries:
        resp = request_with_retry(
            session,
            limiter,
            "taicol",
            TAI_COL_TAXON_URL,
            min_interval=1.05,
            params={"scientific_name": q},
        )
        data = resp.json().get("data") or []
        if data:
            rows = data
            matched_via = f"scientific_name={q}"
            break

    if not rows:
        resp = request_with_retry(
            session,
            limiter,
            "taicol",
            TAI_COL_TAXON_URL,
            min_interval=1.05,
            params={"common_name": site_zh},
        )
        rows = resp.json().get("data") or []
        if rows:
            matched_via = f"common_name={site_zh}"
            notes.append(f"TaiCOL 學名查無結果，改以中文名「{site_zh}」查詢")

    if not rows:
        notes.append("TaiCOL 查無符合資料")
        return None, notes

    if len(rows) > 1:
        scored = [
            (score_taicol_candidate(r, site_sci, site_zh, sci_queries, has_infra), idx, r)
            for idx, r in enumerate(rows)
        ]
        scored.sort(key=lambda item: (-item[0][0], item[1]))
        chosen = scored[0][2]
        notes.append(
            f"TaiCOL ({matched_via}) 回傳 {len(rows)} 筆，依 accepted 狀態與異名比對選取 "
            f"{chosen.get('taxon_id')} ({chosen.get('simple_name')})"
        )
    else:
        chosen = rows[0]

    # Ensure higher_taxa is populated (use taxon payload or /v2/higherTaxa).
    if not chosen.get("higher_taxa") and chosen.get("taxon_id"):
        ht_resp = request_with_retry(
            session,
            limiter,
            "taicol",
            TAI_COL_HIGHER_TAXA_URL,
            min_interval=1.05,
            params={"taxon_id": chosen["taxon_id"]},
        )
        chosen["higher_taxa"] = ht_resp.json().get("data") or []

    accepted_name = (chosen.get("simple_name") or "").strip()
    if sci_queries and accepted_name and accepted_name.lower() != sci_queries[0].lower():
        if "\u1d61" in site_sci or "ᵡ" in site_sci:
            notes.append(f"網站學名含特殊符號「ᵡ」且 TaiCOL 正名為 {accepted_name}")
        else:
            notes.append(f"網站學名與 TaiCOL 正名不同（TaiCOL 正名為 {accepted_name}）")
    elif "\u1d61" in site_sci or "ᵡ" in site_sci:
        notes.append("網站學名含特殊雜交符號「ᵡ」，比對時正規化為「×」")

    return chosen, notes


def split_comma_to_pipe(raw: str | None) -> str:
    """Convert comma-separated TaiCOL strings to pipe-separated strings."""
    if not raw:
        return ""
    items = [part.strip() for part in raw.split(",") if part.strip()]
    return "|".join(items)


def extract_higher_ranks(taxon: dict[str, Any]) -> dict[str, str]:
    """Extract Genus, Family, and Order Latin and Chinese names from TaiCOL higher_taxa."""
    result = {
        "genus": "",
        "genus_zh": "",
        "family": "",
        "family_zh": "",
        "order": "",
        "order_zh": "",
    }
    rank_map = {
        "Genus": ("genus", "genus_zh"),
        "Family": ("family", "family_zh"),
        "Order": ("order", "order_zh"),
    }
    for entry in taxon.get("higher_taxa") or []:
        rank = entry.get("rank")
        if rank in rank_map:
            lat_key, zh_key = rank_map[rank]
            result[lat_key] = (entry.get("simple_name") or "").strip()
            result[zh_key] = (entry.get("common_name_c") or "").strip()
    return result


def sparql_escape(value: str) -> str:
    """Escape a string literal for inclusion in a SPARQL double-quoted string."""
    return value.replace("\\", "\\\\").replace('"', '\\"')


def query_wikidata_by_p225(
    session: requests.Session,
    limiter: RateLimiter,
    taxon_name: str,
) -> list[dict[str, Any]]:
    """Query Wikidata SPARQL endpoint by wdt:P225 taxon name."""
    escaped = sparql_escape(taxon_name)
    query = f"""
SELECT ?item ?label_zhtw ?label_zh ?taicol ?gbif ?inat ?use ?use_zhtw ?use_zh ?use_en WHERE {{
  ?item wdt:P225 "{escaped}" .
  OPTIONAL {{ ?item rdfs:label ?label_zhtw . FILTER(LANG(?label_zhtw) = "zh-tw") }}
  OPTIONAL {{ ?item rdfs:label ?label_zh . FILTER(LANG(?label_zh) = "zh") }}
  OPTIONAL {{ ?item wdt:P3088 ?taicol . }}
  OPTIONAL {{ ?item wdt:P846 ?gbif . }}
  OPTIONAL {{ ?item wdt:P3151 ?inat . }}
  OPTIONAL {{
    ?item wdt:P366 ?use .
    OPTIONAL {{ ?use rdfs:label ?use_zhtw . FILTER(LANG(?use_zhtw) = "zh-tw") }}
    OPTIONAL {{ ?use rdfs:label ?use_zh . FILTER(LANG(?use_zh) = "zh") }}
    OPTIONAL {{ ?use rdfs:label ?use_en . FILTER(LANG(?use_en) = "en") }}
  }}
}}
"""
    resp = request_with_retry(
        session,
        limiter,
        "wikidata",
        WIKIDATA_SPARQL_URL,
        min_interval=1.05,
        params={"query": query, "format": "json"},
        headers={"Accept": "application/sparql-results+json"},
    )
    return resp.json().get("results", {}).get("bindings", [])


def choose_active_inat_id(
    session: requests.Session,
    limiter: RateLimiter,
    candidates: list[str],
) -> tuple[str, str]:
    """Select the active iNaturalist taxon ID when Wikidata lists multiple P3151 values."""
    if len(candidates) == 1:
        return candidates[0], ""

    best_id = candidates[0]
    best_score = (-1, -1)
    for tid in candidates:
        resp = request_with_retry(
            session,
            limiter,
            "inat",
            f"{INAT_TAXA_URL}/{tid}",
            min_interval=1.05,
        )
        results = resp.json().get("results") or []
        if not results:
            continue
        t = results[0]
        score = (1 if t.get("is_active") else 0, int(t.get("observations_count") or 0))
        if score > best_score:
            best_score = score
            best_id = tid
    note = f"Wikidata 有多個 P3151 ({','.join(candidates)})，選取 iNat active ID {best_id}"
    return best_id, note


def fetch_wikidata(
    session: requests.Session,
    limiter: RateLimiter,
    accepted_name: str,
    site_sci: str,
    synonyms_pipe: str,
) -> tuple[dict[str, str], list[str]]:
    """Find Wikidata item and attributes for a plant following fallback order."""
    notes: list[str] = []
    candidates: list[str] = []
    if accepted_name:
        candidates.append(accepted_name)
    site_queries, _ = normalize_scientific_queries(site_sci)
    for q in site_queries:
        if q not in candidates:
            candidates.append(q)
    for syn in synonyms_pipe.split("|"):
        syn = syn.strip()
        if syn and syn not in candidates:
            candidates.append(syn)

    bindings: list[dict[str, Any]] = []
    matched_name = ""
    for cand in candidates:
        b = query_wikidata_by_p225(session, limiter, cand)
        if b:
            bindings = b
            matched_name = cand
            break

    empty_res = {
        "wikidata_qid": "",
        "wikidata_label_zh": "",
        "uses": "",
        "gbif_id": "",
        "inat_id": "",
    }
    if not bindings:
        notes.append("Wikidata 以 P225 查無對應 QID")
        return empty_res, notes

    if accepted_name and matched_name != accepted_name:
        notes.append(f"Wikidata 正名查無結果，改以「{matched_name}」查得")

    # Group rows by QID in case multiple items share the same P225.
    by_qid: dict[str, list[dict[str, Any]]] = {}
    for row in bindings:
        qid = row["item"]["value"].rsplit("/", 1)[-1]
        by_qid.setdefault(qid, []).append(row)

    def qid_score(rows: list[dict[str, Any]]) -> tuple[int, int, int]:
        has_inat = 1 if any("inat" in r for r in rows) else 0
        has_zhtw = 1 if any("label_zhtw" in r for r in rows) else 0
        has_gbif = 1 if any("gbif" in r for r in rows) else 0
        return (has_inat, has_zhtw, has_gbif)

    chosen_qid = sorted(by_qid.keys(), key=lambda q: qid_score(by_qid[q]), reverse=True)[0]
    if len(by_qid) > 1:
        notes.append(f"Wikidata 回傳多筆 QID ({','.join(sorted(by_qid.keys()))})，選取 {chosen_qid}")

    rows = by_qid[chosen_qid]
    label_zhtw = next((r["label_zhtw"]["value"] for r in rows if "label_zhtw" in r), "")
    label_zh = next((r["label_zh"]["value"] for r in rows if "label_zh" in r), "")
    if not label_zhtw:
        if label_zh:
            notes.append(f"Wikidata {chosen_qid} 無 zh-tw 標籤（僅有 zh: {label_zh}）")
        else:
            notes.append(f"Wikidata {chosen_qid} 無 zh-tw 標籤")

    uses_set: set[str] = set()
    for r in rows:
        if "use" not in r:
            continue
        use_lbl = (
            r.get("use_zhtw", {}).get("value")
            or r.get("use_zh", {}).get("value")
            or r.get("use_en", {}).get("value")
            or ""
        ).strip()
        if use_lbl:
            uses_set.add(use_lbl)

    gbif_ids = sorted({r["gbif"]["value"] for r in rows if "gbif" in r})
    inat_ids = sorted({r["inat"]["value"] for r in rows if "inat" in r})

    gbif_id = gbif_ids[0] if gbif_ids else ""
    inat_id = ""
    if inat_ids:
        inat_id, inat_note = choose_active_inat_id(session, limiter, inat_ids)
        if inat_note:
            notes.append(inat_note)
    else:
        notes.append(f"Wikidata {chosen_qid} 無 P3151 (iNat ID)")

    return {
        "wikidata_qid": chosen_qid,
        "wikidata_label_zh": label_zhtw,
        "uses": "|".join(sorted(uses_set)),
        "gbif_id": gbif_id,
        "inat_id": inat_id,
    }, notes


def fetch_inat_flowering(
    session: requests.Session,
    limiter: RateLimiter,
    inat_id: str,
) -> tuple[str, str, list[str]]:
    """Fetch Taiwan (place_id=7887) monthly flowering observation counts from iNaturalist."""
    if not inat_id:
        return "", "", []

    resp = request_with_retry(
        session,
        limiter,
        "inat",
        INAT_HISTOGRAM_URL,
        min_interval=1.05,
        params={
            "taxon_id": inat_id,
            "place_id": 7887,
            "term_id": 12,
            "term_value_id": 13,
            "interval": "month_of_year",
        },
    )
    month_map = resp.json().get("results", {}).get("month_of_year") or {}
    counts = [int(month_map.get(str(m), 0)) for m in range(1, 13)]
    counts_str = "|".join(str(c) for c in counts)

    max_count = max(counts)
    notes: list[str] = []
    if max_count > 0:
        threshold = max_count * 0.3
        peak_months = [str(idx + 1) for idx, val in enumerate(counts) if val >= threshold]
        months_str = "|".join(peak_months)
    else:
        months_str = ""
        notes.append("iNaturalist 台灣地區開花觀察數皆為 0")

    return months_str, counts_str, notes


def write_csv_utf8_bom(path: Path, fieldnames: list[str], rows: list[dict[str, str]]) -> None:
    """Write rows to CSV encoded in UTF-8 with BOM for Excel compatibility."""
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    out_dir.mkdir(parents=True, exist_ok=True)

    limiter = RateLimiter()
    with requests.Session() as session:
        site_records = scrape_site(session, limiter)

        site_columns = [
            "區域分類",
            "名稱",
            "內文名稱",
            "學名",
            "別名",
            "特徵",
            "補充說明",
            "種植地點",
            "圖片網址",
            "page_url",
        ]
        write_csv_utf8_bom(out_dir / "campus_plants_site.csv", site_columns, site_records)

        enriched_rows: list[dict[str, str]] = []
        for rec in site_records:
            site_zh = rec["名稱"]
            site_sci = rec["學名"]
            page_url = rec["page_url"]
            notes: list[str] = []

            taxon, tc_notes = fetch_taicol(session, limiter, site_zh, site_sci)
            notes.extend(tc_notes)

            if taxon:
                taicol_id = (taxon.get("taxon_id") or "").strip()
                accepted_name = (taxon.get("simple_name") or "").strip()
                name_author = (taxon.get("name_author") or "").strip()
                chinese_name = (taxon.get("common_name_c") or "").strip()
                alt_names = split_comma_to_pipe(taxon.get("alternative_name_c"))
                synonyms = split_comma_to_pipe(taxon.get("synonyms"))
                ranks = extract_higher_ranks(taxon)
                alien_type = (taxon.get("alien_type") or "").strip()
                endemic_val = taxon.get("is_endemic")
                is_endemic = "" if endemic_val is None else ("true" if endemic_val else "false")
                iucn = (taxon.get("iucn") or "").strip()
                redlist = (taxon.get("redlist") or "").strip()
            else:
                taicol_id = ""
                accepted_name = ""
                name_author = ""
                chinese_name = ""
                alt_names = ""
                synonyms = ""
                ranks = {
                    "genus": "",
                    "genus_zh": "",
                    "family": "",
                    "family_zh": "",
                    "order": "",
                    "order_zh": "",
                }
                alien_type = ""
                is_endemic = ""
                iucn = ""
                redlist = ""

            wd, wd_notes = fetch_wikidata(session, limiter, accepted_name, site_sci, synonyms)
            notes.extend(wd_notes)

            flowering_months, flowering_counts, inat_notes = fetch_inat_flowering(
                session, limiter, wd["inat_id"]
            )
            notes.extend(inat_notes)

            enriched_rows.append(
                {
                    "site_chinese_name": site_zh,
                    "site_scientific_name": site_sci,
                    "page_url": page_url,
                    "taicol_id": taicol_id,
                    "accepted_name": accepted_name,
                    "name_author": name_author,
                    "chinese_name": chinese_name,
                    "alt_names": alt_names,
                    "synonyms": synonyms,
                    "genus": ranks["genus"],
                    "genus_zh": ranks["genus_zh"],
                    "family": ranks["family"],
                    "family_zh": ranks["family_zh"],
                    "order": ranks["order"],
                    "order_zh": ranks["order_zh"],
                    "alien_type": alien_type,
                    "is_endemic": is_endemic,
                    "iucn": iucn,
                    "redlist": redlist,
                    "wikidata_qid": wd["wikidata_qid"],
                    "wikidata_label_zh": wd["wikidata_label_zh"],
                    "uses": wd["uses"],
                    "gbif_id": wd["gbif_id"],
                    "inat_id": wd["inat_id"],
                    "flowering_months": flowering_months,
                    "flowering_counts": flowering_counts,
                    "match_note": "；".join(notes),
                }
            )

    write_csv_utf8_bom(out_dir / "plants_enriched.csv", ENRICHED_COLUMNS, enriched_rows)
    with (out_dir / "plants_enriched.json").open("w", encoding="utf-8") as f:
        json.dump(enriched_rows, f, ensure_ascii=False, indent=2)

    print(f"Done: site={len(site_records)}, enriched={len(enriched_rows)}")


if __name__ == "__main__":
    main()
