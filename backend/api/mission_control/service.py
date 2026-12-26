"""
Mission Control Service.

Reports only what is actually wired in. Components that are not
configured in this deployment (queue, scheduler, analytics) are
reported as ``not_configured`` instead of raising or being faked.
"""

from core.monitoring import (
    MonitoringService
)


class MissionControlService:

    def __init__(
        self,
        runtime,
        queue,
        scheduler,
        analytics,
        event_manager,
        provider_manager=None
    ):

        self.monitor = MonitoringService()

        self.runtime = runtime

        self.queue = queue

        self.scheduler = scheduler

        self.analytics = analytics

        self.events = event_manager
        self.provider_manager = provider_manager

    @staticmethod
    def _not_configured(name):

        return {
            "status": "not_configured",
            "detail": (
                f"{name} is not wired into "
                "this deployment yet"
            )
        }

    def _snapshot(self):

        return self.monitor.snapshot(
            runtime=self.runtime,
            queue=self.queue,
            scheduler=self.scheduler,
            analytics=(
                self.analytics.summary
                if self.analytics is not None
                else None
            ),
            event_manager=self.events
        )

    async def _health(self):

        health = dict(
            self._snapshot().health.__dict__
        )

        # "provider object exists" is not health. Ask the providers.
        if self.provider_manager is not None:

            statuses = (
                await self.provider_manager.health_status()
            )

            health["providers"] = bool(statuses) and all(
                value.healthy
                for value in statuses.values()
            )

        else:

            health["providers"] = False

        return health

    async def dashboard(
        self
    ):

        snapshot = self._snapshot()

        return {
            "runtime":
                self.runtime_status(),
            "queue":
                self.queue_status(),
            "scheduler":
                self.scheduler_status(),
            "analytics":
                self.analytics_status(),
            "metrics":
                snapshot.metrics.__dict__,
            "health":
                await self._health()
        }

    def runtime_status(
        self
    ):

        if self.runtime is None:

            return self._not_configured("runtime")

        return self.runtime.summary

    def queue_status(
        self
    ):

        if self.queue is None:

            return self._not_configured("queue")

        return self.queue.summary

    def scheduler_status(
        self
    ):

        if self.scheduler is None:

            return self._not_configured("scheduler")

        return self.scheduler.summary

    def analytics_status(
        self
    ):

        if self.analytics is None:

            return self._not_configured("analytics")

        return self.analytics.summary

    async def health_status(
        self
    ):

        return await self._health()
