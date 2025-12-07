"""
Plan file schema and parser for Praktik.

Plans are markdown files that serve as the source of truth for task execution.
They contain:
- Metadata (task ID, version, timestamps)
- Objective and context
- Todo list with statuses
- Notes section for agent observations

The plan file is persisted at /workspace/PLAN.md and is read by the agent
on startup (or restart via Inngest) to continue execution.
"""

from __future__ import annotations

import re
from datetime import datetime, timezone
from enum import Enum
from typing import Any

import yaml
from pydantic import BaseModel, Field


class TodoStatus(str, Enum):
    """Status of a todo item."""

    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"


class Todo(BaseModel):
    """A single todo item in a plan."""

    id: int
    content: str
    status: TodoStatus = TodoStatus.PENDING
    started_at: datetime | None = None
    completed_at: datetime | None = None
    output: str | None = None
    error: str | None = None

    def is_actionable(self) -> bool:
        """Check if this todo can be worked on."""
        return self.status in (TodoStatus.PENDING, TodoStatus.IN_PROGRESS)

    def is_terminal(self) -> bool:
        """Check if this todo has reached a final state."""
        return self.status in (
            TodoStatus.COMPLETED,
            TodoStatus.FAILED,
            TodoStatus.SKIPPED,
        )


class Plan(BaseModel):
    """
    A task execution plan.

    Plans are the source of truth for Praktik task execution. They are:
    - Human-readable markdown files
    - Machine-parseable for checkpoint/resume
    - Editable by both humans and agents
    """

    id: str
    task_id: str
    version: int = 1
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    objective: str
    context: str | None = None
    todos: list[Todo] = Field(default_factory=list)
    notes: str | None = None

    def current_todo(self) -> Todo | None:
        """Get the first non-completed todo."""
        for todo in self.todos:
            if todo.is_actionable():
                return todo
        return None

    def get_todo(self, todo_id: int) -> Todo | None:
        """Get a todo by ID."""
        for todo in self.todos:
            if todo.id == todo_id:
                return todo
        return None

    def update_todo(
        self,
        todo_id: int,
        status: TodoStatus | None = None,
        started_at: datetime | None = None,
        completed_at: datetime | None = None,
        output: str | None = None,
        error: str | None = None,
    ) -> bool:
        """Update a todo item. Returns True if found and updated."""
        todo = self.get_todo(todo_id)
        if not todo:
            return False

        if status is not None:
            todo.status = status
        if started_at is not None:
            todo.started_at = started_at
        if completed_at is not None:
            todo.completed_at = completed_at
        if output is not None:
            todo.output = output
        if error is not None:
            todo.error = error

        self.updated_at = datetime.now(timezone.utc)
        self.version += 1
        return True

    def add_todo(self, content: str, insert_after: int | None = None) -> Todo:
        """Add a new todo item."""
        # Find the next ID
        max_id = max((t.id for t in self.todos), default=0)
        new_todo = Todo(id=max_id + 1, content=content)

        if insert_after is not None:
            # Find position to insert after
            for i, todo in enumerate(self.todos):
                if todo.id == insert_after:
                    self.todos.insert(i + 1, new_todo)
                    break
            else:
                self.todos.append(new_todo)
        else:
            self.todos.append(new_todo)

        self.updated_at = datetime.now(timezone.utc)
        self.version += 1
        return new_todo

    def completed_todos(self) -> list[Todo]:
        """Get all completed todos."""
        return [t for t in self.todos if t.status == TodoStatus.COMPLETED]

    def pending_todos(self) -> list[Todo]:
        """Get all pending todos."""
        return [t for t in self.todos if t.status == TodoStatus.PENDING]

    def is_complete(self) -> bool:
        """Check if all todos are in terminal state."""
        return all(t.is_terminal() for t in self.todos)

    def has_failures(self) -> bool:
        """Check if any todos failed."""
        return any(t.status == TodoStatus.FAILED for t in self.todos)

    def progress_summary(self) -> dict[str, int]:
        """Get a summary of todo statuses."""
        summary: dict[str, int] = {
            "total": len(self.todos),
            "completed": 0,
            "pending": 0,
            "in_progress": 0,
            "failed": 0,
            "skipped": 0,
        }
        for todo in self.todos:
            summary[todo.status.value] += 1
        return summary

    def to_markdown(self) -> str:
        """Serialize the plan to markdown format."""
        lines = []

        # YAML frontmatter
        frontmatter = {
            "id": self.id,
            "task_id": self.task_id,
            "version": self.version,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }
        lines.append("---")
        lines.append(yaml.dump(frontmatter, default_flow_style=False).strip())
        lines.append("---")
        lines.append("")

        # Objective
        lines.append("# Objective")
        lines.append("")
        lines.append(self.objective)
        lines.append("")

        # Context (optional)
        if self.context:
            lines.append("## Context")
            lines.append("")
            lines.append(self.context)
            lines.append("")

        # Todos
        lines.append("## Todos")
        lines.append("")
        for todo in self.todos:
            # Checkbox based on status
            if todo.status == TodoStatus.COMPLETED:
                checkbox = "[x]"
            elif todo.status == TodoStatus.FAILED:
                checkbox = "[!]"
            elif todo.status == TodoStatus.SKIPPED:
                checkbox = "[-]"
            elif todo.status == TodoStatus.IN_PROGRESS:
                checkbox = "[~]"
            else:
                checkbox = "[ ]"

            lines.append(f"- {checkbox} {todo.id}. {todo.content}")

            # Add metadata as indented items
            if todo.status != TodoStatus.PENDING:
                if todo.started_at:
                    lines.append(f"  - started_at: {todo.started_at.isoformat()}")
                if todo.completed_at:
                    lines.append(f"  - completed_at: {todo.completed_at.isoformat()}")
                if todo.output:
                    lines.append(f"  - output: {todo.output}")
                if todo.error:
                    lines.append(f"  - error: {todo.error}")

            lines.append("")

        # Notes (optional)
        if self.notes:
            lines.append("## Notes")
            lines.append("")
            lines.append(self.notes)
            lines.append("")

        return "\n".join(lines)

    @classmethod
    def from_markdown(cls, content: str) -> Plan:
        """Parse a plan from markdown format."""
        # Extract YAML frontmatter
        frontmatter_match = re.match(
            r"^---\n(.*?)\n---\n", content, re.DOTALL
        )
        if not frontmatter_match:
            raise ValueError("Plan must have YAML frontmatter")

        frontmatter_str = frontmatter_match.group(1)
        frontmatter: dict[str, Any] = yaml.safe_load(frontmatter_str)

        # Parse timestamps
        created_at = frontmatter.get("created_at")
        if isinstance(created_at, str):
            created_at = datetime.fromisoformat(created_at)
        elif created_at is None:
            created_at = datetime.now(timezone.utc)

        updated_at = frontmatter.get("updated_at")
        if isinstance(updated_at, str):
            updated_at = datetime.fromisoformat(updated_at)
        elif updated_at is None:
            updated_at = datetime.now(timezone.utc)

        # Remove frontmatter from content
        body = content[frontmatter_match.end():]

        # Extract objective
        objective_match = re.search(
            r"# Objective\n\n(.*?)(?=\n## |\n# |\Z)", body, re.DOTALL
        )
        objective = objective_match.group(1).strip() if objective_match else ""

        # Extract context (optional)
        context_match = re.search(
            r"## Context\n\n(.*?)(?=\n## |\n# |\Z)", body, re.DOTALL
        )
        context = context_match.group(1).strip() if context_match else None

        # Extract todos
        todos_match = re.search(
            r"## Todos\n\n(.*?)(?=\n## |\n# |\Z)", body, re.DOTALL
        )
        todos: list[Todo] = []
        if todos_match:
            todos_content = todos_match.group(1)
            todos = cls._parse_todos(todos_content)

        # Extract notes (optional)
        notes_match = re.search(
            r"## Notes\n\n(.*?)(?=\n## |\n# |\Z)", body, re.DOTALL
        )
        notes = notes_match.group(1).strip() if notes_match else None

        return cls(
            id=frontmatter.get("id", ""),
            task_id=frontmatter.get("task_id", ""),
            version=frontmatter.get("version", 1),
            created_at=created_at,
            updated_at=updated_at,
            objective=objective,
            context=context,
            todos=todos,
            notes=notes,
        )

    @classmethod
    def _parse_todos(cls, content: str) -> list[Todo]:
        """Parse todo items from markdown content."""
        todos: list[Todo] = []

        # Pattern for todo items: - [x] 1. Content
        todo_pattern = re.compile(
            r"^- \[(.)\] (\d+)\. (.+?)$", re.MULTILINE
        )

        # Pattern for todo metadata: - key: value
        metadata_pattern = re.compile(
            r"^  - (\w+): (.+?)$", re.MULTILINE
        )

        # Find all todo items
        lines = content.split("\n")
        current_todo: dict[str, Any] | None = None

        for line in lines:
            todo_match = todo_pattern.match(line)
            if todo_match:
                # Save previous todo if exists
                if current_todo:
                    todos.append(Todo(**current_todo))

                # Parse checkbox status
                checkbox = todo_match.group(1)
                status_map = {
                    "x": TodoStatus.COMPLETED,
                    "!": TodoStatus.FAILED,
                    "-": TodoStatus.SKIPPED,
                    "~": TodoStatus.IN_PROGRESS,
                    " ": TodoStatus.PENDING,
                }
                status = status_map.get(checkbox, TodoStatus.PENDING)

                current_todo = {
                    "id": int(todo_match.group(2)),
                    "content": todo_match.group(3),
                    "status": status,
                }
                continue

            # Check for metadata
            if current_todo:
                metadata_match = metadata_pattern.match(line)
                if metadata_match:
                    key = metadata_match.group(1)
                    value = metadata_match.group(2)

                    if key in ("started_at", "completed_at"):
                        value = datetime.fromisoformat(value)

                    current_todo[key] = value

        # Don't forget the last todo
        if current_todo:
            todos.append(Todo(**current_todo))

        return todos

    @classmethod
    def create(
        cls,
        task_id: str,
        objective: str,
        todos: list[str],
        context: str | None = None,
        plan_id: str | None = None,
    ) -> Plan:
        """Create a new plan with the given todos."""
        import uuid

        return cls(
            id=plan_id or f"plan_{uuid.uuid4().hex[:12]}",
            task_id=task_id,
            objective=objective,
            context=context,
            todos=[
                Todo(id=i + 1, content=content) for i, content in enumerate(todos)
            ],
        )
