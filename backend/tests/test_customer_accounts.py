from __future__ import annotations

import atexit
import os
import sys
import tempfile
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from unittest.mock import patch

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[2]
TEST_DATA = tempfile.TemporaryDirectory(prefix="gbpips-customer-tests-")
os.environ.update({
    "DATA_DIR": TEST_DATA.name,
    "DATABASE_URL": f"sqlite:///{(Path(TEST_DATA.name) / 'journal.db').as_posix()}",
    "SECRET_KEY": "test-key-not-for-production-" * 3,
    "INITIAL_OWNER_EMAIL": "",
    "ADMIN_PASSWORD": "Local-bootstrap-password-123",
    "DEV_EMAIL_LINKS": "true",
    "METAAPI_TOKEN": "",
})
sys.path.insert(0, str(ROOT / "backend"))

from app import auth, db  # noqa: E402
from app import config  # noqa: E402
from app.routers import accounts as account_routes  # noqa: E402
from app.main import app  # noqa: E402
from app.models import TradingAccount, User, utcnow  # noqa: E402


def _cleanup_test_database():
    db.engine.dispose()
    TEST_DATA.cleanup()


atexit.register(_cleanup_test_database)


class CustomerAccountTests(unittest.TestCase):
    def setUp(self):
        self.saved_metaapi_token = config.METAAPI_TOKEN
        self.saved_registration_mode = config.REGISTRATION_MODE
        config.REGISTRATION_MODE = "email"
        with db.engine.begin() as connection:
            for table in reversed(db.Base.metadata.sorted_tables):
                connection.execute(table.delete())
        self.links: list[str] = []
        self.mail_patch = patch(
            "app.routers.auth_routes.send_account_link",
            side_effect=lambda _email, _subject, url, _action: self.links.append(url),
        )
        self.mail_patch.start()
        self.client = TestClient(app)
        self.client.__enter__()

    def tearDown(self):
        self.client.__exit__(None, None, None)
        self.mail_patch.stop()
        config.METAAPI_TOKEN = self.saved_metaapi_token
        config.REGISTRATION_MODE = self.saved_registration_mode

    def test_manual_approval_works_without_email_and_requires_admin(self):
        config.REGISTRATION_MODE = "admin_approval"
        with db.SessionLocal() as session:
            session.add(User(
                email="admin@example.com",
                password_hash=auth.hash_password("Initial-admin-password-123"),
                verified_at=utcnow(),
                approved_at=utcnow(),
                is_admin=True,
            ))
            session.commit()

        registration = self.client.post("/api/auth/register", json={
            "email": "pending@example.com",
            "password": "Pending-customer-password-123",
        })
        self.assertEqual(registration.status_code, 201, registration.text)
        self.assertEqual(self.links, [])
        self.assertTrue(registration.json()["approval_required"])
        self.assertIn("try again tomorrow", registration.json()["message"])
        with db.SessionLocal() as session:
            pending_user = session.query(User).filter_by(email="pending@example.com").one()
            self.assertIsNone(pending_user.verified_at)
            self.assertIsNone(pending_user.approved_at)
            self.assertNotEqual(pending_user.password_hash, "Pending-customer-password-123")

        pending_login = self.client.post("/api/auth/login", json={
            "email": "pending@example.com",
            "password": "Pending-customer-password-123",
        })
        self.assertEqual(pending_login.status_code, 403)
        self.assertIn("awaiting administrator approval", pending_login.json()["detail"])

        admin_login = self.client.post("/api/auth/login", json={
            "email": "admin@example.com",
            "password": "Initial-admin-password-123",
        })
        self.assertEqual(admin_login.status_code, 200, admin_login.text)
        admin_headers = {"Authorization": f"Bearer {admin_login.json()['token']}"}
        pending = self.client.get("/api/admin/users/pending", headers=admin_headers)
        self.assertEqual(pending.status_code, 200, pending.text)
        self.assertEqual([item["email"] for item in pending.json()], ["pending@example.com"])

        pending_id = pending.json()[0]["id"]
        approval = self.client.post(f"/api/admin/users/{pending_id}/approve", headers=admin_headers)
        self.assertEqual(approval.status_code, 200, approval.text)
        customer_login = self.client.post("/api/auth/login", json={
            "email": "pending@example.com",
            "password": "Pending-customer-password-123",
        })
        self.assertEqual(customer_login.status_code, 200, customer_login.text)

        denied = self.client.get("/api/admin/users/pending", headers={
            "Authorization": f"Bearer {customer_login.json()['token']}",
        })
        self.assertEqual(denied.status_code, 403)

        rejected_registration = self.client.post("/api/auth/register", json={
            "email": "rejected@example.com",
            "password": "Rejected-customer-password-123",
        })
        self.assertEqual(rejected_registration.status_code, 201, rejected_registration.text)
        rejected_item = next(
            item for item in self.client.get("/api/admin/users/pending", headers=admin_headers).json()
            if item["email"] == "rejected@example.com"
        )
        rejection = self.client.post(
            f"/api/admin/users/{rejected_item['id']}/reject", headers=admin_headers,
        )
        self.assertEqual(rejection.status_code, 200, rejection.text)
        rejected_login = self.client.post("/api/auth/login", json={
            "email": "rejected@example.com",
            "password": "Rejected-customer-password-123",
        })
        self.assertEqual(rejected_login.status_code, 403)
        self.assertIn("not approved", rejected_login.json()["detail"])

    def test_configured_initial_owner_is_a_verified_admin(self):
        with patch.object(config, "INITIAL_OWNER_EMAIL", "owner@example.com"), patch.object(
            config, "ADMIN_PASSWORD", "Strong-initial-owner-password-123",
        ):
            db._assign_legacy_data()

        with db.SessionLocal() as session:
            owner = session.query(User).one()
            self.assertEqual(owner.email, "owner@example.com")
            self.assertTrue(owner.is_admin)
            self.assertIsNotNone(owner.verified_at)
            self.assertIsNotNone(owner.approved_at)
            self.assertTrue(auth.verify_password("Strong-initial-owner-password-123", owner.password_hash))

    def register(self, email: str, password: str) -> str:
        response = self.client.post("/api/auth/register", json={"email": email, "password": password})
        self.assertEqual(response.status_code, 201, response.text)
        token = parse_qs(urlparse(self.links[-1]).query)["token"][0]
        response = self.client.post("/api/auth/verify", json={"token": token})
        self.assertEqual(response.status_code, 200, response.text)
        response = self.client.post("/api/auth/login", json={"email": email, "password": password})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()["token"]

    def test_registration_password_recovery_and_password_change(self):
        response = self.client.post(
            "/api/auth/register",
            json={"email": "trader@example.com", "password": "Long-password-123"},
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(
            self.client.post("/api/auth/login", json={
                "email": "trader@example.com", "password": "Long-password-123",
            }).status_code,
            403,
        )

        verify_token = parse_qs(urlparse(self.links[-1]).query)["token"][0]
        self.assertEqual(self.client.post("/api/auth/verify", json={"token": verify_token}).status_code, 200)
        login = self.client.post("/api/auth/login", json={
            "email": "trader@example.com", "password": "Long-password-123",
        })
        self.assertEqual(login.status_code, 200)
        old_token = login.json()["token"]

        self.client.post("/api/auth/forgot-password", json={"email": "trader@example.com"})
        reset_token = parse_qs(urlparse(self.links[-1]).query)["token"][0]
        reset = self.client.post("/api/auth/reset-password", json={
            "token": reset_token, "password": "Another-long-password-456",
        })
        self.assertEqual(reset.status_code, 200, reset.text)
        self.assertEqual(self.client.get("/api/auth/me", headers={
            "Authorization": f"Bearer {old_token}",
        }).status_code, 401)

        fresh = self.client.post("/api/auth/login", json={
            "email": "trader@example.com", "password": "Another-long-password-456",
        })
        self.assertEqual(fresh.status_code, 200)
        change = self.client.put("/api/auth/password", headers={
            "Authorization": f"Bearer {fresh.json()['token']}",
        }, json={
            "current_password": "Another-long-password-456",
            "new_password": "Final-long-password-789",
        })
        self.assertEqual(change.status_code, 200, change.text)

    def test_customer_data_isolation_and_default_account_limit(self):
        token_a = self.register("one@example.com", "Customer-one-password-123")
        headers_a = {"Authorization": f"Bearer {token_a}"}
        trade = self.client.post("/api/trades", headers=headers_a, json={
            "ticket": "private-trade", "account": "1001", "symbol": "GBPUSD", "side": "buy",
            "open_time": "2026-01-01T10:00:00", "profit": 20,
        })
        self.assertEqual(trade.status_code, 200, trade.text)

        token_b = self.register("two@example.com", "Customer-two-password-456")
        headers_b = {"Authorization": f"Bearer {token_b}"}
        self.assertEqual(self.client.get("/api/trades", headers=headers_b).json()["items"], [])
        same_ticket = self.client.post("/api/trades", headers=headers_b, json={
            "ticket": "private-trade", "account": "1001", "symbol": "GBPUSD", "side": "buy",
            "open_time": "2026-01-01T10:00:00", "profit": 5,
        })
        self.assertEqual(same_ticket.status_code, 200, same_ticket.text)
        self.assertNotEqual(same_ticket.json()["id"], trade.json()["id"])
        self.assertEqual(
            self.client.get(f"/api/trades/{trade.json()['id']}", headers=headers_b).status_code,
            404,
        )

        user_b = self.client.get("/api/auth/me", headers=headers_b).json()
        with db.SessionLocal() as session:
            session.add_all([
                TradingAccount(
                    owner_id=user_b["id"], account_number=str(index), password_ciphertext="ciphertext",
                    server="test-server", broker_name="Test broker", platform="mt5",
                )
                for index in range(3)
            ])
            session.query(User).filter(User.id == user_b["id"]).update({"accounts_used": 3})
            session.commit()
        over_limit = self.client.post("/api/accounts", headers=headers_b, json={
            "account_number": "fourth", "investor_password": "read-only-password",
            "server": "test-server", "broker_name": "Test broker", "platform": "mt5",
        })
        self.assertEqual(over_limit.status_code, 409, over_limit.text)

    def test_metaapi_account_connection_encrypts_password_and_detects_currency(self):
        token = self.register("broker-user@example.com", "Broker-user-password-123")
        headers = {"Authorization": f"Bearer {token}"}
        config.METAAPI_TOKEN = "test-metaapi-token"

        class FakeConnection:
            async def connect(self):
                return None

            async def wait_synchronized(self, timeout_in_seconds=12):
                return None

            async def get_account_information(self):
                return {"currency": "GBP"}

            async def close(self):
                return None

        class FakeProviderAccount:
            id = "metaapi-account-1"
            state = "DEPLOYED"
            connection_status = "CONNECTED"

            async def deploy(self):
                return None

            async def wait_connected(self, timeout_in_seconds=8):
                return None

            async def reload(self):
                return None

            def get_rpc_connection(self):
                return FakeConnection()

        class FakeAccountApi:
            async def create_account(self, credentials):
                self.credentials = credentials
                return FakeProviderAccount()

            async def get_account(self, _account_id):
                return FakeProviderAccount()

        class FakeMetaApi:
            def __init__(self, _token):
                self.metatrader_account_api = FakeAccountApi()

            def close(self):
                return None

        with patch.object(account_routes, "MetaApi", FakeMetaApi):
            response = self.client.post("/api/accounts", headers=headers, json={
                "account_number": "9000123", "investor_password": "private-investor-password",
                "server": "Example-Live", "broker_name": "Example Broker", "platform": "mt5",
            })
        self.assertEqual(response.status_code, 201, response.text)
        self.assertEqual(response.json()["currency"], "GBP")
        self.assertEqual(response.json()["status"], "connected")
        meta = self.client.get("/api/meta", headers=headers)
        self.assertEqual(meta.json()["account_currencies"]["9000123"], "GBP")
        with db.SessionLocal() as session:
            account = session.query(TradingAccount).one()
            plaintext = account_routes._cipher().decrypt(account.password_ciphertext.encode()).decode()
            self.assertEqual(plaintext, "private-investor-password")
            self.assertNotEqual(account.password_ciphertext, plaintext)
            self.assertEqual(session.query(User).one().email, "broker-user@example.com")


if __name__ == "__main__":
    unittest.main()
