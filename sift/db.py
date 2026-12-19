import os
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import DateTime, Float, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DEFAULT_DB = Path(__file__).resolve().parent.parent / "sift.db"
DATABASE_URL = os.getenv("SIFT_DATABASE_URL", f"sqlite:///{DEFAULT_DB}")

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


class Base(DeclarativeBase):
    pass


class OptimizationRun(Base):
    __tablename__ = "optimization_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    original_prompt: Mapped[str] = mapped_column(Text)
    optimized_prompt: Mapped[str] = mapped_column(Text)
    original_tokens: Mapped[int] = mapped_column(Integer)
    optimized_tokens: Mapped[int] = mapped_column(Integer)
    tokens_saved: Mapped[int] = mapped_column(Integer)
    monthly_calls: Mapped[int] = mapped_column(Integer, default=50_000)
    monthly_usd_saved: Mapped[float] = mapped_column(Float)
    monthly_wh_saved: Mapped[float] = mapped_column(Float)
    monthly_co2_saved_g: Mapped[float] = mapped_column(Float)
    preservation_pct: Mapped[float] = mapped_column(Float, default=100.0)
    recommended_model: Mapped[str] = mapped_column(String(120))
    notes: Mapped[str] = mapped_column(Text, default="")


def init_db() -> None:
    Base.metadata.create_all(bind=engine)
