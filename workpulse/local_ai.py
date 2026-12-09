"""Local-only Ollama adapter with a deterministic safe fallback."""
import os, requests
from dotenv import load_dotenv
load_dotenv()
BASE=os.getenv("OLLAMA_BASE_URL","http://localhost:11434"); MODEL=os.getenv("OLLAMA_MODEL","")
def available():
    try: return requests.get(f"{BASE}/api/tags",timeout=1).ok
    except requests.RequestException: return False
def generate(prompt:str)->str|None:
    if not (MODEL and available()): return None
    try:
        r=requests.post(f"{BASE}/api/generate",json={"model":MODEL,"prompt":prompt,"stream":False,"options":{"temperature":0}},timeout=45); return r.json().get("response") if r.ok else None
    except requests.RequestException: return None
