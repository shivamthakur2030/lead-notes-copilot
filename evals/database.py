
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

load_dotenv()

EVAL_DATABASE_URL = os.getenv("EVAL_DATABASE_URL")

if not EVAL_DATABASE_URL:
    raise ValueError("EVAL_DATABASE_URL is missing from .env")

eval_engine = create_engine(EVAL_DATABASE_URL)

EvalSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=eval_engine
)
