
"""
Provider Factory.

Creates AI providers dynamically using lazy imports
to avoid circular dependencies.
"""

from core.providers.provider_config import ProviderConfig


class ProviderFactory:
    """Creates provider instances."""

    @staticmethod
    def create(config: ProviderConfig):
        if config.name == "gemini":
            from providers.gemini.provider import GeminiProvider

            return GeminiProvider(config)

        if config.name == "mock":
            from providers.mock.provider import MockProvider

            return MockProvider(config)

        raise ValueError(f"Unsupported provider: {config.name}")
