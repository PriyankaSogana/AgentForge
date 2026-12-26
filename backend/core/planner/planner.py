"""AgentForge planning engine."""

from uuid import uuid4

from core.planner import AgentGoal, ExecutionPlan, PlanStatus
from core.planner.dependency_builder import DependencyBuilder
from core.planner.goal_analyzer import GoalAnalyzer
from core.planner.task_decomposer import TaskDecomposer
from core.planner.priority_engine import PriorityEngine
from core.planner.success_criteria import SuccessCriteria


class Planner:
    def __init__(self):
        self.analyzer = GoalAnalyzer()
        self.decomposer = TaskDecomposer()
        self.priority_engine = PriorityEngine()
        self.dependency_builder = DependencyBuilder()

        from core.planner.replanner import Replanner
        self.replanner = Replanner()

    def create_plan(self, goal_text: str):
        if not isinstance(goal_text, str) or not goal_text.strip():
            raise ValueError("Goal must be a non-empty string")

        goal_text = goal_text.strip()
        goal_id = f"goal_{uuid4().hex}"
        plan_id = f"plan_{uuid4().hex}"

        goal = AgentGoal(
            goal_id=goal_id,
            description=goal_text,
        )

        analysis = self.analyzer.analyze(goal_text)

        tasks = self.decomposer.decompose(
            goal_text,
            analysis.required_capabilities,
        )

        # Priority is a scheduling hint, not a dependency definition.
        tasks = self.priority_engine.prioritize(tasks)

        dependencies = self.dependency_builder.build(tasks)

        for task in tasks:
            capability = task.metadata.get("capability", "general")
            criteria_by_capability = {
                "research": [
                    "Relevant information was collected",
                    "The output contains identifiable research findings",
                ],
                "calculation": [
                    "The requested calculation was performed",
                    "The output contains a calculation result",
                ],
                "analysis": [
                    "The available inputs were analyzed",
                    "The output contains findings or conclusions",
                ],
                "generation": [
                    "The requested output was generated",
                    "The output is non-empty",
                ],
                "general": [
                    "The requested task was performed",
                    "A non-empty result was produced",
                ],
            }

            for task in tasks:
                capability = task.metadata.get("capability", "general")

                task.metadata["success_criteria"] = SuccessCriteria(
                    description=f"Complete the {capability} task for the original objective.",
                    checks=criteria_by_capability.get(
                        capability,
                        criteria_by_capability["general"],
                    ),
                    required_evidence=["execution_result"],
                    metadata={"capability": capability},
                ).__dict__

        return ExecutionPlan(
            plan_id=plan_id,
            goal=goal,
            tasks=tasks,
            status=PlanStatus.PLANNED,
            metadata={
                "analysis": {
                    "complexity": analysis.complexity,
                    "requires_tools": analysis.requires_tools,
                    "required_capabilities": analysis.required_capabilities,
                },
                "dependencies": dependencies,
                "task_count": len(tasks),
            },
        )
