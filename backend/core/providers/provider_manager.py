"""
AgentForge Provider Manager.

Manages AI providers,
health monitoring and fallback.
"""


import asyncio
from typing import Dict


from core.providers import (
    ProviderConfig,
    ProviderFactory
)
from core.providers.provider_roles import (
    ProviderRole
)


class ProviderManager:


    def __init__(self):

        self.providers: Dict[
            str,
            object
        ] = {}


        self.active_provider = None


        self.fallback_provider = None

        self.role_mapping = {}



    def register_provider(
        self,
        name: str,
        config: ProviderConfig
    ):

        provider = ProviderFactory.create(
            config
        )


        self.providers[name] = provider


        if self.active_provider is None:

            self.active_provider = name



    def set_fallback_provider(
        self,
        name: str
    ):

        if name not in self.providers:

            raise ValueError(
                "Fallback provider not registered"
            )


        self.fallback_provider = name



    def set_active_provider(
        self,
        name: str
    ):

        if name not in self.providers:

            raise ValueError(
                "Provider not found"
            )


        self.active_provider = name



    async def get_provider(self):

        provider = self.providers[
            self.active_provider
        ]


        health = await provider.health_check()


        if health.healthy:

            return provider



        if self.fallback_provider:

            return self.providers[
                self.fallback_provider
            ]


        raise RuntimeError(
            "No healthy provider available"
        )



    async def health_status(self):

        names = list(self.providers.keys())

        # Probe concurrently so total latency is one probe, not N.
        results = await asyncio.gather(
            *(
                self.providers[name].health_check()
                for name in names
            )
        )

        return dict(zip(names, results))



    def status(self):

        return {

            "active_provider":
                self.active_provider,

            "fallback_provider":
                self.fallback_provider,

            "available":
                list(self.providers.keys())

        }

    def assign_role(
        self,
        role: ProviderRole,
        provider_name: str
    ):

        if provider_name not in self.providers:

            raise ValueError(
                "Provider not registered"
            )


        self.role_mapping[role] = provider_name


    async def get_provider_for_role(
        self,
        role: ProviderRole,
        require_healthy: bool = True
    ):


        provider_name = (
            self.role_mapping.get(role)
        )


        if not provider_name:

            return await self.get_provider()



        provider = self.providers[
            provider_name
        ]

        # Startup binds providers without probing so the app can
        # boot (and report unhealthy) when a key is missing.
        if not require_healthy:

            return provider

        health = await provider.health_check()


        if health.healthy:

            return provider



        return await self.get_provider()