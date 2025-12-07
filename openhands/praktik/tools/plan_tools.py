"""
Plan tools for Praktik agents.

These tools allow the agent to read and update the plan file,
and to mark todos as completed or failed.
"""

from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

# Tool names as constants
PLAN_READ_TOOL_NAME = "plan_read"
PLAN_UPDATE_TOOL_NAME = "plan_update"
TODO_COMPLETE_TOOL_NAME = "todo_complete"
TODO_FAIL_TOOL_NAME = "todo_fail"
TODO_ADD_TOOL_NAME = "todo_add"

_PLAN_READ_DESCRIPTION = """Read the current task plan.

Returns the full plan including:
- Objective and context
- All todos with their current status
- Any notes added during execution

Use this tool to:
- Understand the overall task and your current step
- Review what has been completed so far
- Check remaining work
"""

PlanReadTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=PLAN_READ_TOOL_NAME,
        description=_PLAN_READ_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {},
            "required": [],
        },
    ),
)

_PLAN_UPDATE_DESCRIPTION = """Update the plan's objective, context, or notes.

Use this tool to:
- Refine the objective based on discoveries
- Add context that will help future steps
- Record observations in notes

Do NOT use this to update todo status - use todo_complete or todo_fail instead.
"""

PlanUpdateTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=PLAN_UPDATE_TOOL_NAME,
        description=_PLAN_UPDATE_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "objective": {
                    "type": "string",
                    "description": "Updated objective (optional)",
                },
                "context": {
                    "type": "string",
                    "description": "Updated context (optional)",
                },
                "notes": {
                    "type": "string",
                    "description": "Notes to append (optional)",
                },
            },
            "required": [],
        },
    ),
)

_TODO_COMPLETE_DESCRIPTION = """Mark the current todo as completed.

Call this when you have successfully finished the current step.
The output should summarize what was accomplished.

Parameters:
- output: Summary of what was done and any relevant file paths or results
"""

TodoCompleteTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=TODO_COMPLETE_TOOL_NAME,
        description=_TODO_COMPLETE_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "output": {
                    "type": "string",
                    "description": "Summary of what was accomplished and any relevant outputs",
                },
            },
            "required": ["output"],
        },
    ),
)

_TODO_FAIL_DESCRIPTION = """Mark the current todo as failed.

Call this if you cannot complete the current step.
Be specific about the failure reason.

Parameters:
- reason: Explanation of why the step failed
- recoverable: Whether retrying might succeed (e.g., transient error vs fundamental blocker)
"""

TodoFailTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=TODO_FAIL_TOOL_NAME,
        description=_TODO_FAIL_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "reason": {
                    "type": "string",
                    "description": "Explanation of why the step failed",
                },
                "recoverable": {
                    "type": "boolean",
                    "description": "Whether retrying might succeed",
                },
            },
            "required": ["reason", "recoverable"],
        },
    ),
)

_TODO_ADD_DESCRIPTION = """Add a new todo item to the plan.

Use this when you discover additional work is needed that wasn't in the original plan.

Parameters:
- content: Description of the new todo
- insert_after: ID of todo to insert after (optional, defaults to end)
"""

TodoAddTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=TODO_ADD_TOOL_NAME,
        description=_TODO_ADD_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "content": {
                    "type": "string",
                    "description": "Description of the new todo item",
                },
                "insert_after": {
                    "type": "integer",
                    "description": "ID of todo to insert after (optional)",
                },
            },
            "required": ["content"],
        },
    ),
)
