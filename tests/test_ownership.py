"""Integration suite for tests/run-postgres. Never connect to a configured service DB."""
import os
import secrets
import unittest
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

if os.environ.get("DB_HOST") != "history-tests-db" or os.environ.get("DB_NAME") != "history_test":
    raise unittest.SkipTest("Use tests/run-postgres to start an isolated database")

os.environ["BASIC_AUTH_USER"] = "test-service"
os.environ["BASIC_AUTH_PASSWORD"] = secrets.token_hex(24)

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

from app.db import engine
from app.main import app, initialize_schema

OWNER = "X-Workspace-Owner"
LEGACY = "00000000-0000-0000-0000-000000000001"
AUTH = (os.environ["BASIC_AUTH_USER"], os.environ["BASIC_AUTH_PASSWORD"])
MESSAGE = {"role": "user", "content": "Private question", "meta": {"kind": "test"}}


class Ownership(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        # Reproduce the pre-KAN-9 schema and an existing conversation.
        with engine.begin() as conn:
            conn.exec_driver_sql("""
                CREATE TABLE chats (
                    id serial PRIMARY KEY, name varchar(255) NOT NULL,
                    created_at timestamptz NOT NULL DEFAULT now(),
                    updated_at timestamptz NOT NULL DEFAULT now(),
                    last_activity_at timestamptz NOT NULL DEFAULT now()
                );
                CREATE TABLE messages (
                    id serial PRIMARY KEY, chat_id integer NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
                    role varchar(32) NOT NULL, content text NOT NULL, meta jsonb,
                    created_at timestamptz NOT NULL DEFAULT now()
                );
                INSERT INTO chats (name) VALUES ('Existing');
                INSERT INTO messages (chat_id, role, content) VALUES (1, 'user', 'Existing message');
            """)
        cls.client = cls.enterClassContext(TestClient(app))

    def call(self, owner, method, path, status=200, data=None):
        headers = {} if owner is None else {OWNER: owner}
        result = self.client.request(method, path, headers=headers, auth=AUTH, json=data)
        self.assertEqual(result.status_code, status, (method, path))
        self.assertEqual(result.headers.get(OWNER), owner if status < 300 else None)
        if status < 300:
            self.assertEqual(result.headers["Cache-Control"], "no-store")
        if status != 204:
            return result.json()

    def test_existing_data_and_legacy_default(self):
        initialize_schema(engine)
        self.assertEqual(self.call(None, "GET", "/chats"), self.call(LEGACY, "GET", "/chats"))
        old = self.call(None, "GET", "/chats/1")
        self.assertEqual(old["name"], "Existing")
        self.assertEqual(old["messages"][0]["content"], "Existing message")
        self.assertEqual(self.call(LEGACY, "GET", "/chats/1/messages"), old["messages"])
        self.assertNotIn("owner_id", old)

        created = self.call(None, "POST", "/chats", 201, {"name": "Legacy bridge"})
        self.call(LEGACY, "GET", f"/chats/{created['id']}")
        with engine.begin() as conn:
            owner = conn.exec_driver_sql(
                "INSERT INTO chats(name) VALUES ('Previous image') RETURNING owner_id"
            ).scalar_one()
        self.assertEqual(str(owner), LEGACY)
        self.assertIn("ix_chats_owner_activity", {idx["name"] for idx in inspect(engine).get_indexes("chats")})
        stranger = str(uuid4())
        self.assertEqual(self.call(stranger, "GET", "/chats"), [])
        self.call(stranger, "GET", "/chats/1/messages", 404)

    def test_cross_account_access_and_cascade(self):
        alice, bob = str(uuid4()), str(uuid4())
        a = self.call(alice, "POST", "/chats", 201, {"name": "A", "owner_id": bob})
        b = self.call(bob, "POST", "/chats", 201, {"name": "B"})
        path = f"/chats/{a['id']}"
        messages = path + "/messages"
        added = self.call(alice, "POST", messages, 201, {**MESSAGE, "chat_id": b["id"]})
        self.assertEqual(added["chat_id"], a["id"])
        self.assertEqual(self.call(alice, "GET", messages), [added])
        self.assertEqual(self.call(bob, "GET", f"/chats/{b['id']}/messages"), [])
        self.assertEqual(self.call(bob, "GET", "/chats"), [b])
        self.assertEqual([c["id"] for c in self.call(alice, "GET", "/chats")], [a["id"]])
        self.assertNotIn(a["id"], [c["id"] for c in self.call(None, "GET", "/chats")])

        before = self.call(alice, "GET", path)
        self.assertEqual(before["messages"], [added])
        missing = self.call(alice, "GET", "/chats/2147483647", 404)
        for stranger in (bob, None, LEGACY):
            for method, url, data in [
                ("GET", path, None), ("PATCH", path, {"name": "Not allowed"}),
                ("GET", messages, None), ("POST", messages, MESSAGE), ("DELETE", path, None),
            ]:
                with self.subTest(method=method, url=url, owner=stranger):
                    self.assertEqual(self.call(stranger, method, url, 404, data), missing)
        self.assertEqual(self.call(alice, "GET", path), before)
        for verb in ("GET", "PATCH", "DELETE"):
            self.call(bob, verb, f"{messages}/{added['id']}", 404)
        initialize_schema(engine)  # Restarting must never reassign new accounts' data.
        renamed = self.call(alice, "PATCH", path, 200, {"name": "Renamed", "owner_id": bob})
        self.assertEqual(renamed["name"], "Renamed")
        self.call(bob, "GET", path, 404)
        self.call(alice, "DELETE", path, 204)
        self.call(alice, "GET", messages, 404)
        self.assertEqual(self.call(alice, "GET", "/chats"), [])
        self.assertEqual(self.call(bob, "GET", "/chats"), [b])
        with engine.connect() as conn:
            self.assertEqual(conn.exec_driver_sql(
                "SELECT COUNT(*) FROM messages WHERE id = %s", (added["id"],)
            ).scalar_one(), 0)

    def test_invalid_headers_and_service_authentication(self):
        self.assertEqual(self.client.get("/healthz").text, "ok")
        owner = str(uuid4())
        for method, path, body in [
            ("GET", "/chats", None), ("POST", "/chats", {}),
            ("GET", "/chats/1", None), ("PATCH", "/chats/1", {"name": "Denied"}),
            ("DELETE", "/chats/1", None), ("GET", "/chats/1/messages", None),
            ("POST", "/chats/1/messages", MESSAGE),
        ]:
            with self.subTest(method=method, path=path):
                for credentials in (None, (AUTH[0], "incorrect")):
                    response = self.client.request(method, path, json=body, headers={OWNER: owner}, auth=credentials)
                    self.assertEqual(response.status_code, 401)
                    self.assertNotIn(OWNER, response.headers)
                self.call("invalid", method, path, 400, body)

        for invalid in ("", "not-a-uuid", owner.replace("-", ""), owner + "," + owner,
                        "00000000-0000-0000-0000-000000000000"):
            self.call(invalid, "GET", "/chats", 400)
        for duplicate in (owner, LEGACY):
            response = self.client.get("/chats", auth=AUTH, headers=[(OWNER, owner), (OWNER, duplicate)])
            self.assertEqual(response.status_code, 400)
            self.assertNotIn(OWNER, response.headers)
        self.call(owner, "POST", "/chats", 422, {"name": "x" * 256})
        self.call(owner.upper(), "GET", "/chats")

    def test_fresh_database_and_parallel_startup(self):
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE SCHEMA fresh")
        fresh = create_engine(engine.url, connect_args={"options": "-c search_path=fresh"})
        self.addCleanup(fresh.dispose)
        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(initialize_schema, [fresh, fresh]))
        with fresh.begin() as conn:
            owner = conn.exec_driver_sql(
                "INSERT INTO chats(name) VALUES ('Fresh') RETURNING owner_id"
            ).scalar_one()
        self.assertEqual(str(owner), LEGACY)

    def test_conflicting_schema_is_never_reassigned(self):
        with engine.begin() as conn:
            conn.exec_driver_sql("CREATE SCHEMA incompatible")
        db = create_engine(engine.url, connect_args={"options": "-c search_path=incompatible"})
        self.addCleanup(db.dispose)
        initialize_schema(db)
        with db.begin() as conn:
            conn.exec_driver_sql("ALTER TABLE chats ALTER COLUMN owner_id DROP DEFAULT")
        with self.assertRaisesRegex(RuntimeError, "Unexpected chats.owner_id schema"):
            initialize_schema(db)
