from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from sqlalchemy import select
from workpulse.db import init_db,SessionLocal
from workpulse.models import Employee,Project,Task
from workpulse.assistant import answer
app=FastAPI(title="Detect AI",version="1.0")
@app.on_event("startup")
def startup():init_db()
@app.get("/health")
def health():return {"status":"ok","local_only":True}
@app.get("/employees")
def employees():
    with SessionLocal() as s:return [{"id":x.id,"name":x.name,"email":x.email,"role":x.role} for x in s.scalars(select(Employee)).all()]
@app.get("/tasks")
def tasks():
    with SessionLocal() as s:return [{"id":x.id,"title":x.title,"status":x.status,"employee":x.employee.name if x.employee else None,"project":x.project.name if x.project else None} for x in s.scalars(select(Task)).all()]
class Question(BaseModel):question:str
@app.post("/assistant")
def assistant(q:Question):
    with SessionLocal() as s:return {"answer":answer(s,q.question)}
