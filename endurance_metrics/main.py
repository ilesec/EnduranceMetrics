from datetime import date
from pathlib import Path
import os
import shutil
import zipfile
from typing import Optional

from fastapi import FastAPI, Request, HTTPException, UploadFile, File
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware
from pydantic import BaseModel

from endurance_metrics.garmin import activities_from_api, analyze_activities
from endurance_metrics.garmin_connect import fetch_activities

app = FastAPI(title="EnduranceMetrics", version="1.0.0")

# Add session middleware
app.add_middleware(
    SessionMiddleware,
    secret_key=os.getenv("SESSION_SECRET_KEY", "change-this-to-a-random-secret-key-in-production"),
    max_age=86400 * 7,  # 7 days
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/static", StaticFiles(directory="endurance_metrics/static"), name="static")

templates = Jinja2Templates(directory="endurance_metrics/templates")


@app.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.post("/api/garmin/login")
async def garmin_login(request: Request, email: str = None, password: str = None):
    if not email or not password:
        raise HTTPException(status_code=400, detail="Email and password required")
    request.session["garmin_email"] = email
    request.session["garmin_password"] = password
    return {"message": "Logged in successfully"}


@app.post("/api/garmin/logout")
async def garmin_logout(request: Request):
    request.session.clear()
    return {"message": "Logged out successfully"}


@app.get("/api/garmin/session")
async def garmin_session_status(request: Request):
    has_credentials = "garmin_email" in request.session and "garmin_password" in request.session
    return {"authenticated": has_credentials}


class GarminQuery(BaseModel):
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    limit: int = 200


@app.post("/api/garmin/analyze")
async def analyze_garmin(request: Request, query: GarminQuery):
    try:
        email = request.session.get("garmin_email")
        password = request.session.get("garmin_password")
        
        if not email or not password:
            raise HTTPException(status_code=401, detail="Not logged in. Please log in with your Garmin credentials.")
        
        if query.start_date and query.end_date and query.start_date > query.end_date:
            raise HTTPException(status_code=400, detail="start_date must be before end_date")
        activity_items = fetch_activities(query.start_date, query.end_date, query.limit, email, password)
        activities = activities_from_api(activity_items)
        if not activities:
            return {"summary": {"activity_count": 0}, "weekly": [], "monthly": [], "activities": []}

        result = analyze_activities(activities)
        return {
            "summary": result.summary,
            "weekly": result.weekly,
            "monthly": result.monthly,
            "activities": result.activities,
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Failed to fetch Garmin data: {str(exc)}") from exc


def _get_tokens_dir() -> Path:
    env_path = os.getenv("GARMINTOKENS")
    if env_path:
        return Path(env_path)
    if os.getenv("WEBSITE_INSTANCE_ID"):
        return Path("/home/site/wwwroot/.garminconnect")
    return Path(".garminconnect")


def _safe_extract_zip(zip_path: Path, target_dir: Path) -> None:
    with zipfile.ZipFile(zip_path, "r") as zf:
        for member in zf.infolist():
            if member.is_dir():
                continue
            member_path = Path(member.filename)
            if member_path.is_absolute() or ".." in member_path.parts:
                raise ValueError("Invalid zip contents.")
        zf.extractall(target_dir)


def _normalize_tokens_layout(tokens_dir: Path) -> None:
    nested = tokens_dir / ".garminconnect"
    if nested.exists() and nested.is_dir():
        for item in nested.iterdir():
            destination = tokens_dir / item.name
            if destination.exists():
                destination.unlink()
            item.replace(destination)
        try:
            nested.rmdir()
        except OSError:
            pass


@app.post("/api/garmin/tokens")
async def upload_tokens(file: UploadFile = File(...)):
    if not file.filename or not file.filename.lower().endswith(".zip"):
        raise HTTPException(status_code=400, detail="Upload a .zip containing Garmin token files.")

    tokens_dir = _get_tokens_dir()
    tokens_dir.mkdir(parents=True, exist_ok=True)

    temp_zip = tokens_dir / "tokens_upload.zip"
    with temp_zip.open("wb") as handle:
        shutil.copyfileobj(file.file, handle)

    try:
        _safe_extract_zip(temp_zip, tokens_dir)
        _normalize_tokens_layout(tokens_dir)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    finally:
        temp_zip.unlink(missing_ok=True)

    return {"message": "Tokens uploaded successfully."}
