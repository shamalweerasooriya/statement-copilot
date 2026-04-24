"""Set env before any `backend` imports so Settings() picks test paths."""

from __future__ import annotations

import os
import tempfile

_tmp = tempfile.mkdtemp(prefix="statement_advisor_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_tmp, 'test.db')}"
os.environ["CHROMA_PATH"] = os.path.join(_tmp, "chroma")
os.environ["UPLOAD_DIR"] = os.path.join(_tmp, "uploads")
