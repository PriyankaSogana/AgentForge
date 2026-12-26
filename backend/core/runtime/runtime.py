"""
AgentForge Runtime Engine.

Core execution orchestrator.
"""

from datetime import datetime, timezone

from core.runtime.runtime_types import (
    AgentTask,
    AgentLifecycleState
)
from core.registry import (
    ToolSelector
)
from core.runtime.execution_context import (
    ExecutionContext
)

from core.runtime.agent_lifecycle import (
    AgentLifecycleManager
)

from core.runtime.task_dispatcher import (
    TaskDispatcher
)

from core.runtime.workflow_runner import (
    WorkflowRunner
)
from core.memory.memory_retriever import (
    MemoryRetriever
)
from core.memory.memory_types import MemoryType

from core.reflection.reflection_engine import (
    ReflectionEngine
)

from core.memory.experience_extractor import (
    ExperienceExtractor
)

from core.memory.knowledge_promoter import (
    KnowledgePromoter
)

from core.events import (
    EventBuilder,
    EventType
)

from core.planner.planner_types import ReplanRequest

class RuntimeEngine:
    """
    Executes agent tasks.
    """



    def __init__(
        self,
        memory=None,
        provider=None,
        tool_provider=None,
        tools=None,
        planner=None,
        event_manager=None,
        user_id=None,
        permission_service=None
    ):
        self.user_id = str(user_id) if user_id else None

        self.memory = memory

        self.provider = provider

        self.tool_provider = tool_provider

        self.tools = tools

        self.planner = planner

        self.memory_retriever = MemoryRetriever()

        # Retry control
        self.retry_count = 0

        self.max_retries = 3

        self.reflection_engine = ReflectionEngine(

            provider=self.provider

        )

        self.experience_extractor = (
            ExperienceExtractor()
        )

        self.tool_selector = ToolSelector()

        self.knowledge_promoter = (
            KnowledgePromoter()
        )


        self.lifecycle = (
            AgentLifecycleManager()
        )

        self.dispatcher = (
            TaskDispatcher()
        )

        self.event_manager = event_manager

        self.event_builder = EventBuilder()

        self.workflow_runner = WorkflowRunner(

            self.dispatcher,

            provider=self.provider,

            tool_provider=self.tool_provider,

            memory=self.memory,

            tools=self.tools,

            permission_service=permission_service,

            event_manager=self.event_manager


        )



    async def execute(
        self,
        task: AgentTask
    ):
        """
        Execute agent workflow.
        """

        self.lifecycle = AgentLifecycleManager()

        self.retry_count = 0



        try:

            # Agent initialization

            self.lifecycle.transition(

                AgentLifecycleState.INITIALIZED

            )


            context = ExecutionContext(
                task_id=task.task_id,
                goal=task.goal,
                user_id=self.user_id,
                metadata=dict(getattr(task, "metadata", {}) or {}),
            )

            if self.event_manager:

                await self.event_manager.publish(

                    self.event_builder.create(

                        EventType.TASK_STARTED,

                        source="runtime",

                        payload={

                            "task_id": task.task_id,

                            "goal": task.goal

                        }

                    )

                )


            if self.memory:

                history = await self.memory.retrieve(

                    MemoryType.SESSION,

                    "execution_history"

                )

                if history:

                    context.execution_history = (

                        self.memory_retriever.retrieve(

                            task.goal,

                            history,

                            limit=3

                        )

                    )


            plan = None

            if self.planner:

                plan = self.planner.create_plan(

                    task.goal

                )

                runtime_tasks = []


                for planned_task in plan.tasks:


                    runtime_task = (

                        self.dispatcher.create_task(
                            planned_task.task_id,
                            planned_task.description,
                            dependencies=planned_task.dependencies,
                            metadata=planned_task.metadata,
                        )

                    )


                    runtime_tasks.append(
                        runtime_task
                    )

            else:


                runtime_tasks = (

                    self.dispatcher.create_tasks_from_goal(

                        task.goal

                    )

                )



            # Planning phase

            self.lifecycle.transition(

                AgentLifecycleState.PLANNING

            )


            # Execution phase

            self.lifecycle.transition(

                AgentLifecycleState.EXECUTING

            )


            if self.event_manager:

                await self.event_manager.publish(

                    self.event_builder.create(

                        EventType.AGENT_SELECTED,

                        source="agent",

                        payload={

                            "agent": task.metadata.get(

                                "agent"

                            ),

                            "role": task.metadata.get(

                                "agent_role"

                            )

                        }

                    )

                )




            # Initial workflow execution
            result = await self.workflow_runner.run(context)

            # Initial independent evaluation
            reflection = await self.reflection_engine.evaluate(
                task.goal,
                result,
                context,
                tasks=runtime_tasks,
            )

            # Recovery loop: retry failed planned tasks, then verify again.
            while (
                reflection.get("retry") is True
                and self.retry_count < self.max_retries
                and self.planner is not None
                and getattr(self.planner, "replanner", None) is not None
            ):
                failed_runtime_tasks = [
                    item
                    for item in runtime_tasks
                    if getattr(item.status, "value", item.status) == "error"
                ]

                # Prefer the actual failed task over tasks blocked by its failure.
                if not failed_runtime_tasks:
                    failed_runtime_tasks = [
                        item
                        for item in runtime_tasks
                        if getattr(item.status, "value", item.status) == "blocked"
                    ]

                if not failed_runtime_tasks:
                    # AI reflection may request a retry even when all
                    # deterministic task checks passed. Do not invent a failed task.
                    break

                failed_task = failed_runtime_tasks[0]

                # Preserve the root failure ID across multiple retry attempts.
                root_failed_task_id = (
                    failed_task.metadata.get("retries_task_id")
                    or failed_task.task_id
                )

                self.retry_count += 1

                replan_request = ReplanRequest(
                    failed_task_id=root_failed_task_id,
                    reason=str(reflection.get("reason", "Task verification failed")),
                    previous_result=failed_task.result,
                    metadata={
                        "retry_number": self.retry_count,
                        "dependencies": list(
                            failed_task.metadata.get("dependencies", [])
                        ),
                        "success_criteria": failed_task.metadata.get(
                            "success_criteria",
                            {},
                        ),
                    },
                )

                recovery_plan = self.planner.replanner.replan(
                    replan_request
                )

                if not recovery_plan.success or not recovery_plan.new_tasks:
                    break

                retry_tasks = []

                for retry_task in recovery_plan.new_tasks:
                    runtime_retry_task = self.dispatcher.create_task(
                        task_id=retry_task.task_id,
                        description=retry_task.description,
                        dependencies=retry_task.dependencies,
                        metadata=retry_task.metadata,
                    )

                    runtime_tasks.append(runtime_retry_task)
                    retry_tasks.append(runtime_retry_task)

                # Execute only pending work. WorkflowRunner retains its
                # dependency-aware scheduling and prior successful results.
                retry_result = await self.workflow_runner.run(context)
                result.extend(retry_result)

                # Execute downstream tasks that became eligible after recovery.
                while True:
                    resumed_result = await self.workflow_runner.run(context)

                    if not resumed_result:
                        break

                    result.extend(resumed_result)

                # Re-evaluate the entire task set, including retry tasks.
                reflection = await self.reflection_engine.evaluate(
                    task.goal,
                    result,
                    context,
                    tasks=runtime_tasks,
                )

            # Store execution history only after the final recovery attempt.
            if self.memory:
                history = await self.memory.retrieve(
                    MemoryType.SESSION,
                    "execution_history",
                )

                if history is None:
                    history = []

                history.append({
                    "goal": task.goal,
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "result": result,
                    "reflection": reflection,
                })

                await self.memory.store(
                    MemoryType.SESSION,
                    "execution_history",
                    history[-100:],
                )

                # Promote experience only from the final evaluation.
                experience = self.experience_extractor.extract(
                    task.goal,
                    result,
                    reflection,
                )

                await self.memory.store(
                    MemoryType.SESSION,
                    "last_experience",
                    experience,
                )

                experience_history = await self.memory.retrieve(
                    MemoryType.SESSION,
                    "experience_history",
                )

                if experience_history is None:
                    experience_history = []

                experience_history.append(experience)

                knowledge = self.knowledge_promoter.promote(
                    experience_history
                )

                await self.memory.store(
                    MemoryType.SESSION,
                    "experience_history",
                    experience_history,
                )

                await self.memory.store(
                    MemoryType.KNOWLEDGE,
                    "knowledge_base",
                    knowledge,
                )



            # Reflection phase

            self.lifecycle.transition(

                AgentLifecycleState.REFLECTING

            )


            if reflection.get(
                "success",
                False
            ):

                self.lifecycle.transition(

                    AgentLifecycleState.COMPLETED

                )

            else:

                self.lifecycle.transition(

                    AgentLifecycleState.FAILED

                )

            if self.event_manager:

                await self.event_manager.publish(

                    self.event_builder.create(

                        EventType.TASK_COMPLETED,

                        source="runtime",

                        payload={

                            "task_id": task.task_id,

                            "goal": task.goal

                        }

                    )

                )


            return {

                    "task_id":
                        task.task_id,


                    "goal":
                        task.goal,


                    "plan":

                        plan.metadata
                        if plan
                        else None,


                    "status":
                        "completed"
                        if reflection.get("success")
                        else "failed",

                    "retry_count":
                        self.retry_count,

                    "agent":

                        task.metadata.get(

                            "agent"

                        ),

                    "agent_role":

                        task.metadata.get(

                            "agent_role"

                        ),

                    "reflection":
                        reflection,

                    "result":
                        result

                }


        except Exception as error:


            try:

                self.lifecycle.transition(

                    AgentLifecycleState.FAILED

                )

            except Exception:

                pass


            if self.event_manager:

                await self.event_manager.publish(

                    self.event_builder.create(

                        EventType.TASK_FAILED,

                        source="runtime",

                        payload={

                            "task_id": task.task_id,

                            "error": str(error)

                        }

                    )

                )


            return {

                "task_id":
                    task.task_id,


                "status":
                    "failed",


                "error":
                    str(error)

            }


    async def run_agent(
        self,
        context
    ):


        if self.provider is None:

            raise RuntimeError(
                "Provider unavailable"
            )


        response = await self.provider.generate(

            context.goal,

            context

        )


        if self.memory:

            await self.memory.store(

                MemoryType.SESSION,

                "last_response",

                response

            )

        return response

    @property
    def summary(

        self

    ):

        return {

            "state":

                self.lifecycle.current_state().name,

            "retry_count":

                self.retry_count

        }
