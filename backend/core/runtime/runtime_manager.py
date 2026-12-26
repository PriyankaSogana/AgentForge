
"""
Runtime Manager.

Creates isolated runtime engines for individual executions.
"""


from core.runtime.runtime import RuntimeEngine


class RuntimeManager:

    def __init__(self):
        self.runtime = None
        self._engine_kwargs = None
        self._base_memory = None

    def initialize(
        self,
        memory=None,
        provider=None,
        tools=None,
        planner=None,
        tool_provider=None,
        event_manager=None,
        permission_service=None,
    ):
        self._base_memory = memory

        self._engine_kwargs = {
            "memory": memory,
            "provider": provider,
            "tools": tools,
            "planner": planner,
            "tool_provider": tool_provider,
            "event_manager": event_manager,
            "permission_service": permission_service,
        }

        self.runtime = RuntimeEngine(**self._engine_kwargs)

    def get_runtime(self):
        if not self.runtime:
            raise RuntimeError("Runtime is not initialized")
        return self.runtime

    def create_runtime(self, user_id=None):
        if self._engine_kwargs is None:
            raise RuntimeError(
                "RuntimeManager has not been initialized"
            )

        engine_kwargs = dict(self._engine_kwargs)

        if user_id is not None:
            if self._base_memory is not None:
                engine_kwargs["memory"] = (
                    self._base_memory.for_user(str(user_id))
                )

            engine_kwargs["user_id"] = str(user_id)
        else:
            engine_kwargs["user_id"] = None

        return RuntimeEngine(**engine_kwargs)
