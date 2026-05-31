#!/usr/bin/env python3
"""
parser.py  —  Հայկական կայքերի Parser + FAISS SYNC
========================================================
FIX: `urljoin` импортирован на уровне модуля (был NameError в parse_general)
"""

import os, csv, json, time, random, logging, requests, urllib3, hashlib
from datetime import datetime
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse   # FIX: оба имени на уровне модуля

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ========== FAISS SYNC CONFIG ==========
FAISS_STORAGE_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'laws')
FAISS_INDEX_PATH   = os.path.join(os.path.dirname(__file__), '..', 'data', 'faiss_index')

os.makedirs(FAISS_STORAGE_PATH, exist_ok=True)
os.makedirs(FAISS_INDEX_PATH,   exist_ok=True)

# ========== ORIGINAL CONFIG ==========
OUTPUT_DIR   = os.path.join(os.path.dirname(__file__), '..', 'data', 'parsed')
LOG_FILE     = os.path.join(os.path.dirname(__file__), '..', 'data', 'parser.log')
SUCCESS_FILE = os.path.join(os.path.dirname(__file__), '..', 'data', 'success_all.txt')
TIMEOUT      = 15
SLEEP        = (0.5, 1.2)

HEADERS = {
    "User-Agent":      "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Accept":          "text/html,application/xhtml+xml,*/*;q=0.8",
    "Accept-Language": "hy-AM,hy;q=0.9,en;q=0.3",
}

os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(LOG_FILE, encoding="utf-8"),
    ],
)
log = logging.getLogger(__name__)


# ========== FAISS SYNC FUNCTIONS ==========
def get_doc_hash(content):
    return hashlib.md5(content.encode('utf-8')).hexdigest()

def save_to_faiss_storage(content, url, source_name, title=""):
    if not content or len(content) < 100:
        return None
    doc_hash = get_doc_hash(content[:3000])
    date_str = datetime.now().strftime('%Y-%m-%d')
    filename = f"{doc_hash[:16]}_{date_str}.txt"
    filepath = os.path.join(FAISS_STORAGE_PATH, filename)
    if os.path.exists(filepath):
        return None
    doc_data = {
        'url':        url,
        'source':     source_name,
        'source_url': url,
        'date':       date_str,
        'hash':       doc_hash,
        'text':       content[:5000],
        'title':      title or source_name
    }
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(doc_data, f, ensure_ascii=False, indent=2)
    log.info(f"  📚 FAISS SYNC: {filename[:30]}...")
    return filepath

def rebuild_faiss_index():
    log.info("🔄 Rebuilding FAISS index...")
    try:
        import subprocess, sys as _sys
        fast_rag_path = os.path.join(os.path.dirname(__file__), 'fast_rag.py')
        if os.path.exists(fast_rag_path):
            result = subprocess.run(
                [_sys.executable, fast_rag_path, '--rebuild'],
                capture_output=True, text=True, timeout=120
            )
            if result.returncode == 0:
                log.info("  ✅ FAISS index rebuilt successfully")
            else:
                log.warning(f"  ⚠️ FAISS rebuild warning: {result.stderr[:200]}")
        else:
            log.warning(f"  ⚠️ fast_rag.py not found at {fast_rag_path}")
    except Exception as e:
        log.warning(f"  ⚠️ FAISS rebuild failed: {e}")


# ========== HTTP helper ==========
def get(session, url, retries=2):
    for i in range(retries):
        try:
            r = session.get(url, headers=HEADERS, timeout=TIMEOUT,
                            verify=False, allow_redirects=True)
            if r.status_code == 200:
                return r
            log.warning(f"  HTTP {r.status_code}: {url}")
            return None
        except Exception as e:
            log.warning(f"  Fail ({i+1}): {url} — {str(e)[:60]}")
            time.sleep(1.5)
    return None

def soup(r):
    return BeautifulSoup(r.text, "lxml") if r else None

def save_json(data, name):
    path = f"{OUTPUT_DIR}/{name}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log.info(f"  💾 JSON → {path}")

def save_csv(rows, fieldnames, name):
    path = f"{OUTPUT_DIR}/{name}.csv"
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)
    log.info(f"  💾 CSV  → {path}")


# ════════════════════════════════════════════════════════════════════════════
# PARSER 1 — Փոխարժեքներ
# ════════════════════════════════════════════════════════════════════════════
def parse_rate_am(session):
    log.info("\n── PARSER 1: Փոխարժեքներ (ՀՀ ԿԲ + rate.am) ──")
    timestamp = datetime.now().isoformat()
    results   = []

    try:
        import xml.etree.ElementTree as ET
        cba_api = "https://api.cba.am/exchangerates.asmx/ExchangeRatesByDate"
        today   = datetime.now().strftime("%Y-%m-%d")
        resp = session.get(cba_api, params={"date": today}, timeout=TIMEOUT,
                           verify=False, headers=HEADERS)
        if resp.status_code == 200 and "<ExchangeRate>" in resp.text:
            root = ET.fromstring(resp.text)
            for item in root.iter("ExchangeRate"):
                cur  = item.findtext("ISO")
                rate = item.findtext("Rate")
                unit = item.findtext("Amount") or "1"
                if cur and rate:
                    results.append({
                        "timestamp": timestamp, "source": "cba.am",
                        "bank": "ՀՀ Կենտրոնական բանկ",
                        "currency": cur, "buy": rate, "sell": rate,
                        "unit": unit, "date": today,
                    })
            if results:
                log.info(f"  ✅ ԿԲ: {len(results)} արժույթ")
                rates_text = "\n".join([
                    f"{r['currency']}: buy {r['buy']}, sell {r['sell']}"
                    for r in results[:20]
                ])
                save_to_faiss_storage(
                    content=f"Exchange rates for {today}\n{rates_text}",
                    url="https://www.cba.am",
                    source_name="cba.am",
                    title=f"Exchange rates {today}"
                )
    except Exception as e:
        log.warning(f"  ⚠️ CBA XML — {str(e)[:60]}")

    if results:
        save_json({"fetched": timestamp, "count": len(results), "rates": results}, "rates")
        save_csv(results,
                 ["timestamp","source","bank","currency","buy","sell","unit","date"],
                 "rates")

    return results


# ════════════════════════════════════════════════════════════════════════════
# PARSER 2 — Կոնտակտներ (spyur + mfa) — unchanged logic
# ════════════════════════════════════════════════════════════════════════════
def parse_spyur(session):
    log.info("\n── PARSER 2a: spyur.am ──")
    results = []
    url = "https://www.spyur.am/en/companies/search"
    r = get(session, url)
    s = soup(r)
    if not s:
        return results

    timestamp = datetime.now().isoformat()
    for card in s.select('.company-card, .result-item')[:20]:
        name  = card.select_one('.company-name, h3')
        phone = card.select_one('.phone, .tel')
        addr  = card.select_one('.address')
        href  = card.find('a', href=True)
        entry = {
            "timestamp": timestamp, "source": "spyur.am",
            "category": "business",
            "name":    name.get_text(strip=True)  if name  else "",
            "phone":   phone.get_text(strip=True) if phone else "",
            "address": addr.get_text(strip=True)  if addr  else "",
            "url":     href['href']               if href  else url,
            "country": "Armenia", "email": "", "website": "",
            "ambassador": "", "fax": ""
        }
        if entry["name"]:
            results.append(entry)
    return results


def parse_mfa_contacts(session):
    log.info("\n── PARSER 2b: mfa.am ──")
    results = []
    urls = [
        "https://www.mfa.am/en/embassies-in-armenia/",
        "https://www.mfa.am/en/armenian-embassies/"
    ]
    timestamp = datetime.now().isoformat()

    for url in urls:
        r = get(session, url)
        s = soup(r)
        if not s:
            continue

        for row in s.select('table tr, .embassy-item, .country-item'):
            cells = row.select('td')
            if len(cells) < 2:
                continue
            country = cells[0].get_text(strip=True)
            if not country:
                continue
            entry = {
                "timestamp": timestamp, "source": "mfa.am",
                "category": "embassy",
                "country": country, "name": country,
                "phone": "", "email": "", "address": "",
                "fax": "", "website": "", "ambassador": "", "url": url
            }
            for td in cells[1:]:
                text = td.get_text(separator=' ', strip=True).lower()
                val  = td.get_text(separator=' ', strip=True)
                if "ambassador" in text or "դեսպան" in text:
                    entry["ambassador"] = val
                elif "address" in text or "հասцե" in text:
                    entry["address"] = val
                elif "tel" in text or "հеռ" in text:
                    entry["phone"] = val

            results.append(entry)

            embassy_text = (
                f"Embassy of {country}\n"
                f"Address: {entry['address']}\n"
                f"Phone: {entry['phone']}\n"
                f"Email: {entry['email']}\n"
                f"Ambassador: {entry['ambassador']}"
            )
            if len(embassy_text) > 100:
                save_to_faiss_storage(embassy_text, url, "mfa.am", f"Embassy of {country}")

    return results


def run_contacts_parser(session):
    spyur_data = parse_spyur(session)
    mfa_data   = parse_mfa_contacts(session)
    all_contacts = spyur_data + mfa_data

    if all_contacts:
        fields = ["timestamp","category","name","country","phone",
                  "email","address","website","ambassador","fax","url","source"]
        save_json({"fetched": datetime.now().isoformat(),
                   "count": len(all_contacts), "contacts": all_contacts}, "contacts")
        save_csv(all_contacts, fields, "contacts")
        log.info(f"  Ընդամենը {len(all_contacts)} կоntakt")

    return all_contacts


# ════════════════════════════════════════════════════════════════════════════
# PARSER 3 — Ընдhanur title + meta + links
# FIX: urljoin was used but not imported (NameError); now imported at top
# ════════════════════════════════════════════════════════════════════════════
def parse_general(session):
    log.info("\n── PARSER 3: Ընдhanur meta+links ──")

    if not os.path.exists(SUCCESS_FILE):
        log.warning(f"  {SUCCESS_FILE} not found — using fallback URLs")
        urls = [
            "https://www.president.am", "https://www.gov.am",
            "https://www.mfa.am",       "https://www.cba.am",
        ]
    else:
        with open(SUCCESS_FILE, encoding="utf-8") as f:
            urls = [l.strip() for l in f if l.strip()]
        log.info(f"  {len(urls)} կайк {SUCCESS_FILE}-ից")

    results  = []
    timestamp = datetime.now().isoformat()

    for i, url in enumerate(urls, 1):
        time.sleep(random.uniform(*SLEEP))
        r = get(session, url)
        s = soup(r)
        if not s:
            log.warning(f"  ❌ [{i}/{len(urls)}] {url}")
            continue

        title_el = s.find("title")
        title    = title_el.get_text(strip=True) if title_el else ""

        meta = {}
        for m in s.find_all("meta"):
            name    = m.get("name") or m.get("property") or ""
            content = m.get("content") or ""
            if name and content:
                meta[name.lower().replace(":", "_")] = content[:200]

        domain   = urlparse(url).netloc  # FIX: urlparse now available (top-level import)
        internal = []
        external = []

        for a in s.find_all("a", href=True):
            href = a["href"].strip()
            if not href or href.startswith("#") or href.startswith("javascript"):
                continue
            full        = urljoin(url, href)  # FIX: urljoin now available (top-level import)
            link_domain = urlparse(full).netloc
            link_text   = a.get_text(strip=True)[:80]
            if link_domain == domain:
                internal.append({"text": link_text, "url": full})
            elif link_domain and full.startswith("http"):
                external.append({"text": link_text, "url": full})

        # deduplicate
        seen_i      = set()
        uniq_internal = [l for l in internal if l["url"] not in seen_i and not seen_i.add(l["url"])]
        seen_e      = set()
        uniq_external = [l for l in external if l["url"] not in seen_e and not seen_e.add(l["url"])]

        entry = {
            "timestamp":            timestamp,
            "url":                  url,
            "final_url":            r.url if r.url != url else "",
            "title":                title,
            "description":          meta.get("description", meta.get("og_description", "")),
            "keywords":             meta.get("keywords", ""),
            "og_title":             meta.get("og_title", ""),
            "og_image":             meta.get("og_image", ""),
            "language":             meta.get("language", s.get("lang", "")),
            "internal_links_count": len(uniq_internal),
            "external_links_count": len(uniq_external),
            "internal_links":       uniq_internal[:50],
            "external_links":       uniq_external[:20],
            "all_meta":             meta,
        }
        results.append(entry)

        site_text = (f"Site: {url}\nTitle: {title}\n"
                     f"Description: {entry['description']}\nKeywords: {entry['keywords']}")
        if len(site_text) > 100:
            save_to_faiss_storage(site_text, url, domain, title[:100])

        log.info(f"  ✅ [{i}/{len(urls)}] {url} — «{title[:50]}»")

    if results:
        save_json({"fetched": timestamp, "count": len(results), "sites": results}, "general_meta")
        csv_rows = [{
            "timestamp":     e["timestamp"], "url": e["url"], "title": e["title"],
            "description":   e["description"], "keywords": e["keywords"],
            "internal_links": e["internal_links_count"],
            "external_links": e["external_links_count"],
        } for e in results]
        save_csv(csv_rows,
                 ["timestamp","url","title","description","keywords",
                  "internal_links","external_links"],
                 "general_meta")
        log.info(f"  Ընдамenы {len(results)} кайк parse-ваd")

    return results


# ════════════════════════════════════════════════════════════════════════════
# MAIN
# ════════════════════════════════════════════════════════════════════════════
def run():
    start = datetime.now()
    log.info("═" * 55)
    log.info(f"  Parser начался — {start.strftime('%Y-%m-%d %H:%M:%S')}")
    log.info("═" * 55)

    session = requests.Session()
    session.verify = False

    rates    = parse_rate_am(session)
    contacts = run_contacts_parser(session)
    meta_data = parse_general(session)

    log.info("\n" + "─" * 40)
    log.info("🔄 FAISS INDEX REBUILD")
    rebuild_faiss_index()

    end     = datetime.now()
    elapsed = (end - start).seconds // 60
    log.info("\n" + "═" * 55)
    log.info(f"  ԱՎАРТ — {end.strftime('%H:%M:%S')}  ({elapsed} րоpе)")
    log.info(f"  📊 Փоhаrzheq: {len(rates)} граррум")
    log.info(f"  📇 Кonтакт:   {len(contacts)} грарум")
    log.info(f"  🔗 Meta+Links: {len(meta_data)} кайк")
    log.info("═" * 55)

    summary = {
        "run_at": start.isoformat(), "duration_min": elapsed,
        "rates_count": len(rates), "contacts_count": len(contacts),
        "meta_count": len(meta_data), "output_dir": OUTPUT_DIR,
        "faiss_storage": FAISS_STORAGE_PATH,
    }
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    with open(os.path.join(OUTPUT_DIR, 'run_summary.json'), "w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    run()
