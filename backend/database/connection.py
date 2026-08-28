from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from .models import Base
import os

# Create database in the root project folder (default)
DB_PATH = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "academic_data.db")
# Permite override via env var (necessário para Docker: DATABASE_URL=sqlite:////app/academic_data.db ou postgres)
DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{DB_PATH}")

# SQLite precisa de check_same_thread=False; outros bancos (postgres) não usam
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    print(f"Initializing database at: {DB_PATH}")
    Base.metadata.create_all(bind=engine)
    print("Tables created successfully.")
