"""
Database Engine & Session Management for Quantitative Risk Engine.
Handles SQLite and PostgreSQL connection pools with unified interface.
Properly normalizes Windows file path URLs with forward slashes.
"""

import os
from pathlib import Path
from contextlib import contextmanager
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session
from config.settings import settings

Base = declarative_base()

def normalize_database_url(url: str) -> str:
    """Normalizes SQLite URLs on Windows to use valid forward slashes."""
    if not url:
        return "sqlite:///market_data.db"
    if url.startswith("sqlite"):
        prefix = "sqlite:///"
        raw_path = url[len(prefix):]
        # Replace backslashes with forward slashes for SQLite URI compliance
        norm_path = raw_path.replace("\\", "/")
        return f"{prefix}{norm_path}"
    return url

def get_engine(database_url: str = None):
    raw_url = database_url or settings.DATABASE_URL
    url = normalize_database_url(raw_url)
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        engine = create_engine(url, connect_args=connect_args)
    else:
        # PostgreSQL with connection pool
        engine = create_engine(url, pool_size=10, max_overflow=20, pool_pre_ping=True)
    return engine

engine = get_engine()
session_factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
SessionLocal = scoped_session(session_factory)

@contextmanager
def get_session():
    """Provide a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def init_db(engine_instance=None):
    """Initializes tables in database."""
    from database.schema import (
        CandleModel,
        OrderModel,
        TradeModel,
        MarketRegimeModel,
        StrategyPerformanceModel,
        BacktestRunModel,
        CopilotAuditLogModel
    )
    target_engine = engine_instance or engine
    Base.metadata.create_all(bind=target_engine)
    return True
