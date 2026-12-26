import os
import tempfile
from pathlib import Path

# Isolated DB / data dirs before any project import reads config.
_TMP = tempfile.mkdtemp(prefix="aab_tests_")
os.environ.setdefault("DATA_DIR", _TMP)
os.environ.setdefault("DB_PATH", str(Path(_TMP) / "test.db"))
os.environ.setdefault("DOWNLOAD_DIR", str(Path(_TMP) / "downloads"))
os.environ.setdefault("TEST_MODE", "1")
os.environ.setdefault("OWNER_ID", "999")
os.environ.setdefault("BOT_USERNAME", "mock_bot")
os.environ.setdefault("MAIN_CHANNEL", "-1001111111111")

import pytest  # noqa: E402


@pytest.fixture
def mock_client():
    from autoanime.testing import MockClient
    return MockClient(username="mock_bot")
