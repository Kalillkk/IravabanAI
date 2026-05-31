# parser/config.py - FULL CONFIGURATION

ARMENIAN_SITES = [
    {"name": "arlis.am", "url": "https://www.arlis.am", "type": "laws", "priority": 1},
    {"name": "parliament.am", "url": "https://www.parliament.am", "type": "laws", "priority": 1},
    {"name": "president.am", "url": "https://www.president.am", "type": "laws", "priority": 1},
    {"name": "gov.am", "url": "https://www.gov.am", "type": "government", "priority": 1},
    {"name": "moj.am", "url": "https://www.moj.am", "type": "ministry", "priority": 1},
    {"name": "courts.am", "url": "https://www.courts.am", "type": "court", "priority": 1},
    {"name": "concourt.am", "url": "https://www.concourt.am", "type": "court", "priority": 1},
    {"name": "datalex.am", "url": "https://www.datalex.am", "type": "laws", "priority": 1},
    {"name": "e-draft.am", "url": "https://www.e-draft.am", "type": "laws", "priority": 1},
    {"name": "laws.am", "url": "https://www.laws.am", "type": "laws", "priority": 1},
    {"name": "mfa.am", "url": "https://www.mfa.am", "type": "ministry", "priority": 2},
    {"name": "minfin.am", "url": "https://www.minfin.am", "type": "ministry", "priority": 2},
    {"name": "economy.am", "url": "https://www.economy.am", "type": "ministry", "priority": 2},
    {"name": "health.am", "url": "https://www.health.am", "type": "ministry", "priority": 2},
    {"name": "edu.am", "url": "https://www.edu.am", "type": "ministry", "priority": 2},
    {"name": "police.am", "url": "https://www.police.am", "type": "law", "priority": 2},
    {"name": "prosecutor.am", "url": "https://www.prosecutor.am", "type": "law", "priority": 2},
    {"name": "cba.am", "url": "https://www.cba.am", "type": "finance", "priority": 2},
    {"name": "cadastre.am", "url": "https://www.cadastre.am", "type": "property", "priority": 2},
    {"name": "e-gov.am", "url": "https://www.e-gov.am", "type": "service", "priority": 2},
    {"name": "ombuds.am", "url": "https://www.ombuds.am", "type": "rights", "priority": 2},
    {"name": "yerevan.am", "url": "https://www.yerevan.am", "type": "municipal", "priority": 3},
]

STORAGE_PATH = "./data/laws/"
FAISS_INDEX_PATH = "./data/faiss_index/"
KNOWN_DOCS_FILE = "./data/known_docs.json"

LAW_KEYWORDS = ['օրենք', 'закон', 'law', 'կոդեքս', 'кодекс', 'որոշում', 'постановление']
DOCUMENT_EXTENSIONS = {'.pdf', '.doc', '.docx', '.txt'}