"""
Skill tools for Praktik agents.

Skills provide specialized knowledge and instructions for specific tasks.
They use progressive loading:
- Layer 1: Metadata (name, description) - always in system prompt
- Layer 2: Instructions (SKILL.md) - loaded on invoke
- Layer 3: Resources (templates, scripts) - loaded on demand
"""

from litellm import ChatCompletionToolParam, ChatCompletionToolParamFunctionChunk

# Tool names as constants
INVOKE_SKILL_TOOL_NAME = "invoke_skill"
SKILL_RESOURCE_TOOL_NAME = "skill_resource"

_INVOKE_SKILL_DESCRIPTION = """Load a skill's full instructions into your context.

Use this when you need specialized guidance for a task. Available skills
are listed in your system prompt with brief descriptions.

After invoking a skill, you will receive detailed instructions for that
capability. The skill may also make additional resources available.

Parameters:
- skill_name: Name of the skill to load (e.g., 'web-scraping', 'data-analysis')
"""

InvokeSkillTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=INVOKE_SKILL_TOOL_NAME,
        description=_INVOKE_SKILL_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "skill_name": {
                    "type": "string",
                    "description": "Name of the skill to load",
                },
            },
            "required": ["skill_name"],
        },
    ),
)

_SKILL_RESOURCE_DESCRIPTION = """Load a specific resource from an invoked skill.

Skills may bundle resources like code templates, configuration files,
or helper scripts. Use this tool to access them after invoking a skill.

Parameters:
- skill_name: Name of the skill that owns the resource
- resource_name: Name of the resource to load
"""

SkillResourceTool = ChatCompletionToolParam(
    type="function",
    function=ChatCompletionToolParamFunctionChunk(
        name=SKILL_RESOURCE_TOOL_NAME,
        description=_SKILL_RESOURCE_DESCRIPTION,
        parameters={
            "type": "object",
            "properties": {
                "skill_name": {
                    "type": "string",
                    "description": "Name of the skill that owns the resource",
                },
                "resource_name": {
                    "type": "string",
                    "description": "Name of the resource to load",
                },
            },
            "required": ["skill_name", "resource_name"],
        },
    ),
)
