
import os
import secrets

from fastapi import Header, HTTPException, status
from dotenv import load_dotenv

load_dotenv()

AI_API_KEY = os.getenv("AI_API_KEY")

if not AI_API_KEY:
    raise ValueError("AI_API_KEY is missing")



def verify_api_key(
    x_api_key: str | None = Header(default=None)
):
    if not x_api_key or not secrets.compare_digest(
        x_api_key, AI_API_KEY
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key"
        )

    return True
