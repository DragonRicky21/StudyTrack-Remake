"""StudyTrack MVP application and API."""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import logging
import os
import secrets
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, String, create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, relationship, sessionmaker
from starlette.middleware.sessions import SessionMiddleware

from app.planner import local_ml_plan

logger = logging.getLogger("studytrack")
STATIC_DIR = Path(__file__).parent / "static"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(256))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    assignments: Mapped[list[Assignment]] = relationship(back_populates="owner", cascade="all, delete-orphan")


class Assignment(Base):
    __tablename__ = "assignments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    course: Mapped[str] = mapped_column(String(80))
    title: Mapped[str] = mapped_column(String(140))
    due_date: Mapped[date] = mapped_column(Date, index=True)
    estimated_minutes: Mapped[int] = mapped_column(Integer)
    difficulty: Mapped[str] = mapped_column(String(16))
    completed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    owner: Mapped[User] = relationship(back_populates="assignments")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class RegisterPayload(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    email: str = Field(min_length=5, max_length=255, pattern=r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
    password: str = Field(min_length=8, max_length=128)

    @field_validator("email")
    @classmethod
    def normalize_email(cls, value: str) -> str:
        return value.lower()


class LoginPayload(StrictModel):
    email: str
    password: str


class AssignmentPayload(StrictModel):
    course: str = Field(min_length=1, max_length=80)
    title: str = Field(min_length=1, max_length=140)
    due_date: date
    estimated_minutes: int = Field(ge=15, le=1440)
    difficulty: Literal["Easy", "Medium", "Hard"]


class CompletionPayload(StrictModel):
    completed: bool


class PlanPayload(StrictModel):
    available_minutes: int = Field(ge=15, le=1440)
    allow_external_ai: bool = False


def make_password_hash(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 260_000)
    return f"pbkdf2_sha256$260000${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt, digest = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        actual = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt), int(iterations)
        )
        return hmac.compare_digest(actual, bytes.fromhex(digest))
    except (ValueError, TypeError):
        return False


def serialize_assignment(item: Assignment) -> dict[str, object]:
    return {
        "id": item.id,
        "course": item.course,
        "title": item.title,
        "due_date": item.due_date.isoformat(),
        "estimated_minutes": item.estimated_minutes,
        "difficulty": item.difficulty,
        "completed": item.completed,
        "overdue": not item.completed and item.due_date < date.today(),
    }


def fallback_plan(items: list[Assignment], available_minutes: int) -> list[dict[str, object]]:
    """Deterministic ordering by deadline, then difficulty; bounded time allocation."""
    rank = {"Hard": 0, "Medium": 1, "Easy": 2}
    pending = sorted((a for a in items if not a.completed), key=lambda a: (a.due_date, rank[a.difficulty], a.id))
    remaining = available_minutes
    result: list[dict[str, object]] = []
    for item in pending:
        if remaining <= 0:
            break
        allocation = min(remaining, item.estimated_minutes)
        result.append({
            "assignment_id": item.id,
            "title": item.title,
            "minutes": allocation,
            "reason": f"Due {item.due_date.isoformat()} ({item.difficulty.lower()} difficulty).",
        })
        remaining -= allocation
    return result


def external_ai_plan(items: list[Assignment], available_minutes: int) -> tuple[list[dict[str, object]], float]:
    """Optional OpenAI-compatible call; never sends usernames, passwords, or email."""
    api_key = os.getenv("OPENAI_API_KEY", "")
    if not api_key:
        raise RuntimeError("AI provider not configured")
    active = [i for i in items if not i.completed]
    data = [{"id": x.id, "title": x.title, "course": x.course,
             "due_date": x.due_date.isoformat(), "difficulty": x.difficulty,
             "estimated_minutes": x.estimated_minutes} for x in active]
    prompt = (
        "You assist with study scheduling only; never solve assignments. "
        "Return JSON only: {\"confidence\": 0.0-1.0, \"ordered_ids\": [integers], "
        "\"reasons\": {\"id\": \"short planning rationale\"}}. "
        "Include each listed assignment ID exactly once and consider available time, "
        "deadline, and difficulty. No other fields. "
        + json.dumps({"available_minutes": available_minutes, "assignments": data})
    )
    endpoint = os.getenv("OPENAI_API_URL", "https://api.openai.com/v1/chat/completions")
    if endpoint != "https://api.openai.com/v1/chat/completions":
        raise RuntimeError("External AI endpoint must be the trusted HTTPS chat completions URL")
    payload = {"model": os.getenv("OPENAI_MODEL", "gpt-4o-mini"), "temperature": 0,
               "response_format": {"type": "json_object"},
               "messages": [{"role": "user", "content": prompt}]}
    # Fixed TLS host/path; HTTPSConnection does not automatically follow redirects.
    connection = http.client.HTTPSConnection("api.openai.com", timeout=7.0)
    try:
        connection.request(
            "POST", "/v1/chat/completions", body=json.dumps(payload).encode("utf-8"),
            headers={"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"},
        )
        response = connection.getresponse()
        if response.status != 200:
            raise RuntimeError("External AI provider returned an unexpected status")
        body = response.read(1_048_577)
        if len(body) > 1_048_576:
            raise ValueError("External AI response exceeds size limit")
        result = json.loads(body)
    finally:
        connection.close()
    raw = json.loads(result["choices"][0]["message"]["content"])
    confidence = float(raw["confidence"])
    ordered_ids = raw["ordered_ids"]
    required = {item.id for item in active}
    if not 0.0 <= confidence <= 1.0 or not isinstance(ordered_ids, list) or set(ordered_ids) != required or len(ordered_ids) != len(required):
        raise ValueError("Invalid model recommendation")
    by_id = {item.id: item for item in active}
    reasons = raw.get("reasons", {})
    if not isinstance(reasons, dict):
        raise ValueError("Invalid model reasons")
    remaining = available_minutes
    plan = []
    for ident in ordered_ids:
        if remaining <= 0:
            break
        a = by_id[ident]
        minutes = min(remaining, a.estimated_minutes)
        plan.append({"assignment_id": ident, "title": a.title, "minutes": minutes,
                     "reason": str(reasons.get(str(ident), "AI suggested this order."))[:200]})
        remaining -= minutes
    return plan, confidence


def create_app(database_url: str | None = None, secret_key: str | None = None) -> FastAPI:
    url = database_url or os.getenv("DATABASE_URL") or "sqlite:///./studytrack_local.db"
    if url.startswith(("postgresql://", "postgres://")):
        url = "postgresql+psycopg://" + url.split("://", 1)[1]
    secret = secret_key or os.getenv("SESSION_SECRET", "")
    if not secret:
        raise RuntimeError("Set SESSION_SECRET in your .env file")
    engine = create_engine(url, pool_pre_ping=True, connect_args={"check_same_thread": False} if url.startswith("sqlite") else {})
    sessions = sessionmaker(engine, autoflush=False, expire_on_commit=False)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        for attempt in range(20):
            try:
                Base.metadata.create_all(engine)
                break
            except Exception:
                if attempt == 19:
                    raise
                time.sleep(1)
        yield
        engine.dispose()

    app = FastAPI(title="StudyTrack", version="0.6.0", lifespan=lifespan)
    app.add_middleware(SessionMiddleware, secret_key=secret, session_cookie="studytrack_session",
                       same_site="lax", https_only=os.getenv("COOKIE_SECURE", "false").lower() == "true")
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Retain field-specific validation while never echoing raw input, including passwords.
        details = [{"loc": list(error["loc"]), "msg": error["msg"], "type": error["type"]}
                   for error in exc.errors()]
        return JSONResponse(status_code=422, content={"detail": details})

    def db_session():
        with sessions() as db:
            yield db

    def authenticated_user(request: Request, db: Session = Depends(db_session)) -> User:
        uid = request.session.get("user_id")
        if not isinstance(uid, int):
            raise HTTPException(status_code=401, detail="Please sign in first.")
        user = db.get(User, uid)
        if user is None:
            request.session.clear()
            raise HTTPException(status_code=401, detail="Session expired. Please sign in again.")
        return user

    def own_assignment(db: Session, user: User, ident: int) -> Assignment:
        item = db.scalar(select(Assignment).where(Assignment.id == ident, Assignment.user_id == user.id))
        if item is None:
            raise HTTPException(status_code=404, detail="Assignment not found.")
        return item

    @app.get("/")
    def index():
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/health")
    def health(db: Session = Depends(db_session)):
        db.execute(select(1)).one()
        return {"status": "ok", "database": "connected"}

    @app.get("/version")
    def version() -> dict[str, str]:
        return {"revision": os.getenv("STUDYTRACK_REVISION", "local")}

    @app.post("/api/register", status_code=201)
    def register(payload: RegisterPayload, request: Request, db: Session = Depends(db_session)):
        if db.scalar(select(User.id).where(User.email == payload.email)) is not None:
            raise HTTPException(status_code=409, detail="An account with that email already exists.")
        user = User(name=payload.name, email=payload.email, password_hash=make_password_hash(payload.password))
        db.add(user)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            raise HTTPException(status_code=409, detail="An account with that email already exists.") from None
        db.refresh(user)
        request.session.clear()
        request.session["user_id"] = user.id
        return {"name": user.name, "email": user.email}

    @app.post("/api/login")
    def login(payload: LoginPayload, request: Request, db: Session = Depends(db_session)):
        user = db.scalar(select(User).where(User.email == payload.email.strip().lower()))
        if user is None or not verify_password(payload.password, user.password_hash):
            raise HTTPException(status_code=401, detail="Invalid email or password.")
        request.session.clear()
        request.session["user_id"] = user.id
        return {"name": user.name, "email": user.email}

    @app.post("/api/logout")
    def logout(request: Request):
        request.session.clear()
        return {"message": "Signed out."}

    @app.get("/api/me")
    def me(user: User = Depends(authenticated_user)):
        return {"name": user.name, "email": user.email}

    @app.get("/api/assignments")
    def list_assignments(user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        items = db.scalars(select(Assignment).where(Assignment.user_id == user.id).order_by(Assignment.due_date, Assignment.id)).all()
        return [serialize_assignment(item) for item in items]

    @app.post("/api/assignments", status_code=201)
    def create_assignment(payload: AssignmentPayload, user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        item = Assignment(user_id=user.id, **payload.model_dump())
        db.add(item)
        db.commit()
        db.refresh(item)
        return serialize_assignment(item)

    @app.put("/api/assignments/{assignment_id}")
    def update_assignment(assignment_id: int, payload: AssignmentPayload, user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        item = own_assignment(db, user, assignment_id)
        for field, value in payload.model_dump().items():
            setattr(item, field, value)
        db.commit()
        db.refresh(item)
        return serialize_assignment(item)

    @app.patch("/api/assignments/{assignment_id}/completion")
    def set_completion(assignment_id: int, payload: CompletionPayload, user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        item = own_assignment(db, user, assignment_id)
        item.completed = payload.completed
        db.commit()
        return serialize_assignment(item)

    @app.delete("/api/assignments/{assignment_id}")
    def delete_assignment(assignment_id: int, user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        item = own_assignment(db, user, assignment_id)
        db.delete(item)
        db.commit()
        return {"deleted": True}

    @app.post("/api/plan")
    def plan(payload: PlanPayload, user: User = Depends(authenticated_user), db: Session = Depends(db_session)):
        items = list(db.scalars(select(Assignment).where(Assignment.user_id == user.id)).all())
        fallback = fallback_plan(items, payload.available_minutes)
        if not items or not any(not item.completed for item in items):
            return {"mode": "fallback", "confidence": None, "items": [], "notice": "Add an active assignment to create a plan."}
        if not payload.allow_external_ai:
            try:
                suggestions, confidence = local_ml_plan(items, payload.available_minutes)
                if confidence >= 0.70:
                    return {"mode": "ai", "engine": "local_ml", "confidence": confidence,
                            "items": suggestions, "notice": "Local ML study suggestions (trained on synthetic cases; not calibrated or proven to improve results). You can change the order."}
                return {"mode": "fallback", "engine": "deadline", "confidence": confidence,
                        "items": fallback, "notice": "Local model confidence below 0.70. Showing a deadline-first plan."}
            except (ValueError, TypeError, RuntimeError) as exc:
                logger.warning("Local planner unavailable: %s", type(exc).__name__)
                return {"mode": "fallback", "engine": "deadline", "confidence": None, "items": fallback,
                        "notice": "Local planner unavailable; showing a deadline-first plan."}
        try:
            suggestions, confidence = external_ai_plan(items, payload.available_minutes)
            if confidence < 0.70:
                return {"mode": "fallback", "engine": "deadline", "confidence": confidence, "items": fallback,
                        "notice": "AI confidence was below 0.70; showing a deadline-first plan."}
            return {"mode": "ai", "engine": "external_llm", "confidence": confidence, "items": suggestions,
                    "notice": "AI suggestions are optional and can be adjusted. Confidence is model-reported, not calibrated."}
        except (RuntimeError, ValueError, KeyError, TypeError, IndexError, TimeoutError,
                OSError, http.client.HTTPException, json.JSONDecodeError) as exc:
            logger.warning("AI recommendation unavailable: %s", type(exc).__name__)
            return {"mode": "fallback", "engine": "deadline", "confidence": None, "items": fallback,
                    "notice": "AI unavailable; showing a deadline-first plan. Your assignments were not changed."}

    return app


app = create_app(secret_key=os.getenv("SESSION_SECRET") or ("local-" + secrets.token_urlsafe(32)))
