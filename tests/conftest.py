import pytest


@pytest.fixture(autouse=True)
def _izole_db(tmp_path, monkeypatch):
    """Hiçbir test yanlışlıkla gerçek ~/.tartisma-masasi/masa.db dosyasına dokunmasın."""
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "isolated.db"))
