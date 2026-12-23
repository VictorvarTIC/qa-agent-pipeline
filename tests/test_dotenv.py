import os

from qa_agent_pipeline.dotenv import load_env


def test_load_env_sets_missing_keys(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("FOO=bar\n", encoding="utf-8")
    monkeypatch.delenv("FOO", raising=False)
    applied = load_env(tmp_path)
    assert "FOO" in applied
    assert os.environ["FOO"] == "bar"


def test_real_env_takes_precedence(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("FOO=fromfile\n", encoding="utf-8")
    monkeypatch.setenv("FOO", "fromenv")
    applied = load_env(tmp_path)
    assert "FOO" not in applied  # not overwritten
    assert os.environ["FOO"] == "fromenv"


def test_empty_values_are_ignored(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("EMPTY=\nSET=x\n", encoding="utf-8")
    monkeypatch.delenv("EMPTY", raising=False)
    monkeypatch.delenv("SET", raising=False)
    applied = load_env(tmp_path)
    assert "EMPTY" not in applied
    assert "EMPTY" not in os.environ
    assert os.environ["SET"] == "x"


def test_comments_and_export_prefix(tmp_path, monkeypatch):
    (tmp_path / ".env").write_text("# a comment\nexport TOKEN=\"abc\"\n", encoding="utf-8")
    monkeypatch.delenv("TOKEN", raising=False)
    applied = load_env(tmp_path)
    assert applied == ["TOKEN"]
    assert os.environ["TOKEN"] == "abc"  # quotes stripped, export prefix handled


def test_missing_file_is_noop(tmp_path):
    assert load_env(tmp_path) == []


def test_returns_key_names_never_values(tmp_path, monkeypatch):
    secret = "secret-value-must-not-surface"
    (tmp_path / ".env").write_text(f"ANTHROPIC_API_KEY={secret}\n", encoding="utf-8")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    applied = load_env(tmp_path)
    assert applied == ["ANTHROPIC_API_KEY"]
    assert secret not in applied  # the loader returns names only, never values
