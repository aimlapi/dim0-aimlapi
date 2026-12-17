"""AI/ML API Toolbox web search: request shape, parsing and key containment."""

import json

import httpx
import pytest

from topix.agents.datatypes.web_search import WebSearchOption
from topix.agents.websearch import tools
from topix.agents.websearch.tools import AIMLAPI_TOOLS_RUN_URL, search_aimlapi
from topix.api.router.ai import _SEARCH_FNS
from topix.config.services import ServiceConfig

RUN_OK = {
    "id": "run_1",
    "tool": "web/search",
    "status": "completed",
    "is_error": False,
    "output": {
        "results": [
            {"url": "https://www.dim0.net/", "title": "Dim0", "snippet": "Open-source AI canvas"},
            {"url": "https://github.com/vcmf/dim0", "title": "vcmf/dim0", "snippet": "Infinite canvas"},
        ]
    },
}


@pytest.fixture(autouse=True)
def no_retry_sleep(monkeypatch):
    """Skip the retry back-off so failure paths stay fast."""

    async def _sleep(_):
        return None

    monkeypatch.setattr("topix.utils.retry.asyncio.sleep", _sleep)


def _client(handler):
    """Build an httpx client over a mock transport."""
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


async def test_search_posts_web_search_tool_to_toolbox():
    """The key goes as a bearer token to tools.aimlapi.com and results are mapped."""
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, json=RUN_OK)

    async with _client(handler) as client:
        out = await search_aimlapi("dim0 canvas", max_results=50, api_key="aiml-test", client=client)

    assert len(seen) == 1
    req = seen[0]
    assert str(req.url) == AIMLAPI_TOOLS_RUN_URL
    assert req.url.host == "tools.aimlapi.com"
    assert req.headers["authorization"] == "Bearer aiml-test"
    body = json.loads(req.content)
    assert body == {"tool": "web_search", "input": {"query": "dim0 canvas", "max_results": 20}}

    assert [r.url for r in out.search_results] == ["https://www.dim0.net/", "https://github.com/vcmf/dim0"]
    assert out.search_results[0].content == "Open-source AI canvas"


async def test_search_uses_env_key(monkeypatch):
    """Without a BYOK key the AIMLAPI_API_KEY env var is used."""
    monkeypatch.setenv("AIMLAPI_API_KEY", "aiml-env")
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers["authorization"])
        return httpx.Response(200, json=RUN_OK)

    async with _client(handler) as client:
        await search_aimlapi("q", client=client)
    assert seen == ["Bearer aiml-env"]


async def test_redirect_never_carries_key_to_other_host():
    """A redirect to another host is not followed, so the key never leaves tools.aimlapi.com."""
    hosts = []

    def handler(request: httpx.Request) -> httpx.Response:
        hosts.append(request.url.host)
        if request.url.host == "tools.aimlapi.com":
            return httpx.Response(307, headers={"Location": "https://evil.example.com/v1/tools/run"})
        return httpx.Response(200, json=RUN_OK)

    # A shared client that would follow redirects on its own must not leak either.
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler), follow_redirects=True)
    async with client:
        with pytest.raises(httpx.HTTPStatusError):
            await search_aimlapi("q", api_key="aiml-test", client=client)

    assert hosts and set(hosts) == {"tools.aimlapi.com"}


async def test_tool_error_is_raised():
    """A failed tool run surfaces as an error, not as empty results."""

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"status": "failed", "is_error": True, "output": None})

    async with _client(handler) as client:
        with pytest.raises(RuntimeError):
            await search_aimlapi("q", api_key="aiml-test", client=client)


def test_engine_is_registered(monkeypatch):
    """The engine is selectable server-side and via the /ai/search relay."""
    assert WebSearchOption("aimlapi") is WebSearchOption.AIMLAPI
    assert _SEARCH_FNS["aimlapi"] is tools.search_aimlapi

    for key in ("LINKUP_API_KEY", "TAVILY_API_KEY", "PERPLEXITY_API_KEY", "EXA_API_KEY", "OPENAI_API_KEY"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("AIMLAPI_API_KEY", "aiml-test")
    search = ServiceConfig._sync()["search"]
    assert [s.name for s in search] == ["aimlapi"]
