"""Shared pytest configuration and test helpers."""

import os
import sys
from pathlib import Path

# Ensure backend/ is importable when pytest runs from repo root or backend/
BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("APP_ENV", "test")
os.environ.setdefault("LLM_PRIMARY_PROVIDER", "mock")
os.environ.setdefault("SUPABASE_JWT_SECRET", "test-supabase-jwt-secret-key-at-least-32-bytes")
os.environ.setdefault("APP_SECRET_KEY", "test-app-secret-key")
