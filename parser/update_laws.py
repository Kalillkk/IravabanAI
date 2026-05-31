#!/usr/bin/env python3
# parser/update_laws.py - Թարմացնել օրենքների բազան

import os
import json
import sys
from datetime import datetime

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from config import STORAGE_PATH, FAISS_INDEX_PATH
from fast_rag import FastRAG

class LawUpdater:
    def __init__(self):
        self.storage_path = STORAGE_PATH
        self.index_path = FAISS_INDEX_PATH
        
    def update_from_arlis(self):
        """Հատուկ պարսեր ARLIS.am-ի համար (պաշտոնական օրենքների բազա)"""
        import requests
        from bs4 import BeautifulSoup
        
        print("📜 Updating from ARLIS.am...")
        
        # ARLIS-ի հատուկ էնդփոյնթներ
        categories = [
            '/documentation/laws/',
            '/documentation/codes/',
            '/documentation/decisions/'
        ]
        
        new_laws = []
        base_url = "https://www.arlis.am"
        
        for category in categories:
            try:
                url = base_url + category
                response = requests.get(url, timeout=30)
                soup = BeautifulSoup(response.text, 'html.parser')
                
                for link in soup.find_all('a', href=True):
                    if '/document/' in link['href']:
                        law_url = base_url + link['href']
                        law_text = self._fetch_law_text(law_url)
                        if law_text:
                            new_laws.append({
                                'url': law_url,
                                'title': link.get_text(strip=True),
                                'text': law_text,
                                'date': datetime.now().isoformat()
                            })
            except Exception as e:
                print(f"   ❌ Error: {e}")
        
        return new_laws
    
    def _fetch_law_text(self, url):
        import requests
        try:
            response = requests.get(url, timeout=30)
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(response.text, 'html.parser')
            content = soup.get_text(separator='\n', strip=True)
            
            # Գտնել միայն օրենքի հիմնական մասը
            lines = content.split('\n')
            filtered = []
            capture = False
            
            for line in lines:
                if any(word in line.lower() for word in ['հոդված', 'статья', 'article']):
                    capture = True
                if capture and len(line) > 20:
                    filtered.append(line)
                if capture and len(filtered) > 200:
                    break
            
            return '\n'.join(filtered) if filtered else content[:3000]
        except:
            return None
    
    def rebuild_index(self):
        """Վերակառուցել FAISS ինդեքսը բոլոր ֆայլերից"""
        print("🔨 Rebuilding FAISS index...")
        
        import pickle
        import numpy as np
        import faiss
        from sentence_transformers import SentenceTransformer
        
        model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        
        documents = []
        metadata = []
        
        # Բեռնել բոլոր պահպանված փաստաթղթերը
        if os.path.exists(self.storage_path):
            for filename in os.listdir(self.storage_path):
                if filename.endswith('.txt'):
                    filepath = os.path.join(self.storage_path, filename)
                    try:
                        with open(filepath, 'r', encoding='utf-8') as f:
                            doc = json.load(f)
                            documents.append(doc['text'][:1000])
                            metadata.append({
                                'text': doc['text'],
                                'title': doc.get('source', 'Unknown'),
                                'source': doc.get('source', ''),
                                'url': doc.get('url', '')
                            })
                    except Exception as e:
                        print(f"   ⚠️ Error loading {filename}: {e}")
        
        if not documents:
            print("   ⚠️ No documents found")
            return
        
        # Ստեղծել embeddings
        print(f"   Encoding {len(documents)} documents...")
        embeddings = model.encode(documents, show_progress_bar=True)
        
        # Ստեղծել FAISS ինդեքս
        dimension = embeddings.shape[1]
        index = faiss.IndexFlatL2(dimension)
        index.add(np.array(embeddings).astype('float32'))
        
        # Պահպանել
        os.makedirs(self.index_path, exist_ok=True)
        faiss.write_index(index, f"{self.index_path}/faiss.index")
        
        with open(f"{self.index_path}/metadata.pkl", 'wb') as f:
            pickle.dump(metadata, f)
        
        print(f"   ✅ Index rebuilt: {len(documents)} documents")
    
    def run(self):
        print("🚀 Starting law database update...")
        
        # 1. ARLIS-ից նոր օրենքներ
        new_laws = self.update_from_arlis()
        print(f"   Found {len(new_laws)} new laws on ARLIS")
        
        # 2. Պահպանել նորերը
        saved = 0
        for law in new_laws:
            doc_hash = __import__('hashlib').md5(law['text'].encode()).hexdigest()
            filename = f"arlis_{doc_hash[:16]}.txt"
            filepath = os.path.join(self.storage_path, filename)
            
            if not os.path.exists(filepath):
                with open(filepath, 'w', encoding='utf-8') as f:
                    json.dump(law, f, ensure_ascii=False, indent=2)
                saved += 1
        
        print(f"   Saved {saved} new documents")
        
        # 3. Վերակառուցել ինդեքսը
        self.rebuild_index()
        
        print("✅ Update completed!")

if __name__ == "__main__":
    updater = LawUpdater()
    updater.run()