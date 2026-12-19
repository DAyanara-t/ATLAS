import os
from datetime import datetime, timezone
from dotenv import load_dotenv
from sqlalchemy import create_engine, String, DateTime, ForeignKey, Integer, JSON, CheckConstraint, Numeric, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

load_dotenv()
engine = create_engine(os.getenv('DATABASE_URL', 'postgresql+psycopg://atlas:atlas-demo-local-only@localhost:5433/atlas'), pool_pre_ping=True)
Session = sessionmaker(engine, expire_on_commit=False)

class Base(DeclarativeBase):
    pass

class Batch(Base):
    __tablename__ = 'batches'
    id: Mapped[str] = mapped_column(String(36), primary_key=True)
    filename: Mapped[str] = mapped_column(String(180))
    status: Mapped[str] = mapped_column(String(30), default='queued', index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    # Original CSV rows are append-only via this application's API.
    raw: Mapped[list] = mapped_column(JSON)
    result: Mapped[dict] = mapped_column(JSON, default=dict)
    error: Mapped[str | None] = mapped_column(String(300), nullable=True)

class Sale(Base):
    __tablename__ = 'sales'
    __table_args__ = (CheckConstraint('quantity > 0'), CheckConstraint('unit_price >= 0'), CheckConstraint('total >= 0'))
    sale_id: Mapped[str] = mapped_column(String(80), primary_key=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey('batches.id'), index=True)
    branch: Mapped[str] = mapped_column(String(80), index=True)
    date: Mapped[str] = mapped_column(String(10), index=True)
    sku: Mapped[str] = mapped_column(String(40), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[float] = mapped_column(Numeric(14, 2))
    total: Mapped[float] = mapped_column(Numeric(14, 2))
    detail: Mapped[dict] = mapped_column(JSON)

class Audit(Base):
    __tablename__ = 'audit'
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    batch_id: Mapped[str] = mapped_column(ForeignKey('batches.id'), index=True)
    event: Mapped[str] = mapped_column(String(40))
    detail: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))

def init_db():
    with engine.begin() as conn:
        if engine.dialect.name == 'postgresql':
            conn.execute(text('SELECT pg_advisory_xact_lock(827411)'))
        Base.metadata.create_all(conn)
