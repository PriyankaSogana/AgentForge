"""
Collects runtime statistics.
"""

from core.monitoring import (
    RuntimeMetrics
)


class SystemMetrics:

    def collect(
        self,
        runtime,
        queue=None,
        scheduler=None,
        analytics=None,
        event_manager=None
    ):

        metrics = RuntimeMetrics()

        # -----------------------------
        # Queue
        # -----------------------------

        if queue:

            metrics.queued_tasks = (
                queue.pending_tasks
            )

        # -----------------------------
        # Runtime
        # -----------------------------

        if runtime:

            from core.runtime.runtime_types import (
                AgentLifecycleState
            )

            metrics.running_tasks = (
                1
                if runtime.lifecycle.current_state()
                in (
                    AgentLifecycleState.PLANNING,
                    AgentLifecycleState.EXECUTING,
                    AgentLifecycleState.REFLECTING
                )
                else 0
            )

        # -----------------------------
        # Scheduler
        # -----------------------------

        if scheduler:

            metrics.active_workflows = (

                len(

                    scheduler.jobs

                )

            )

        # -----------------------------
        # Analytics
        # -----------------------------

        if analytics:

            metrics.tool_executions = (

                analytics.metrics.get(

                    "tool_completed",

                    0

                )

            )

        # active_agents is intentionally left at 0: there is no
        # agent registry yet (it was previously mislabelled
        # subscriber-count data).

        return metrics