"""联网搜索 Host API 测试（mock 上游 HTTP 请求，不访问真实网络）。"""

import pytest

from config import secrets
from core.errors import DomainError
from core.registry import settings as settings_reg
from infra import web_search as ws


class FakeResponse:
    def __init__(self, status_code=200, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload if payload is not None else {}
        self.text = text

    def json(self):
        if isinstance(self._payload, Exception):
            raise self._payload
        return self._payload


def _configure(**overrides):
    values = {
        "search.provider": "deepseek",
        "search.base_url": "",
        "search.max_results": 5,
        "search.timeout_ms": 5000,
    }
    values.update(overrides)
    _, problems, _ = settings_reg.apply_patch(values)
    assert problems == []


@pytest.fixture()
def fake_post(monkeypatch):
    """替换 requests.post，并捕获请求参数。"""
    calls = []
    responses = []

    def _post(url, json, headers, timeout):
        calls.append({"url": url, "json": json, "headers": headers, "timeout": timeout})
        resp = responses.pop(0) if responses else FakeResponse(200, {"results": []})
        if isinstance(resp, Exception):
            raise resp
        return resp

    monkeypatch.setattr(ws.requests, "post", _post)
    monkeypatch.setattr(ws.time, "sleep", lambda _s: None)
    return {"calls": calls, "responses": responses}


def test_default_provider_off_unavailable(app):
    assert settings_reg.values()["search.provider"] == "off"
    assert ws.web_search_available() is False
    with pytest.raises(DomainError) as exc:
        ws.web_search("test")
    assert exc.value.code == "WEB_SEARCH_UNAVAILABLE"


def test_missing_key_unavailable(app, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "")
    assert ws.web_search_available() is False
    with pytest.raises(DomainError) as exc:
        ws.web_search("q")
    assert exc.value.code == "WEB_SEARCH_UNAVAILABLE"


def test_success_normalizes_and_dedups(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].append(FakeResponse(200, {"results": [
        {"title": "T1", "url": "https://example.com/1", "snippet": "S1",
         "summary": "SUM1", "date": "2026-06-01T00:00:00+00:00"},
        {"title": "dup", "url": "https://example.com/1", "snippet": "S1b"},
        {"title": "bad", "url": "ftp://example.com/x"},
        {"title": "", "snippet": "no url"},
    ]}))

    out = ws.web_search("deepseek", top_k=9)

    call = fake_post["calls"][0]
    assert call["url"] == "https://api.deepseek.com/v1/tools/search"
    assert call["json"] == {"query": "deepseek", "count": 5}  # top_k 被 max_results 截断
    assert call["headers"]["Authorization"] == "Bearer sk-test"
    assert out["results"] == [{
        "title": "T1",
        "url": "https://example.com/1",
        "snippet": "S1",
        "summary": "SUM1",
        "published_at": "2026-06-01T00:00:00+00:00",
    }]


def test_empty_results_is_not_error(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].append(FakeResponse(200, {"results": []}))
    assert ws.web_search("q") == {"results": []}


def test_empty_query_rejected(app):
    _configure()
    with pytest.raises(DomainError) as exc:
        ws.web_search("   ")
    assert exc.value.code == "BAD_PARAMS"


def test_timeout_retries_then_fails(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].extend([
        ws.requests.Timeout("slow"),
        ws.requests.Timeout("slow"),
    ])
    with pytest.raises(DomainError) as exc:
        ws.web_search("q")
    assert exc.value.code == "WEB_SEARCH_FAILED"
    assert len(fake_post["calls"]) == 2


def test_500_retried_then_success(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].extend([
        FakeResponse(500, {"error": {"message": "boom"}}),
        FakeResponse(200, {"results": [{"title": "A", "url": "https://a.example", "snippet": "s"}]}),
    ])
    out = ws.web_search("q")
    assert len(fake_post["calls"]) == 2
    assert out["results"][0]["url"] == "https://a.example"


def test_400_bad_params_without_retry(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].append(FakeResponse(400, {
        "error": {"message": "'count' must be between 1 and 50", "type": "invalid_request_error"},
    }))
    with pytest.raises(DomainError) as exc:
        ws.web_search("q")
    assert exc.value.code == "BAD_PARAMS"
    assert len(fake_post["calls"]) == 1


def test_401_unavailable_without_retry(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].append(FakeResponse(401, {"error": {"message": "invalid api key"}}))
    with pytest.raises(DomainError) as exc:
        ws.web_search("q")
    assert exc.value.code == "WEB_SEARCH_UNAVAILABLE"
    assert len(fake_post["calls"]) == 1


def test_invalid_json_response_fails(app, fake_post, monkeypatch):
    _configure()
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    fake_post["responses"].append(FakeResponse(200, ValueError("not json"), text="<html>"))
    with pytest.raises(DomainError) as exc:
        ws.web_search("q")
    assert exc.value.code == "WEB_SEARCH_FAILED"


def test_custom_base_url_without_v1(app, fake_post, monkeypatch):
    _configure(**{"search.base_url": "https://api.deepseek.com"})
    monkeypatch.setattr(secrets, "llm_api_key", lambda: "sk-test")
    out = ws.web_search("q")
    assert out == {"results": []}
    assert fake_post["calls"][0]["url"] == "https://api.deepseek.com/v1/tools/search"


def test_search_settings_registered(app):
    rules = settings_reg.field_rules()
    for key in ("search.provider", "search.base_url", "search.max_results", "search.timeout_ms"):
        assert key in rules


def test_connectivity_check_reports_unavailable(app):
    report = settings_reg.check_connectivity(verify_llm=False)
    item = next(i for i in report["items"] if i["name"] == "联网搜索")
    assert item["ok"] is False
    assert "search.provider" in item["detail"]
