
from config.settings import Settings


def test_tavily_settings_are_optional():
    config = Settings(
        GEMINI_API_KEY="test-gemini-key",
        TAVILY_API_KEY=None,
    )

    assert config.TAVILY_API_KEY is None
    assert config.TAVILY_SEARCH_DEPTH == "basic"
    assert config.TAVILY_MAX_RESULTS == 5
    assert config.TAVILY_TIMEOUT_SECONDS == 15


def test_tavily_settings_can_be_configured():
    config = Settings(
        GEMINI_API_KEY="test-gemini-key",
        TAVILY_API_KEY="test-tavily-key",
        TAVILY_SEARCH_DEPTH="advanced",
        TAVILY_MAX_RESULTS=8,
        TAVILY_TIMEOUT_SECONDS=20,
    )

    assert config.TAVILY_API_KEY == "test-tavily-key"
    assert config.TAVILY_SEARCH_DEPTH == "advanced"
    assert config.TAVILY_MAX_RESULTS == 8
    assert config.TAVILY_TIMEOUT_SECONDS == 20
