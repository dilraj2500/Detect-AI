import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base
DB_URL=os.getenv("WORKPULSE_DATABASE_URL", "sqlite:///workpulse.db")
engine=create_engine(DB_URL,connect_args={"check_same_thread":False} if DB_URL.startswith("sqlite") else {})
SessionLocal=sessionmaker(bind=engine, expire_on_commit=False)
def init_db(): Base.metadata.create_all(engine)
def reset_db():
    Base.metadata.drop_all(engine); Base.metadata.create_all(engine)
