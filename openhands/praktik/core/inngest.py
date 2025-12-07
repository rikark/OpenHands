"""
Inngest workflow definitions for Praktik.

Inngest provides:
- Durable execution with checkpointing
- Cron-based scheduling
- Retry policies
- Step-based execution

Each todo in a plan becomes an Inngest step, providing automatic
checkpointing and resume capability.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Callable, TypeVar

from pydantic import BaseModel

from openhands.praktik.core.plan import Plan, Todo, TodoStatus

# Type for step functions
T = TypeVar("T")


class TaskStatus(str, Enum):
    """Status of a task execution."""

    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


@dataclass
class TodoResult:
    """Result of executing a single todo."""

    todo_id: int
    status: TodoStatus
    output: str | None = None
    error: str | None = None
    recoverable: bool = True


@dataclass
class TaskResult:
    """Result of executing a full task."""

    task_id: str
    status: TaskStatus
    plan_id: str | None = None
    completed_todos: int = 0
    total_todos: int = 0
    error: str | None = None
    artifacts: list[str] | None = None


class InngestContext:
    """
    Context provided to Inngest functions.

    In a real Inngest integration, this would be provided by the SDK.
    This is a placeholder for the interface.
    """

    def __init__(self, event_data: dict[str, Any]):
        self.event = InngestEvent(data=event_data)


class InngestEvent:
    """Event data passed to Inngest functions."""

    def __init__(self, data: dict[str, Any]):
        self.data = data


class InngestStep:
    """
    Step execution interface for checkpointing.

    Each step.run() call creates a checkpoint. If the function fails
    and retries, it will skip already-completed steps.
    """

    async def run(self, step_id: str, fn: Callable[[], T]) -> T:
        """
        Run a step with checkpointing.

        Args:
            step_id: Unique identifier for this step
            fn: Function to execute

        Returns:
            The result of the function
        """
        # In a real implementation, this would:
        # 1. Check if step already completed (return cached result)
        # 2. Execute function
        # 3. Store result for checkpointing
        # 4. Return result

        # For now, just execute the function
        if asyncio.iscoroutinefunction(fn):
            return await fn()
        return fn()

    async def send_event(self, event_name: str, data: dict[str, Any]) -> None:
        """
        Send an event to trigger another function.

        Args:
            event_name: Name of the event to send
            data: Event payload
        """
        # In a real implementation, this would publish to Inngest
        pass

    async def sleep(self, duration: str) -> None:
        """
        Sleep for a duration (with checkpointing).

        Args:
            duration: Duration string (e.g., "1h", "30m", "10s")
        """
        # Parse duration and sleep
        # In real Inngest, this is durable (survives restarts)
        seconds = self._parse_duration(duration)
        await asyncio.sleep(seconds)

    def _parse_duration(self, duration: str) -> float:
        """Parse duration string to seconds."""
        unit = duration[-1]
        value = float(duration[:-1])
        multipliers = {"s": 1, "m": 60, "h": 3600, "d": 86400}
        return value * multipliers.get(unit, 1)


class PraktikWorkflows:
    """
    Inngest workflow definitions for Praktik.

    These would be registered with Inngest in a real deployment.
    """

    def __init__(
        self,
        load_plan: Callable[[str], Plan | None],
        save_plan: Callable[[Plan], None],
        execute_todo: Callable[[str, Plan, Todo], TodoResult],
        setup_workspace: Callable[[str, Plan], None],
        finalize_task: Callable[[str], list[str]],
    ):
        """
        Initialize workflows with dependency injection.

        Args:
            load_plan: Function to load a plan by task ID
            save_plan: Function to save a plan
            execute_todo: Function to execute a single todo
            setup_workspace: Function to set up workspace for a task
            finalize_task: Function to finalize task and return artifact paths
        """
        self.load_plan = load_plan
        self.save_plan = save_plan
        self.execute_todo = execute_todo
        self.setup_workspace = setup_workspace
        self.finalize_task = finalize_task

    async def execute_task(
        self, ctx: InngestContext, step: InngestStep
    ) -> TaskResult:
        """
        Execute a task with per-todo checkpointing.

        This is the main workflow function that:
        1. Loads or generates the plan
        2. Sets up the workspace
        3. Executes each todo as a separate step
        4. Finalizes and returns results

        Event data:
            task_id: ID of the task to execute
            schedule_id: Optional schedule ID if triggered by cron
        """
        task_id = ctx.event.data["task_id"]
        schedule_id = ctx.event.data.get("schedule_id")

        # Step 1: Load the plan
        plan = await step.run(
            "load-plan",
            lambda: self.load_plan(task_id)
        )

        if plan is None:
            return TaskResult(
                task_id=task_id,
                status=TaskStatus.FAILED,
                error="Plan not found for task",
            )

        # Step 2: Setup workspace
        await step.run(
            "setup-workspace",
            lambda: self.setup_workspace(task_id, plan)
        )

        # Step 3: Execute each todo
        completed_count = 0
        total_todos = len(plan.todos)

        while True:
            # Reload plan to get current state (may have been updated)
            plan = await step.run(
                f"reload-plan-v{plan.version}",
                lambda: self.load_plan(task_id)
            )

            if plan is None:
                break

            current_todo = plan.current_todo()
            if current_todo is None:
                # All todos completed
                break

            # Execute this todo - this is the checkpoint
            result = await step.run(
                f"todo-{current_todo.id}",
                lambda: self.execute_todo(task_id, plan, current_todo)
            )

            # Update plan based on result
            if result.status == TodoStatus.COMPLETED:
                plan.update_todo(
                    current_todo.id,
                    status=TodoStatus.COMPLETED,
                    completed_at=datetime.now(timezone.utc),
                    output=result.output,
                )
                completed_count += 1
            elif result.status == TodoStatus.FAILED:
                plan.update_todo(
                    current_todo.id,
                    status=TodoStatus.FAILED,
                    error=result.error,
                )
                # Save plan and check if recoverable
                self.save_plan(plan)

                if not result.recoverable:
                    return TaskResult(
                        task_id=task_id,
                        status=TaskStatus.FAILED,
                        plan_id=plan.id,
                        completed_todos=completed_count,
                        total_todos=total_todos,
                        error=f"Todo {current_todo.id} failed: {result.error}",
                    )
                # For recoverable errors, Inngest retry will handle it
                raise Exception(f"Recoverable error in todo {current_todo.id}: {result.error}")

            # Save updated plan
            self.save_plan(plan)

        # Step 4: Finalize
        artifacts = await step.run(
            "finalize",
            lambda: self.finalize_task(task_id)
        )

        return TaskResult(
            task_id=task_id,
            status=TaskStatus.COMPLETED,
            plan_id=plan.id if plan else None,
            completed_todos=completed_count,
            total_todos=total_todos,
            artifacts=artifacts,
        )

    async def check_schedules(
        self, ctx: InngestContext, step: InngestStep
    ) -> dict[str, Any]:
        """
        Check for due schedules and trigger task executions.

        This would be triggered by a cron: "* * * * *" (every minute)

        In a real implementation, this would:
        1. Query database for due schedules
        2. Send events to trigger task executions
        3. Update schedule last_run timestamps
        """
        # Placeholder - in real implementation, query database
        due_schedules: list[dict[str, Any]] = []

        triggered_count = 0
        for schedule in due_schedules:
            await step.send_event(
                "task/execute",
                data={
                    "task_id": schedule["task_id"],
                    "schedule_id": schedule["id"],
                }
            )
            triggered_count += 1

        return {
            "triggered_count": triggered_count,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }


# Example configuration for Inngest function registration
INNGEST_FUNCTIONS = {
    "execute-task": {
        "fn_id": "praktik-execute-task",
        "trigger": {"event": "task/execute"},
        "retries": 3,
    },
    "check-schedules": {
        "fn_id": "praktik-check-schedules",
        "trigger": {"cron": "* * * * *"},  # Every minute
        "retries": 1,
    },
}
