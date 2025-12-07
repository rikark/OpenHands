"""
Praktik Orchestrator - High-level task execution coordination.

The orchestrator:
- Manages task lifecycle
- Coordinates between agent, runtime, and Inngest
- Handles plan generation and updates
- Provides the interface for API/UI
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from openhands.praktik.core.plan import Plan, Todo, TodoStatus


@dataclass
class TaskConfig:
    """Configuration for a task."""

    # Model configuration
    model: str = "claude-sonnet-4-20250514"

    # Enabled tools
    tools: list[str] = field(default_factory=lambda: [
        "bash", "read_file", "write_file", "edit_file", "glob_files", "grep",
        "web_search", "web_fetch", "plan_read", "plan_update",
        "todo_complete", "todo_fail", "invoke_skill",
        "knowledge_search", "knowledge_read",
    ])

    # Enabled skills
    skills: list[str] = field(default_factory=list)

    # Enabled subagents
    subagents: list[str] = field(default_factory=list)

    # Enabled connectors
    connectors: list[str] = field(default_factory=list)

    # Max iterations per todo
    max_iterations_per_todo: int = 50

    # Max total cost per task (USD)
    max_budget: float = 10.0


@dataclass
class Task:
    """A Praktik task."""

    id: str
    user_id: str
    description: str
    status: str = "pending"

    # Optional references
    template_id: str | None = None
    schedule_id: str | None = None

    # Configuration
    config: TaskConfig = field(default_factory=TaskConfig)

    # Template answers
    answers: dict[str, Any] = field(default_factory=dict)

    # Timestamps
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))

    @classmethod
    def create(
        cls,
        user_id: str,
        description: str,
        config: TaskConfig | None = None,
        template_id: str | None = None,
    ) -> Task:
        """Create a new task."""
        return cls(
            id=f"task_{uuid.uuid4().hex[:12]}",
            user_id=user_id,
            description=description,
            config=config or TaskConfig(),
            template_id=template_id,
        )


@dataclass
class Execution:
    """A task execution record."""

    id: str
    task_id: str
    plan_id: str | None = None
    inngest_run_id: str | None = None

    status: str = "pending"
    current_step: int = 0

    # Logs and artifacts
    logs: list[dict[str, Any]] = field(default_factory=list)
    artifacts: list[str] = field(default_factory=list)

    # Token usage
    token_usage: dict[str, int] = field(default_factory=lambda: {
        "input": 0,
        "output": 0,
    })
    cost: float = 0.0

    # Timestamps
    started_at: datetime | None = None
    completed_at: datetime | None = None

    @classmethod
    def create(cls, task_id: str, plan_id: str | None = None) -> Execution:
        """Create a new execution."""
        return cls(
            id=f"exec_{uuid.uuid4().hex[:12]}",
            task_id=task_id,
            plan_id=plan_id,
            started_at=datetime.now(timezone.utc),
        )


class PlanGenerator:
    """
    Generates execution plans from task descriptions.

    Uses an LLM to break down tasks into actionable todos.
    """

    def __init__(self, llm_client: Any = None):
        self.llm_client = llm_client

    async def generate_plan(
        self,
        task: Task,
        context: str | None = None,
    ) -> Plan:
        """
        Generate a plan for a task.

        Args:
            task: The task to plan
            context: Additional context (e.g., knowledge summary)

        Returns:
            A Plan with todos
        """
        # In a real implementation, this would call an LLM to generate the plan
        # For now, create a simple placeholder plan

        # If task has template, the plan would come from template
        if task.template_id:
            # Template plan would be loaded and placeholders filled
            pass

        # Generate plan from description
        plan = Plan.create(
            task_id=task.id,
            objective=task.description,
            todos=[
                "Understand the task requirements",
                "Set up the environment and dependencies",
                "Implement the core functionality",
                "Validate the results",
                "Generate output artifacts",
            ],
            context=context,
        )

        return plan


class Orchestrator:
    """
    High-level orchestrator for Praktik task execution.

    Coordinates:
    - Task creation and management
    - Plan generation and updates
    - Agent execution
    - Result collection
    """

    def __init__(
        self,
        plan_generator: PlanGenerator | None = None,
        task_store: Any = None,  # Would be Firebase/DB in real implementation
        plan_store: Any = None,
        execution_store: Any = None,
    ):
        self.plan_generator = plan_generator or PlanGenerator()
        self.task_store = task_store
        self.plan_store = plan_store
        self.execution_store = execution_store

        # In-memory stores for MVP
        self._tasks: dict[str, Task] = {}
        self._plans: dict[str, Plan] = {}
        self._executions: dict[str, Execution] = {}

    async def create_task(
        self,
        user_id: str,
        description: str,
        config: TaskConfig | None = None,
        template_id: str | None = None,
        generate_plan: bool = True,
    ) -> tuple[Task, Plan | None]:
        """
        Create a new task and optionally generate its plan.

        Args:
            user_id: User creating the task
            description: Task description
            config: Task configuration
            template_id: Optional template to use
            generate_plan: Whether to generate plan immediately

        Returns:
            Tuple of (task, plan or None)
        """
        task = Task.create(
            user_id=user_id,
            description=description,
            config=config,
            template_id=template_id,
        )
        self._tasks[task.id] = task

        plan = None
        if generate_plan:
            plan = await self.plan_generator.generate_plan(task)
            self._plans[plan.id] = plan

        return task, plan

    async def get_task(self, task_id: str) -> Task | None:
        """Get a task by ID."""
        return self._tasks.get(task_id)

    async def get_plan(self, task_id: str) -> Plan | None:
        """Get the plan for a task."""
        for plan in self._plans.values():
            if plan.task_id == task_id:
                return plan
        return None

    async def update_plan(self, plan: Plan) -> None:
        """Update a plan."""
        self._plans[plan.id] = plan

    async def start_execution(self, task_id: str) -> Execution:
        """
        Start executing a task.

        This creates an execution record and would trigger
        the Inngest workflow in a real implementation.
        """
        task = await self.get_task(task_id)
        if not task:
            raise ValueError(f"Task not found: {task_id}")

        plan = await self.get_plan(task_id)
        if not plan:
            raise ValueError(f"Plan not found for task: {task_id}")

        execution = Execution.create(task_id=task_id, plan_id=plan.id)
        self._executions[execution.id] = execution

        task.status = "running"
        task.updated_at = datetime.now(timezone.utc)

        # In real implementation, this would send event to Inngest
        # await inngest.send("task/execute", {"task_id": task_id})

        return execution

    async def get_execution(self, execution_id: str) -> Execution | None:
        """Get an execution by ID."""
        return self._executions.get(execution_id)

    async def list_executions(self, task_id: str) -> list[Execution]:
        """List all executions for a task."""
        return [e for e in self._executions.values() if e.task_id == task_id]

    async def update_todo(
        self,
        task_id: str,
        todo_id: int,
        status: TodoStatus,
        output: str | None = None,
        error: str | None = None,
    ) -> Plan | None:
        """
        Update a todo in the task's plan.

        Args:
            task_id: Task ID
            todo_id: Todo ID to update
            status: New status
            output: Output message (for completed)
            error: Error message (for failed)

        Returns:
            Updated plan or None if not found
        """
        plan = await self.get_plan(task_id)
        if not plan:
            return None

        now = datetime.now(timezone.utc)

        if status == TodoStatus.COMPLETED:
            plan.update_todo(
                todo_id,
                status=status,
                completed_at=now,
                output=output,
            )
        elif status == TodoStatus.FAILED:
            plan.update_todo(
                todo_id,
                status=status,
                error=error,
            )
        elif status == TodoStatus.IN_PROGRESS:
            plan.update_todo(
                todo_id,
                status=status,
                started_at=now,
            )
        else:
            plan.update_todo(todo_id, status=status)

        await self.update_plan(plan)
        return plan

    async def add_todo(
        self,
        task_id: str,
        content: str,
        insert_after: int | None = None,
    ) -> Todo | None:
        """
        Add a new todo to the task's plan.

        Args:
            task_id: Task ID
            content: Todo content
            insert_after: ID of todo to insert after

        Returns:
            New todo or None if plan not found
        """
        plan = await self.get_plan(task_id)
        if not plan:
            return None

        new_todo = plan.add_todo(content, insert_after=insert_after)
        await self.update_plan(plan)
        return new_todo

    async def complete_execution(
        self,
        execution_id: str,
        status: str,
        artifacts: list[str] | None = None,
        error: str | None = None,
    ) -> Execution | None:
        """
        Complete an execution.

        Args:
            execution_id: Execution ID
            status: Final status
            artifacts: Output artifact paths
            error: Error message if failed

        Returns:
            Updated execution or None if not found
        """
        execution = await self.get_execution(execution_id)
        if not execution:
            return None

        execution.status = status
        execution.completed_at = datetime.now(timezone.utc)
        if artifacts:
            execution.artifacts = artifacts

        # Update task status
        task = await self.get_task(execution.task_id)
        if task:
            task.status = "completed" if status == "completed" else "failed"
            task.updated_at = datetime.now(timezone.utc)

        return execution
