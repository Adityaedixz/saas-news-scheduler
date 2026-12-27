from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase

DATA_DIR = Path(__file__).resolve().parent.parent / 'data'

class Base(DeclarativeBase):
    pass

def make_engine(path=None):
    if path is None:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        path = DATA_DIR / 'news.db'
    return create_engine('sqlite:///' + str(path))

def initialize_database(engine):
    from app import models
    Base.metadata.create_all(engine)
