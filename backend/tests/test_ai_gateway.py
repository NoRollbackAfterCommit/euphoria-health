from app.ai import gateway
from app.config import settings


def test_stub_default():
    assert gateway.generate("Explain HbA1c").startswith("[Local AI draft]")


def test_ollama_unreachable_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "ai_backend", "ollama")
    monkeypatch.setattr(settings, "ollama_url", "http://127.0.0.1:9")
    assert gateway.generate("hello").startswith("[Local AI draft]")
    s = gateway.status()
    assert s["running"] is False and s["degraded"] is True
