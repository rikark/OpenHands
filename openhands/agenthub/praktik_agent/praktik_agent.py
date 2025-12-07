"""
Praktik Agent - A plan-aware agent with skills and knowledge.

The Praktik Agent extends the CodeAct Agent with:
- Plan-file execution (reads/updates /workspace/PLAN.md)
- Progressive skill loading (3-layer: metadata, instructions, resources)
- Knowledge base access (/knowledge mount)
- Todo-based checkpointing for Inngest integration
"""

from __future__ import annotations

import os
from collections import deque
from pathlib import Path
from typing import TYPE_CHECKING

from openhands.llm.llm_registry import LLMRegistry

if TYPE_CHECKING:
    from litellm import ChatCompletionToolParam

    from openhands.events.action import Action
    from openhands.llm.llm import ModelResponse

import openhands.agenthub.codeact_agent.function_calling as codeact_function_calling
from openhands.agenthub.codeact_agent.codeact_agent import CodeActAgent
from openhands.agenthub.codeact_agent.tools.bash import create_cmd_run_tool
from openhands.agenthub.codeact_agent.tools.browser import BrowserTool
from openhands.agenthub.codeact_agent.tools.finish import FinishTool
from openhands.agenthub.codeact_agent.tools.ipython import IPythonTool
from openhands.agenthub.codeact_agent.tools.str_replace_editor import (
    create_str_replace_editor_tool,
)
from openhands.agenthub.codeact_agent.tools.think import ThinkTool
from openhands.controller.agent import Agent
from openhands.controller.state.state import State
from openhands.core.config import AgentConfig
from openhands.core.logger import openhands_logger as logger
from openhands.core.message import Message
from openhands.events.action import AgentFinishAction, MessageAction
from openhands.events.event import Event
from openhands.llm.llm_utils import check_tools
from openhands.memory.condenser import Condenser
from openhands.memory.condenser.condenser import Condensation, View
from openhands.memory.conversation_memory import ConversationMemory
from openhands.praktik.core.plan import Plan, Todo, TodoStatus
from openhands.praktik.skills.loader import SkillLoader
from openhands.praktik.tools.knowledge_tools import KnowledgeReadTool, KnowledgeSearchTool
from openhands.praktik.tools.plan_tools import (
    PlanReadTool,
    PlanUpdateTool,
    TodoAddTool,
    TodoCompleteTool,
    TodoFailTool,
)
from openhands.praktik.tools.skill_tools import InvokeSkillTool, SkillResourceTool
from openhands.runtime.plugins import (
    AgentSkillsRequirement,
    JupyterRequirement,
    PluginRequirement,
)
from openhands.utils.prompt import PromptManager


class PraktikAgentConfig(AgentConfig):
    """Configuration for Praktik Agent."""

    # Skills configuration
    skills_builtin_path: str | None = None
    skills_custom_path: str | None = None

    # Knowledge base configuration
    knowledge_enabled: bool = True

    # Plan configuration
    plan_enabled: bool = True
    workspace_path: str = "/workspace"

    # User context
    user_id: str | None = None


class PraktikAgent(Agent):
    """
    Praktik Agent with plan-aware execution, skills, and knowledge access.

    This agent is designed for scheduled, autonomous task execution with:
    - Plan-file based execution state
    - Progressive skill loading
    - Knowledge base integration
    - Checkpointing support for Inngest
    """

    VERSION = "1.0"

    sandbox_plugins: list[PluginRequirement] = [
        AgentSkillsRequirement(),
        JupyterRequirement(),
    ]

    config_model = PraktikAgentConfig

    def __init__(self, config: PraktikAgentConfig, llm_registry: LLMRegistry) -> None:
        """Initialize the Praktik Agent."""
        super().__init__(config, llm_registry)
        self.config: PraktikAgentConfig = config  # Type hint
        self.pending_actions: deque[Action] = deque()

        # Initialize skill loader
        self.skill_loader = SkillLoader(
            builtin_path=config.skills_builtin_path,
            custom_path=config.skills_custom_path,
        )

        # Load skill metadata (Layer 1)
        self.skill_loader.load_all_metadata(user_id=config.user_id)

        # Track loaded skill instructions (Layer 2)
        self._loaded_skill_instructions: dict[str, str] = {}

        # Current plan (if loaded)
        self._current_plan: Plan | None = None

        # Knowledge summary (generated at init or on demand)
        self._knowledge_summary: str | None = None

        self.reset()
        self.tools = self._get_tools()

        # Create ConversationMemory instance
        self.conversation_memory = ConversationMemory(self.config, self.prompt_manager)

        self.condenser = Condenser.from_config(self.config.condenser, llm_registry)
        logger.debug(f"Using condenser: {type(self.condenser)}")

        # Override with router if needed
        self.llm = self.llm_registry.get_router(self.config)

    @property
    def prompt_manager(self) -> PromptManager:
        if self._prompt_manager is None:
            self._prompt_manager = PromptManager(
                prompt_dir=os.path.join(os.path.dirname(__file__), "prompts"),
                system_prompt_filename=self.config.resolved_system_prompt_filename,
            )
        return self._prompt_manager

    def _get_tools(self) -> list[ChatCompletionToolParam]:
        """Get the tools available to this agent."""
        tools: list[ChatCompletionToolParam] = []

        # Core execution tools
        if self.config.enable_cmd:
            tools.append(create_cmd_run_tool(use_short_description=False))
        if self.config.enable_think:
            tools.append(ThinkTool)
        if self.config.enable_finish:
            tools.append(FinishTool)
        if self.config.enable_browsing:
            tools.append(BrowserTool)
        if self.config.enable_jupyter:
            tools.append(IPythonTool)
        if self.config.enable_editor:
            tools.append(
                create_str_replace_editor_tool(
                    use_short_description=False,
                    runtime_type=self.config.runtime,
                )
            )

        # Praktik-specific tools
        if self.config.plan_enabled:
            tools.extend([
                PlanReadTool,
                PlanUpdateTool,
                TodoCompleteTool,
                TodoFailTool,
                TodoAddTool,
            ])

        # Skill tools
        tools.extend([
            InvokeSkillTool,
            SkillResourceTool,
        ])

        # Knowledge tools
        if self.config.knowledge_enabled:
            tools.extend([
                KnowledgeSearchTool,
                KnowledgeReadTool,
            ])

        return tools

    def reset(self) -> None:
        """Reset the agent state."""
        super().reset()
        self.pending_actions.clear()
        self._loaded_skill_instructions.clear()
        self._current_plan = None
        self.skill_loader.reset_invoked()

    def get_system_prompt_additions(self) -> str:
        """Generate additional system prompt content for Praktik features."""
        sections = []

        # Available skills (Layer 1 - always included)
        skills_prompt = self.skill_loader.get_metadata_prompt(
            user_id=self.config.user_id
        )
        if skills_prompt and skills_prompt != "No skills available.":
            sections.append(f"## Available Skills\n\n{skills_prompt}")

        # Loaded skill instructions (Layer 2 - only when invoked)
        if self._loaded_skill_instructions:
            instructions = []
            for skill_name, content in self._loaded_skill_instructions.items():
                instructions.append(f"### {skill_name}\n\n{content}")
            sections.append(
                "## Loaded Skill Instructions\n\n" + "\n\n".join(instructions)
            )

        # Knowledge base summary
        if self.config.knowledge_enabled and self._knowledge_summary:
            sections.append(f"## Knowledge Base\n\n{self._knowledge_summary}")

        # Current plan summary (if loaded)
        if self._current_plan:
            progress = self._current_plan.progress_summary()
            plan_summary = f"""Current task: {self._current_plan.objective}
Progress: {progress['completed']}/{progress['total']} todos completed"""
            current_todo = self._current_plan.current_todo()
            if current_todo:
                plan_summary += f"\nCurrent step: {current_todo.content}"
            sections.append(f"## Current Plan\n\n{plan_summary}")

        return "\n\n".join(sections) if sections else ""

    def invoke_skill(self, skill_name: str) -> str:
        """
        Load a skill's instructions into the agent context (Layer 2).

        Returns the skill instructions for immediate use.
        """
        try:
            instructions = self.skill_loader.load_instructions(skill_name)
            self._loaded_skill_instructions[skill_name] = instructions
            logger.info(f"Loaded skill instructions: {skill_name}")
            return instructions
        except Exception as e:
            logger.error(f"Failed to load skill {skill_name}: {e}")
            raise

    def load_skill_resource(self, skill_name: str, resource_name: str) -> str:
        """Load a specific resource from a skill (Layer 3)."""
        return self.skill_loader.load_resource(skill_name, resource_name)

    def load_plan(self, plan_path: str | None = None) -> Plan | None:
        """Load the current plan from the workspace."""
        if plan_path is None:
            plan_path = f"{self.config.workspace_path}/PLAN.md"

        try:
            with open(plan_path) as f:
                content = f.read()
            self._current_plan = Plan.from_markdown(content)
            logger.info(f"Loaded plan: {self._current_plan.id}")
            return self._current_plan
        except FileNotFoundError:
            logger.debug(f"No plan file found at {plan_path}")
            return None
        except Exception as e:
            logger.error(f"Failed to load plan: {e}")
            return None

    def save_plan(self, plan_path: str | None = None) -> None:
        """Save the current plan to the workspace."""
        if self._current_plan is None:
            return

        if plan_path is None:
            plan_path = f"{self.config.workspace_path}/PLAN.md"

        Path(plan_path).parent.mkdir(parents=True, exist_ok=True)
        with open(plan_path, "w") as f:
            f.write(self._current_plan.to_markdown())
        logger.info(f"Saved plan: {self._current_plan.id}")

    def set_knowledge_summary(self, summary: str) -> None:
        """Set the knowledge base summary for the system prompt."""
        self._knowledge_summary = summary

    def step(self, state: State) -> Action:
        """Perform one step of agent execution."""
        # Continue with pending actions if any
        if self.pending_actions:
            return self.pending_actions.popleft()

        # Check for exit command
        latest_user_message = state.get_last_user_message()
        if latest_user_message and latest_user_message.content.strip() == "/exit":
            return AgentFinishAction()

        # Condense history
        condensed_history: list[Event] = []
        match self.condenser.condensed_history(state):
            case View(events=events):
                condensed_history = events
            case Condensation(action=condensation_action):
                return condensation_action

        logger.debug(
            f"Processing {len(condensed_history)} events from {len(state.history)} total"
        )

        # Build messages
        initial_user_message = self._get_initial_user_message(state.history)
        messages = self._get_messages(condensed_history, initial_user_message)

        # Call LLM
        params: dict = {
            "messages": messages,
            "tools": check_tools(self.tools, self.llm.config),
            "extra_body": {
                "metadata": state.to_llm_metadata(
                    model_name=self.llm.config.model, agent_name=self.name
                )
            },
        }

        response = self.llm.completion(**params)
        logger.debug(f"Response from LLM: {response}")

        actions = self.response_to_actions(response)
        logger.debug(f"Actions: {actions}")

        for action in actions:
            self.pending_actions.append(action)

        return self.pending_actions.popleft()

    def _get_initial_user_message(self, history: list[Event]) -> MessageAction:
        """Find the initial user message from history."""
        for event in history:
            if isinstance(event, MessageAction) and event.source == "user":
                return event
        raise ValueError("Initial user message not found in history")

    def _get_messages(
        self, events: list[Event], initial_user_message: MessageAction
    ) -> list[Message]:
        """Construct message history for LLM."""
        if not self.prompt_manager:
            raise Exception("Prompt Manager not instantiated")

        messages = self.conversation_memory.process_events(
            condensed_history=events,
            initial_user_action=initial_user_message,
            max_message_chars=self.llm.config.max_message_chars,
            vision_is_active=self.llm.vision_is_active(),
        )

        if self.llm.is_caching_prompt_active():
            self.conversation_memory.apply_prompt_caching(messages)

        return messages

    def response_to_actions(self, response: ModelResponse) -> list[Action]:
        """Convert LLM response to actions."""
        return codeact_function_calling.response_to_actions(
            response,
            mcp_tool_names=list(self.mcp_tools.keys()),
        )


# Register the agent
Agent.register("PraktikAgent", PraktikAgent)
