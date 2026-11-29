"""
Konfigurasi pytest: test berjalan tanpa API key eksternal dan tanpa DB produksi.

- GEMINI_API_KEY dikosongkan → LLM otomatis memakai tier rule-based (deterministik).
- DATABASE_URL diarahkan ke host placeholder → helper DB masuk fallback mode
  (kecuali TEST_DATABASE_URL diset untuk test integrasi lokal).
"""
import os
import sys

os.environ["GEMINI_API_KEY"] = ""
os.environ["FONNTE_TOKEN"] = ""
os.environ["OPENAI_API_KEY"] = ""
_test_db = os.environ.get("TEST_DATABASE_URL", "postgresql://x:x@[host]/none")
os.environ["DATABASE_URL"] = _test_db
os.environ["AUTH_DATABASE_URL"] = _test_db
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-for-pytest-only-0123456789")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
