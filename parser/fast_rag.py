#!/usr/bin/env python3
# parser/fast_rag.py
# ══════════════════════════════════════════════════
# FIX: Добавлен обработчик --rebuild
#      (parser.py вызывал fast_rag.py --rebuild, но флаг не был реализован)
# ══════════════════════════════════════════════════

import sys, json, pickle, os, numpy as np
from sentence_transformers import SentenceTransformer
import faiss

INDEX_PATH = os.path.join(os.path.dirname(__file__), '..', 'data', 'faiss_index')
LAWS_PATH  = os.path.join(os.path.dirname(__file__), '..', 'data', 'laws')


class FastRAG:
    def __init__(self, index_path=INDEX_PATH):
        self.index_path = index_path
        self.model      = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')
        self.index      = None
        self.metadata   = []
        self._load_index()

    def _load_index(self):
        index_file = os.path.join(self.index_path, 'faiss.index')
        meta_file  = os.path.join(self.index_path, 'metadata.pkl')
        if os.path.exists(index_file) and os.path.exists(meta_file):
            self.index = faiss.read_index(index_file)
            with open(meta_file, 'rb') as f:
                self.metadata = pickle.load(f)

    def search(self, query, top_k=5):
        if self.index is None or self.index.ntotal == 0:
            return []
        query_embedding = self.model.encode([query])
        distances, indices = self.index.search(
            np.array(query_embedding).astype('float32'), top_k
        )
        results = []
        for i, idx in enumerate(indices[0]):
            if 0 <= idx < len(self.metadata):
                results.append({
                    'text':        self.metadata[idx]['text'][:1000],
                    'source_title': self.metadata[idx].get('title',  'Неизвестный закон'),
                    'source_site':  self.metadata[idx].get('source', 'Неизвестный источник'),
                    'source_url':   self.metadata[idx].get('url',    ''),
                    'similarity':   float(1 / (1 + distances[0][i]))
                })
        return results

    # FIX: rebuild method (was missing — called by parser.py --rebuild)
    def rebuild(self, laws_path=LAWS_PATH):
        print(f'🔄 Rebuilding FAISS index from {laws_path} ...')
        os.makedirs(self.index_path, exist_ok=True)

        documents = []
        metadata  = []

        if not os.path.exists(laws_path):
            print(f'   ⚠️  Laws directory not found: {laws_path}')
            return

        for filename in sorted(os.listdir(laws_path)):
            if not filename.endswith('.txt'):
                continue
            filepath = os.path.join(laws_path, filename)
            try:
                with open(filepath, 'r', encoding='utf-8') as f:
                    doc = json.load(f)
                text = doc.get('text', '')
                if len(text) < 50:
                    continue
                documents.append(text[:1000])
                metadata.append({
                    'text':   text,
                    'title':  doc.get('title',  doc.get('source', 'Unknown')),
                    'source': doc.get('source', ''),
                    'url':    doc.get('url',    doc.get('source_url', ''))
                })
            except Exception as e:
                print(f'   ⚠️  Error loading {filename}: {e}')

        if not documents:
            print('   ⚠️  No documents found — index not built')
            return

        print(f'   Encoding {len(documents)} documents...')
        embeddings = self.model.encode(documents, show_progress_bar=True)

        dimension = embeddings.shape[1]
        index = faiss.IndexFlatL2(dimension)
        index.add(np.array(embeddings).astype('float32'))

        faiss.write_index(index, os.path.join(self.index_path, 'faiss.index'))
        with open(os.path.join(self.index_path, 'metadata.pkl'), 'wb') as f:
            pickle.dump(metadata, f)

        # Update in memory
        self.index    = index
        self.metadata = metadata

        print(f'   ✅ Index rebuilt: {len(documents)} documents')


if __name__ == '__main__':
    rag = FastRAG()

    # FIX: handle --rebuild flag
    if len(sys.argv) > 1 and sys.argv[1] == '--rebuild':
        rag.rebuild()
    elif len(sys.argv) > 1:
        results = rag.search(sys.argv[1], top_k=5)
        print(json.dumps(results, ensure_ascii=False))
    else:
        print(json.dumps([]))
