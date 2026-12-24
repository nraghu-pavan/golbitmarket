"""Database engine and session. SQLite locally, Postgres when DATABASE_URL is set."""
from __future__ import annotations

from collections.abc import Iterator

from sqlalchemy import create_engine, event, inspect, select, text, update
from sqlalchemy.schema import CreateIndex, DropIndex
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from . import config

_is_sqlite = config.DATABASE_URL.startswith("sqlite")

engine = create_engine(
    config.DATABASE_URL,
    connect_args={"check_same_thread": False} if _is_sqlite else {},
    pool_pre_ping=not _is_sqlite,
)

if _is_sqlite:
    @event.listens_for(engine, "connect")
    def _sqlite_pragmas(dbapi_conn, _):  # pragma: no cover
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    from . import models  # noqa: F401  (register tables)
    Base.metadata.create_all(engine)
    _migrate_customer_ownership()
    _assign_legacy_data()


def _migrate_customer_ownership() -> None:
    tables = ("trades", "cash_flows", "import_batches", "sync_state")
    inspector = inspect(engine)
    with engine.begin() as conn:
        for table in tables:
            if "owner_id" not in {column["name"] for column in inspector.get_columns(table)}:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN owner_id INTEGER"))
            conn.execute(text(f"CREATE INDEX IF NOT EXISTS ix_{table}_owner_id ON {table} (owner_id)"))
        user_columns = {column["name"] for column in inspector.get_columns("users")}
        if "accounts_used" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN accounts_used INTEGER NOT NULL DEFAULT 0"))
        if "is_admin" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN is_admin BOOLEAN NOT NULL DEFAULT FALSE"))
        if "approved_at" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN approved_at DATETIME"))
        if "rejected_at" not in user_columns:
            conn.execute(text("ALTER TABLE users ADD COLUMN rejected_at DATETIME"))
    if _is_sqlite:
        _migrate_sqlite_owner_uniqueness()
    elif engine.dialect.name == "postgresql":
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE trades DROP CONSTRAINT IF EXISTS uq_trade_account_ticket"))
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_trade_owner_account_ticket_idx "
                "ON trades (owner_id, account, ticket)"
            ))
            conn.execute(text("ALTER TABLE cash_flows DROP CONSTRAINT IF EXISTS uq_cash_account_ticket"))
            conn.execute(text(
                "CREATE UNIQUE INDEX IF NOT EXISTS uq_cash_owner_account_ticket_idx "
                "ON cash_flows (owner_id, account, ticket)"
            ))


def _migrate_sqlite_owner_uniqueness() -> None:
    from .models import CashFlow, Trade

    for model, table_name in ((Trade, "trades"), (CashFlow, "cash_flows")):
        constraints = inspect(engine).get_unique_constraints(table_name)
        if not any(tuple(item.get("column_names") or ()) == ("account", "ticket") for item in constraints):
            continue

        table = model.__table__
        temp_name = f"{table_name}_owner_migration"
        temp = table.to_metadata(Base.metadata, name=temp_name)
        temp_indexes = list(temp.indexes)
        for index in temp_indexes:
            index.name = f"{index.name}_owner_migration"
        columns = [column.name for column in table.columns]
        quoted = ", ".join(f'"{name}"' for name in columns)
        with engine.connect() as conn:
            conn.exec_driver_sql("PRAGMA foreign_keys=OFF")
            try:
                temp.create(conn)
                conn.execute(text(
                    f"INSERT INTO {temp_name} ({quoted}) SELECT {quoted} FROM {table_name}"
                ))
                conn.execute(text(f"DROP TABLE {table_name}"))
                conn.execute(text(f"ALTER TABLE {temp_name} RENAME TO {table_name}"))
                for index in temp_indexes:
                    conn.execute(DropIndex(index))
                for index in table.indexes:
                    conn.execute(CreateIndex(index))
                conn.commit()
            except Exception:
                conn.rollback()
                raise
            finally:
                conn.exec_driver_sql("PRAGMA foreign_keys=ON")


def _assign_legacy_data() -> None:
    from . import auth, config, settings_store
    from .models import CashFlow, ImportBatch, Setting, SyncState, Trade, User, utcnow

    if not config.INITIAL_OWNER_EMAIL:
        return
    with SessionLocal() as db:
        owner = db.scalar(select(User).where(User.email == config.INITIAL_OWNER_EMAIL))
        if owner is None:
            try:
                password_hash = auth.hash_password(config.ADMIN_PASSWORD)
            except ValueError as exc:
                raise RuntimeError(
                    "Set ADMIN_PASSWORD to at least 12 characters before configuring INITIAL_OWNER_EMAIL."
                ) from exc
            owner = User(
                email=config.INITIAL_OWNER_EMAIL,
                password_hash=password_hash,
                verified_at=utcnow(),
                approved_at=utcnow(),
                is_admin=True,
                package="default",
                account_limit=config.ACCOUNT_LIMIT,
            )
            db.add(owner)
            db.flush()
        else:
            owner.is_admin = True
            owner.verified_at = owner.verified_at or utcnow()
            owner.approved_at = owner.approved_at or utcnow()

        for model in (Trade, CashFlow, ImportBatch, SyncState):
            db.execute(update(model).where(model.owner_id.is_(None)).values(owner_id=owner.id))

        for setting in db.scalars(select(Setting).where(Setting.key.in_(settings_store.DEFAULTS))):
            namespaced_key = f"user:{owner.id}:{setting.key}"
            if db.get(Setting, namespaced_key) is None:
                setting.key = namespaced_key
            else:
                db.delete(setting)
        db.commit()
