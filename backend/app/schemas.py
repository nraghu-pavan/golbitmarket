from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class JournalIn(BaseModel):
    justification: str | None = None
    setup: str | None = Field(default=None, max_length=64)
    tags: list[str] | str | None = None
    mistakes: list[str] | str | None = None
    rating: int | None = Field(default=None, ge=1, le=5)
    emotion: str | None = Field(default=None, max_length=32)
    followed_plan: bool | None = None
    notes: str | None = None
    screenshot_url: str | None = Field(default=None, max_length=512)


class TradeIn(BaseModel):
    ticket: str | None = Field(default=None, max_length=64)
    account: str | None = Field(default=None, max_length=64)
    symbol: str = Field(min_length=1, max_length=32)
    side: str = Field(pattern="^(buy|sell)$")
    volume: float = 0.0
    open_time: datetime
    close_time: datetime | None = None
    open_price: float | None = None
    close_price: float | None = None
    sl: float | None = None
    tp: float | None = None
    commission: float = 0.0
    swap: float = 0.0
    fee: float = 0.0
    profit: float = 0.0
    comment: str | None = None
    journal: JournalIn | None = None


class LoginIn(BaseModel):
    email: str
    password: str


class RegisterIn(BaseModel):
    email: str
    password: str = Field(min_length=12, max_length=128)


class TokenIn(BaseModel):
    token: str


class ForgotPasswordIn(BaseModel):
    email: str


class ResetPasswordIn(BaseModel):
    token: str
    password: str = Field(min_length=12, max_length=128)


class ChangePasswordIn(BaseModel):
    current_password: str
    new_password: str = Field(min_length=12, max_length=128)


class TradingAccountIn(BaseModel):
    account_number: str = Field(min_length=1, max_length=64)
    investor_password: str = Field(min_length=1, max_length=128)
    server: str = Field(min_length=1, max_length=128)
    broker_name: str = Field(min_length=1, max_length=128)
    platform: str = Field(pattern="^(mt4|mt5)$")


class SettingsIn(BaseModel):
    title: str | None = None
    subtitle: str | None = None
    currency: str | None = None
    starting_balance: float | None = None
    server_utc_offset: float | None = Field(default=None, ge=-12, le=14)
    display_tz: str | None = None
    setups: list[str] | None = None
    mistakes: list[str] | None = None
    tags: list[str] | None = None


class AgentPayload(BaseModel):
    """Push format for the future VPS sync agent (one item per closed position)."""
    account: str
    trades: list[dict] = []
    cash: list[dict] = []
    checkpoint_time: datetime | None = None
    full: bool = False
