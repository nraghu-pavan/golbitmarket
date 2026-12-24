"""Tables. Trades are keyed by (account, ticket) so every import is an upsert."""
from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, String, Text,
                        UniqueConstraint)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class Trade(Base):
    """One closed (or open) position / round trip."""
    __tablename__ = "trades"
    __table_args__ = (UniqueConstraint("owner_id", "account", "ticket", name="uq_trade_owner_account_ticket"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    account: Mapped[str] = mapped_column(String(64), default="default", index=True)
    ticket: Mapped[str] = mapped_column(String(64), index=True)
    symbol: Mapped[str] = mapped_column(String(32), index=True)
    side: Mapped[str] = mapped_column(String(8))  # buy | sell
    volume: Mapped[float] = mapped_column(Float, default=0.0)
    open_time: Mapped[datetime] = mapped_column(DateTime, index=True)
    close_time: Mapped[datetime | None] = mapped_column(DateTime, index=True, nullable=True)
    open_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    close_price: Mapped[float | None] = mapped_column(Float, nullable=True)
    sl: Mapped[float | None] = mapped_column(Float, nullable=True)
    tp: Mapped[float | None] = mapped_column(Float, nullable=True)
    commission: Mapped[float] = mapped_column(Float, default=0.0)
    swap: Mapped[float] = mapped_column(Float, default=0.0)
    fee: Mapped[float] = mapped_column(Float, default=0.0)
    profit: Mapped[float] = mapped_column(Float, default=0.0)  # gross P/L
    comment: Mapped[str | None] = mapped_column(String(255), nullable=True)
    close_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    magic: Mapped[str | None] = mapped_column(String(32), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="import")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow, index=True)

    journal: Mapped["JournalEntry | None"] = relationship(
        back_populates="trade", uselist=False, cascade="all, delete-orphan", lazy="selectin")

    @property
    def net(self) -> float:
        return round((self.profit or 0) + (self.commission or 0) + (self.swap or 0) + (self.fee or 0), 2)


class JournalEntry(Base):
    """Your notes on a trade. Kept separate so re-imports never overwrite them."""
    __tablename__ = "journal"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    trade_id: Mapped[int] = mapped_column(ForeignKey("trades.id", ondelete="CASCADE"), unique=True)
    justification: Mapped[str | None] = mapped_column(Text, nullable=True)
    setup: Mapped[str | None] = mapped_column(String(64), nullable=True, index=True)
    tags: Mapped[str | None] = mapped_column(String(255), nullable=True)      # comma separated
    mistakes: Mapped[str | None] = mapped_column(String(255), nullable=True)  # comma separated
    rating: Mapped[int | None] = mapped_column(Integer, nullable=True)        # 1..5
    emotion: Mapped[str | None] = mapped_column(String(32), nullable=True)
    followed_plan: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    screenshot_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)

    trade: Mapped[Trade] = relationship(back_populates="journal")


class CashFlow(Base):
    """Deposits, withdrawals, credits. Needed for true growth %."""
    __tablename__ = "cash_flows"
    __table_args__ = (UniqueConstraint("owner_id", "account", "ticket", name="uq_cash_owner_account_ticket"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    account: Mapped[str] = mapped_column(String(64), default="default", index=True)
    ticket: Mapped[str] = mapped_column(String(64))
    time: Mapped[datetime] = mapped_column(DateTime, index=True)
    amount: Mapped[float] = mapped_column(Float)
    kind: Mapped[str] = mapped_column(String(16), default="deposit")  # deposit|withdrawal|credit|other
    comment: Mapped[str | None] = mapped_column(String(255), nullable=True)
    source: Mapped[str] = mapped_column(String(32), default="import")
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str | None] = mapped_column(Text, nullable=True)


class ImportBatch(Base):
    __tablename__ = "import_batches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    filename: Mapped[str] = mapped_column(String(255))
    fmt: Mapped[str] = mapped_column(String(32))
    account: Mapped[str] = mapped_column(String(64), default="default")
    trades_new: Mapped[int] = mapped_column(Integer, default=0)
    trades_updated: Mapped[int] = mapped_column(Integer, default=0)
    trades_unchanged: Mapped[int] = mapped_column(Integer, default=0)
    cash_new: Mapped[int] = mapped_column(Integer, default=0)
    rows_skipped: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class SyncState(Base):
    """Checkpoint for live broker sync (Exness via VPS agent or MetaApi, next phase).

    full_done=False means the next sync pulls the whole history once;
    afterwards only deals after last_deal_time are requested.
    """
    __tablename__ = "sync_state"
    source: Mapped[str] = mapped_column(String(32), primary_key=True)
    owner_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    account: Mapped[str] = mapped_column(String(64), default="default")
    full_done: Mapped[bool] = mapped_column(Boolean, default=False)
    last_deal_time: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_ticket: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str | None] = mapped_column(String(255), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow, onupdate=utcnow)


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    verified_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verification_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    verification_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    reset_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    reset_expires: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    rejected_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    package: Mapped[str] = mapped_column(String(32), default="default")
    account_limit: Mapped[int] = mapped_column(Integer, default=3)
    accounts_used: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)


class TradingAccount(Base):
    __tablename__ = "trading_accounts"
    __table_args__ = (UniqueConstraint("owner_id", "account_number", "server", name="uq_user_trading_account"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    account_number: Mapped[str] = mapped_column(String(64))
    password_ciphertext: Mapped[str] = mapped_column(Text)
    server: Mapped[str] = mapped_column(String(128))
    broker_name: Mapped[str] = mapped_column(String(128))
    platform: Mapped[str] = mapped_column(String(8))
    metaapi_account_id: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    currency: Mapped[str | None] = mapped_column(String(8), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="pending")
    status_message: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=utcnow)
