#!/usr/bin/env python3
import os, sys, json, time, hashlib, logging, requests, urllib3
from datetime import datetime
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup

urllib3.disable_warnings()
sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import ARMENIAN_SITES, STORAGE_PATH, FAISS_INDEX_PATH, KNOWN_DOCS_FILE, LAW_KEYWORDS

os.makedirs("data", exist_ok=True)
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)

HEADERS = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0"}

class ArmenianLegalParser:
    def __init__(self):
        self.storage_path = STORAGE_PATH
        self.known_docs_file = KNOWN_DOCS_FILE
        self.known_docs = self._load_known_docs()
        self.session = requests.Session()
        self.session.headers.update(HEADERS)
        self.session.verify = False
        os.makedirs(self.storage_path, exist_ok=True)
    
    def _load_known_docs(self):
        if os.path.exists(self.known_docs_file):
            try:
                with open(self.known_docs_file, 'r') as f:
                    return json.load(f)
            except:
                return {}
        return {}
    
    def _save_known_docs(self):
        with open(self.known_docs_file, 'w') as f:
            json.dump(self.known_docs, f, ensure_ascii=False, indent=2)
    
    def _get_doc_hash(self, content):
        return hashlib.md5(content.encode('utf-8')).hexdigest()
    
    def _is_law_document(self, text, url):
        text_lower = text.lower() if text else ""
        for keyword in LAW_KEYWORDS:
            if keyword.lower() in text_lower:
                return True
        return False
    
    def _extract_text_from_html(self, html):
        soup = BeautifulSoup(html, 'html.parser')
        for tag in soup(['script', 'style', 'nav', 'footer']):
            tag.decompose()
        return soup.get_text(separator='\n', strip=True)
    
    def _download_url(self, url):
        try:
            r = self.session.get(url, timeout=30)
            if r.status_code == 200:
                return r.text
            return None
        except:
            return None
    
    def _save_document(self, content, url, source_name):
        doc_hash = self._get_doc_hash(content[:3000])
        if doc_hash in self.known_docs:
            return None
        date_str = datetime.now().strftime('%Y-%m-%d')
        filename = f"{doc_hash[:16]}_{date_str}.txt"
        filepath = os.path.join(self.storage_path, filename)
        doc_data = {'url': url, 'source': source_name, 'date': date_str, 'hash': doc_hash, 'text': content[:5000]}
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(doc_data, f, ensure_ascii=False, indent=2)
        self.known_docs[doc_hash] = {'url': url, 'date': date_str}
        log.info(f"  ✅ Saved: {filename}")
        return doc_data
    
    def run_full_parse(self):
        log.info(f"🚀 Starting parser at {datetime.now().isoformat()}")
        for site in ARMENIAN_SITES:
            log.info(f"📡 Parsing: {site['name']}")
            html = self._download_url(site['url'])
            if html:
                text = self._extract_text_from_html(html)
                if self._is_law_document(text, site['url']) and len(text) > 500:
                    self._save_document(text, site['url'], site['name'])
        self._save_known_docs()
        log.info("✅ Parse completed!")

if __name__ == "__main__":
    parser = ArmenianLegalParser()
    parser.run_full_parse()
