from pathlib import Path
def extract_document(path:str)->str:
    p=Path(path); suffix=p.suffix.lower()
    if suffix==".txt": return p.read_text(encoding="utf-8",errors="replace")
    if suffix==".pdf":
        import fitz
        with fitz.open(p) as d:return "\n".join(page.get_text() for page in d)
    if suffix==".docx":
        from docx import Document
        return "\n".join(x.text for x in Document(p).paragraphs)
    raise ValueError("Only PDF, DOCX, and TXT documents are supported")
def chunks(text:str,size=700,overlap=100):
    return [text[i:i+size] for i in range(0,len(text),size-overlap)]
