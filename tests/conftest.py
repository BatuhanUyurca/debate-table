import pytest


@pytest.fixture(autouse=True)
def _izole_db(tmp_path, monkeypatch):
    """Hiçbir test yanlışlıkla gerçek ~/.tartisma-masasi/masa.db dosyasına dokunmasın."""
    monkeypatch.setenv("DEBATE_DB", str(tmp_path / "isolated.db"))
    # `debate doctor` da gerçek ~/.claude ve ~/.gemini ayarlarını okumasın.
    for degisken in ("CLAUDE_CONFIG_DIR", "CODEX_HOME", "COPILOT_HOME"):
        monkeypatch.delenv(degisken, raising=False)
    for degisken in ("HOME", "USERPROFILE"):
        monkeypatch.setenv(degisken, str(tmp_path / "ev"))
