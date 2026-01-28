from __future__ import annotations

import os
from pathlib import Path
from datetime import date, timedelta
from typing import List, Dict, Optional


def _tokens_ready(tokens_dir: Path) -> bool:
    if not tokens_dir.exists():
        return False
    oauth1 = tokens_dir / "oauth1_token.json"
    oauth2 = tokens_dir / "oauth2_token.json"
    return oauth1.exists() or oauth2.exists()


def _get_tokens_dir() -> Path:
    if os.getenv("WEBSITE_INSTANCE_ID"):
        token_path = Path("/home/site/wwwroot/.garminconnect")
        if _tokens_ready(token_path):
            return token_path
        return Path("/home/site/wwwroot/.garminconnect-empty")
    return Path(".garminconnect")


def get_client(email: str = None, password: str = None):
    tokens_dir = _get_tokens_dir()
    tokens_exist = _tokens_ready(tokens_dir)
    
    if not email or not password:
        if not tokens_exist:
            raise ValueError("No Garmin credentials provided and no tokens found.")
        email = email or "token"
        password = password or "token"
    
    tokens_dir.mkdir(parents=True, exist_ok=True)
    os.environ["GARMINTOKENS"] = str(tokens_dir)
    
    from garminconnect import Garmin
    client = Garmin(email, password)
    client.login()
    return client


def fetch_activities(
    start_date: Optional[date],
    end_date: Optional[date],
    limit: int = 200,
    email: str = None,
    password: str = None,
) -> List[Dict]:
    client = get_client(email, password)
    if end_date is None:
        end_date = date.today()
    if start_date is None:
        start_date = end_date - timedelta(days=90)

    try:
        return client.get_activities_by_date(start_date.isoformat(), end_date.isoformat())
    except Exception:
        return client.get_activities(0, limit)
