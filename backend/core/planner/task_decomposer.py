"""Convert analyzed objectives into uniquely identified tasks."""

from uuid import uuid4

from core.planner import PlannedTask, TaskStatus


class TaskDecomposer:
    def decompose(self, goal: str, capabilities=None):
        capabilities = list(dict.fromkeys(capabilities or []))
        tasks = []

        def add(kind, description, priority, dependencies=None):
            task_id = f"task_{uuid4().hex[:12]}"
            tasks.append(
                PlannedTask(
                    task_id=task_id,
                    description=description,
                    priority=priority,
                    dependencies=list(dependencies or []),
                    metadata={"capability": kind},
                )
            )
            return task_id

        research_id = None
        calculation_id = None
        analysis_id = None

        if "research" in capabilities:
            research_id = add(
                "research",
                f"Research information relevant to: {goal}",
                1,
            )

        if "calculation" in capabilities:
            calculation_id = add(
                "calculation",
                f"Perform the calculations required by: {goal}",
                1,
            )

        if "analysis" in capabilities:
            dependencies = []
            if research_id:
                dependencies.append(research_id)
            if calculation_id:
                dependencies.append(calculation_id)

            analysis_id = add(
                "analysis",
                f"Analyze the available information for: {goal}",
                2,
                dependencies,
            )

        if "generation" in capabilities:
            dependencies = []
            if analysis_id:
                dependencies.append(analysis_id)
            else:
                dependencies.extend(
                    item for item in (research_id, calculation_id)
                    if item
                )

            add(
                "generation",
                f"Create the requested final output: {goal}",
                3,
                dependencies,
            )

        if not tasks:
            add("general", goal, 1)

        return tasks
