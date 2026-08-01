from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from hawkeye.config import db_url


engine = create_engine(db_url(), echo=False)
SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)
