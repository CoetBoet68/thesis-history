"""Startup tests using synthetic settings only. No database or dotenv access."""

import os
import unittest
from unittest.mock import patch

TEST_ENV = {
    "DB_HOST": "postgres.postgres.svc.cluster.local",
    "DB_NAME": "test_database",
    "DB_USER": "test_user",
    "DB_PASSWORD": "for-test-only@/?#%:x",
    "BASIC_AUTH_USER": "test_service",
    "BASIC_AUTH_PASSWORD": "test-service-only",
}


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.dict(os.environ, TEST_ENV, clear=True))
        self.enterContext(patch("dotenv.load_dotenv", return_value=False))
        from app.config import Settings

        self.settings = Settings.from_env

    def test_missing_and_blank_settings_stop_startup(self):
        for name in TEST_ENV:
            for blank in (None, "", "   "):
                with self.subTest(name=name), patch.dict(os.environ):
                    if blank is None:
                        del os.environ[name]
                    else:
                        os.environ[name] = blank
                    with self.assertRaisesRegex(RuntimeError, f"Missing required setting: {name}$"):
                        self.settings()

    def test_sqlalchemy_preserves_credentials_and_inherits_libpq_tls(self):
        from sqlalchemy import create_engine

        with patch.dict(os.environ, PGSSLMODE="verify-full", PGSSLROOTCERT="/run/postgres-tls/ca.crt"):
            settings = self.settings()
            engine = create_engine(settings.database_url)
            self.addCleanup(engine.dispose)
            _, params = engine.dialect.create_connect_args(engine.url)
            self.assertEqual(params["host"], TEST_ENV["DB_HOST"])
            self.assertEqual(params["password"], TEST_ENV["DB_PASSWORD"])
            self.assertNotIn("sslmode", params)
            self.assertNotIn("sslrootcert", params)
            self.assertNotIn(TEST_ENV["DB_PASSWORD"], str(engine.url))
            self.assertNotIn(TEST_ENV["BASIC_AUTH_PASSWORD"], repr(settings))
