"""Local vector retrieval. Uses a locally cached SentenceTransformer when configured;
otherwise a deterministic hashed embedding keeps demo mode fully offline."""
import os,re
import numpy as np
from sqlalchemy import select
from .models import Task

def _hash_vectors(texts, dim=384):
    out=np.zeros((len(texts),dim),dtype="float32")
    for i,text in enumerate(texts):
        for token in re.findall(r"\w+",text.lower()):out[i,hash(token)%dim]+=1
    norms=np.linalg.norm(out,axis=1,keepdims=True);return out/np.maximum(norms,1e-9)
def embed(texts):
    model_path=os.getenv("WORKPULSE_EMBEDDING_MODEL","")
    if model_path:
        try:
            from sentence_transformers import SentenceTransformer
            return SentenceTransformer(model_path,local_files_only=True).encode(texts,normalize_embeddings=True).astype("float32")
        except Exception: pass
    return _hash_vectors(texts)
def retrieve_tasks(session,query,limit=8):
    """Indexes current SQLite task records with FAISS, returning matching ORM objects."""
    tasks=session.scalars(select(Task)).all()
    if not tasks:return []
    import faiss
    texts=[f"{x.title} {x.description} {x.status} {x.employee.name if x.employee else ''} {x.project.name if x.project else ''}" for x in tasks]
    vectors=embed(texts); index=faiss.IndexFlatIP(vectors.shape[1]);index.add(vectors)
    _,ids=index.search(embed([query]),min(limit,len(tasks)))
    return [tasks[i] for i in ids[0] if i>=0]
