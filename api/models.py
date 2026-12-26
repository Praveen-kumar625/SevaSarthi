"""
Database models for the citizen services platform.

Uses SQLAlchemy ORM for database abstraction. Default: SQLite for demo.
Production: switch to PostgreSQL by changing DATABASE_URL in .env.

    SQLite:      sqlite:///data/citizens.db
    PostgreSQL:  postgresql://user:pass@host/dbname
"""

# Author: Praveen Kumar Jayswal

import os
from datetime import datetime, timezone

from dotenv import load_dotenv
from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    create_engine,
)
from sqlalchemy.orm import declarative_base, sessionmaker

load_dotenv()

def normalize_database_url(url: str) -> str:
    """Use the installed psycopg2 driver for plain PostgreSQL URLs.

    Render gives postgresql:// (or postgres://) connection strings.
    SQLAlchemy reads a plain postgresql:// URL as the psycopg v3
    driver, which this project does not install; it ships
    psycopg2-binary. Rewrite plain URLs to postgresql+psycopg2://.
    URLs that already name a driver, and SQLite URLs, pass through.
    """
    if url.startswith("postgres://"):
        return "postgresql+psycopg2://" + url[len("postgres://"):]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg2://" + url[len("postgresql://"):]
    return url


DATABASE_URL = normalize_database_url(
    os.getenv("DATABASE_URL", "sqlite:///data/citizens.db")
)

engine = create_engine(DATABASE_URL, echo=False, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine)
Base = declarative_base()


# Author: Praveen Kumar Jayswal — Citizen model with Aadhaar hash
class Citizen(Base):
    """Mock citizen record for identity verification."""

    __tablename__ = "citizens"

    id = Column(Integer, primary_key=True, autoincrement=True)
    aadhaar_hash = Column(String, nullable=False, unique=True, index=True)
    first_name = Column(String, nullable=False)
    last_name = Column(String, nullable=False)
    father_name = Column(String, nullable=False, default="")
    date_of_birth = Column(String, nullable=False)  # DD/MM/YYYY
    gender = Column(String, nullable=False, default="M")  # M or F
    phone_number = Column(String, nullable=True, index=True)  # E.164 format (+91xxxxxxxxxx)
    language_preference = Column(String, nullable=False, default="en")
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class Application(Base):
    """Citizen service applications (1:N with Citizen)."""

    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    citizen_id = Column(Integer, ForeignKey("citizens.id"), nullable=False, index=True)
    application_ref = Column(String, unique=True, nullable=False, index=True)
    service_type = Column(String, nullable=False)  # passport, id_card, driver_license, civil_registry
    status = Column(String, nullable=False, default="pending")  # pending, in_review, approved, rejected, additional_docs_needed
    notes = Column(String, nullable=True)  # Detail, for example "Missing Aadhaar copy"
    submitted_date = Column(String, nullable=True)  # YYYY-MM-DD
    last_updated = Column(String, nullable=True)  # YYYY-MM-DD
    office = Column(String, nullable=True)  # Processing office
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


# Author: Praveen Kumar Jayswal — AuthAuditLog audit trail (method: aadhaar_dob / app_ref_lastname)
class AuthAuditLog(Base):
    """Audit trail for authentication attempts. No raw PII stored."""

    __tablename__ = "auth_audit_log"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    session_id = Column(String, nullable=False, index=True)
    method = Column(String, nullable=False)  # "aadhaar_dob" or "app_ref_lastname"
    attempt_number = Column(Integer, nullable=False)
    result = Column(String, nullable=False)  # "success" or "failure"
    citizen_id_hash = Column(String, nullable=True)  # SHA-256 hash, null on failure
    failure_reason = Column(String, nullable=True)


class Appointment(Base):
    """Booked appointments for citizens."""

    __tablename__ = "appointments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    citizen_id = Column(Integer, ForeignKey("citizens.id"), nullable=False, index=True)
    service_type = Column(String, nullable=False)  # passport, id_card, driver_license, etc.
    appointment_date = Column(String, nullable=False)  # YYYY-MM-DD
    appointment_time = Column(String, nullable=False)  # HH:MM
    office = Column(String, nullable=False)
    status = Column(String, nullable=False, default="confirmed")  # confirmed, cancelled, completed
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class DocumentRequest(Base):
    """Document preparation requests from citizens."""

    __tablename__ = "document_requests"

    id = Column(Integer, primary_key=True, autoincrement=True)
    citizen_id = Column(Integer, ForeignKey("citizens.id"), nullable=False, index=True)
    document_type = Column(String, nullable=False)  # birth_certificate, residence_cert, etc.
    request_ref = Column(String, unique=True, nullable=False)  # DOC-YYYY-NNNN
    status = Column(String, nullable=False, default="processing")  # processing, ready, delivered
    estimated_days = Column(Integer, nullable=False, default=5)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))


class ConversationLog(Base):
    """Analytics log for every Custom LLM request."""

    __tablename__ = "conversation_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    timestamp = Column(DateTime, default=lambda: datetime.now(timezone.utc), nullable=False)
    conversation_id = Column(String, nullable=False, index=True)
    intent = Column(String, nullable=True)  # status_check, appointment_book, faq, etc.
    workflow_node = Column(String, nullable=True)  # from [NODE:xxx] marker
    auth_status = Column(String, nullable=False, default="unauthenticated")
    citizen_id = Column(Integer, nullable=True)
    language = Column(String, nullable=False, default="en")
    message_count = Column(Integer, nullable=False, default=0)
    response_time_ms = Column(Integer, nullable=True)  # LangGraph processing time
    rag_query = Column(String, nullable=True)  # RAG search query (if faq intent)
    rag_score = Column(Float, nullable=True)  # Top RAG result relevance score
    intent_classify_ms = Column(Integer, nullable=True)  # Intent classification time
    service_node_name = Column(String, nullable=True)  # which LangGraph service node ran
    tool_chain_triggered = Column(String, nullable=True)  # tool chain (e.g. "status->rag_docs")
    api_calls_count = Column(Integer, nullable=True)  # number of API calls made by node


# Author: Praveen Kumar Jayswal — Government service offices (Indian cities)
class Office(Base):
    """Government service offices with working hours and supported services."""

    __tablename__ = "offices"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String, nullable=False, unique=True)
    city = Column(String, nullable=False, default="New Delhi")
    services = Column(String, nullable=False)  # Comma-separated: "passport,id_card"
    open_time = Column(String, nullable=False, default="09:00")  # HH:MM
    close_time = Column(String, nullable=False, default="17:00")  # HH:MM
    slot_duration_min = Column(Integer, nullable=False, default=60)  # Minutes per slot


def init_db():
    """Create all tables if they don't exist."""
    Base.metadata.create_all(engine)


def get_db():
    """Get a database session. Use as context manager or FastAPI dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
