from sqlmodel import SQLModel, create_engine, Session 
from config import settings

# Create the database engine (SQLite for development, PostgreSQL for production)
sqlite_url = settings.DATABASE_URL.startswith("sqlite")
if sqlite_url:
    engine = create_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        connect_args={"check_same_thread": False},
    )
else:
    engine = create_engine(
        settings.DATABASE_URL,
        echo=settings.DEBUG,
        pool_size=5,
        max_overflow=10,
    )

def create_db_and_tables(): 
    SQLModel.metadata.create_all(engine)

def get_session(): 
    with Session(engine) as session: 
        yield session 