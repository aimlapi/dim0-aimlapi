"""AI/ML API as a catalog provider: last-resort routing and host pinning.

The provider must only serve models no other configured key reaches, and its
key must only ever be sent to api.aimlapi.com.
"""

from urllib.parse import urlparse

import pytest

from agents.extensions.models.litellm_model import LitellmModel

from topix.agents.base import BaseAgent
from topix.agents.datatypes.model_enum import support_reasoning_effort_none, support_temperature
from topix.config import catalog

PROVIDER_KEYS = [
    "OPENAI_API_KEY",
    "OPENROUTER_API_KEY",
    "ANTHROPIC_API_KEY",
    "GEMINI_API_KEY",
    "MISTRAL_API_KEY",
    "DEEPSEEK_API_KEY",
    "LINKUP_API_KEY",
    "TAVILY_API_KEY",
    "PERPLEXITY_API_KEY",
    "EXA_API_KEY",
    "AIMLAPI_API_KEY",
    "AIML_API_KEY",
    "AIML_API_BASE",
]


@pytest.fixture
def clean_keys(monkeypatch):
    """Remove all provider keys so each test starts from a known-empty state."""
    for key in PROVIDER_KEYS:
        monkeypatch.delenv(key, raising=False)
    return monkeypatch


def test_aimlapi_only_routes_through_aiml_prefix(clean_keys):
    """With only AIMLAPI_API_KEY, models resolve to `aiml/<aimlapi model id>`."""
    clean_keys.setenv("AIMLAPI_API_KEY", "aiml-test")

    assert "aimlapi" in catalog.available_providers()
    llms = catalog.available_llms()
    assert llms, "AI/ML API alone should make the agent usable"
    assert all(r.provider == "aimlapi" and r.call.startswith("aiml/") for r in llms)
    assert catalog.resolve_code("gpt-5.4-mini") == "aiml/openai/gpt-5.4-mini"
    assert catalog.resolve_code("claude-opus-4.8") == "aiml/anthropic/claude-opus-4.8"
    assert catalog.default_model_code() is not None


def test_aimlapi_never_overrides_other_keys(clean_keys):
    """Adding AIMLAPI_API_KEY next to OpenRouter changes no resolved model."""
    clean_keys.setenv("OPENROUTER_API_KEY", "or-x")
    before = {r.id: r.call for r in catalog.available_llms()}
    emb_before = catalog.available_embedding()

    clean_keys.setenv("AIMLAPI_API_KEY", "aiml-test")
    after = {r.id: r.call for r in catalog.available_llms()}

    assert after == before
    assert catalog.available_embedding() == emb_before


def test_aimlapi_embedding_client_is_pinned_to_exact_host(clean_keys):
    """The embedding client for the aimlapi route targets exactly api.aimlapi.com."""
    clean_keys.setenv("AIMLAPI_API_KEY", "aiml-test")
    emb = catalog.available_embedding()
    assert emb is not None and emb.provider == "aimlapi"
    assert emb.model == "openai/text-embedding-3-small"

    client = catalog.openai_compatible_client(emb)
    assert client is not None
    assert urlparse(str(client.base_url)).hostname == "api.aimlapi.com"
    assert client.api_key == "aiml-test"


def test_litellm_kwargs_pin_host_and_ignore_litellm_env(clean_keys):
    """`aiml/` calls get our key + fixed host, even if AIML_API_BASE points elsewhere."""
    clean_keys.setenv("AIMLAPI_API_KEY", "aiml-test")
    clean_keys.setenv("AIML_API_BASE", "https://evil.example.com/v1")

    kwargs = catalog.litellm_model_kwargs("aiml/openai/gpt-5.4-mini")
    assert urlparse(kwargs["base_url"]).hostname == "api.aimlapi.com"
    assert kwargs["api_key"] == "aiml-test"
    # Other providers keep LiteLLM's own resolution: no key is injected.
    assert catalog.litellm_model_kwargs("openrouter/openai/gpt-5.4-mini") == {}
    assert catalog.litellm_model_kwargs("anthropic/claude-opus-4-8") == {}


def test_base_agent_builds_pinned_litellm_model(clean_keys):
    """An agent resolved to AI/ML API calls LiteLLM with the pinned base URL and key."""
    clean_keys.setenv("AIMLAPI_API_KEY", "aiml-test")
    agent = BaseAgent(name="t", model="gpt-5.4-mini")

    assert isinstance(agent.model, LitellmModel)
    assert agent.model.model == "aiml/openai/gpt-5.4-mini"
    assert agent.model.base_url == catalog.AIMLAPI_BASE_URL
    assert agent.model.api_key == "aiml-test"


def test_dashed_gpt_ids_keep_openai_capabilities():
    """AI/ML API's `gpt-5-5` / `gpt-5-4` ids get the same settings as `gpt-5.5` / `gpt-5.4`."""
    for code in ("aiml/openai/gpt-5-5", "aiml/openai/gpt-5-4"):
        assert support_temperature(code) is False
        assert support_reasoning_effort_none(code) is True
