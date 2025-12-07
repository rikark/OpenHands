"""
Praktik Runtime - Extended Docker runtime with knowledge and template mounts.

The Praktik Runtime extends the Docker runtime with:
- /workspace - Task working directory (read/write)
- /knowledge - Shared knowledge base (read-only)
- /template - Starter files from template (copied at start)
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path
from typing import Callable

from openhands.core.config import OpenHandsConfig
from openhands.core.logger import openhands_logger as logger
from openhands.events import EventStream
from openhands.llm.llm_registry import LLMRegistry
from openhands.praktik.core.plan import Plan
from openhands.runtime.impl.docker.docker_runtime import DockerRuntime
from openhands.runtime.plugins import PluginRequirement


class PraktikRuntimeConfig:
    """Configuration for Praktik Runtime."""

    def __init__(
        self,
        knowledge_path: str | None = None,
        template_files_path: str | None = None,
        initial_plan: Plan | None = None,
    ):
        # Path to knowledge base directory (mounted read-only at /knowledge)
        self.knowledge_path = knowledge_path

        # Path to template starter files (copied to /workspace at init)
        self.template_files_path = template_files_path

        # Initial plan to write to /workspace/PLAN.md
        self.initial_plan = initial_plan


class PraktikRuntime(DockerRuntime):
    """
    Praktik Runtime with knowledge base and template support.

    Extends DockerRuntime with:
    - Knowledge base mount at /knowledge (read-only)
    - Template file copying at initialization
    - Plan file initialization
    """

    # Container paths
    KNOWLEDGE_MOUNT_PATH = "/knowledge"
    WORKSPACE_PATH = "/workspace"
    PLAN_FILE_PATH = "/workspace/PLAN.md"
    OUTPUT_PATH = "/workspace/output"

    def __init__(
        self,
        config: OpenHandsConfig,
        event_stream: EventStream,
        llm_registry: LLMRegistry,
        sid: str = "default",
        plugins: list[PluginRequirement] | None = None,
        env_vars: dict[str, str] | None = None,
        status_callback: Callable | None = None,
        attach_to_existing: bool = False,
        headless_mode: bool = True,
        praktik_config: PraktikRuntimeConfig | None = None,
    ):
        """Initialize the Praktik Runtime."""
        self.praktik_config = praktik_config or PraktikRuntimeConfig()

        super().__init__(
            config=config,
            event_stream=event_stream,
            llm_registry=llm_registry,
            sid=sid,
            plugins=plugins,
            env_vars=env_vars,
            status_callback=status_callback,
            attach_to_existing=attach_to_existing,
            headless_mode=headless_mode,
        )

    def _process_volumes(self) -> dict[str, dict[str, str]]:
        """Process volume mounts including Praktik-specific mounts."""
        # Get base volumes from parent
        volumes = super()._process_volumes()

        # Add knowledge base mount (read-only)
        if self.praktik_config.knowledge_path:
            knowledge_path = os.path.abspath(self.praktik_config.knowledge_path)
            if os.path.exists(knowledge_path):
                volumes[knowledge_path] = {
                    "bind": self.KNOWLEDGE_MOUNT_PATH,
                    "mode": "ro",  # Read-only
                }
                logger.info(
                    f"Praktik: Mounting knowledge base {knowledge_path} -> {self.KNOWLEDGE_MOUNT_PATH}"
                )
            else:
                logger.warning(
                    f"Praktik: Knowledge path does not exist: {knowledge_path}"
                )

        return volumes

    async def setup_initial_env(self) -> None:
        """Set up the initial environment including Praktik-specific setup."""
        # Run parent setup
        await super().setup_initial_env()

        # Copy template files if specified
        if self.praktik_config.template_files_path:
            await self._copy_template_files()

        # Write initial plan file if specified
        if self.praktik_config.initial_plan:
            await self._write_initial_plan()

        # Create output directory
        await self._create_output_directory()

    async def _copy_template_files(self) -> None:
        """Copy template starter files to workspace."""
        template_path = self.praktik_config.template_files_path
        if not template_path or not os.path.exists(template_path):
            logger.warning(f"Praktik: Template path not found: {template_path}")
            return

        template_path = Path(template_path)
        logger.info(f"Praktik: Copying template files from {template_path}")

        # Copy each file/directory from template to workspace
        for item in template_path.iterdir():
            if item.is_file():
                # Read file content and write to workspace
                content = item.read_text()
                dest_path = f"{self.WORKSPACE_PATH}/{item.name}"
                await self._write_file_to_container(dest_path, content)
                logger.debug(f"Praktik: Copied template file {item.name}")
            elif item.is_dir():
                # Recursively copy directory
                await self._copy_directory_to_container(
                    item, f"{self.WORKSPACE_PATH}/{item.name}"
                )
                logger.debug(f"Praktik: Copied template directory {item.name}")

    async def _copy_directory_to_container(
        self, src_dir: Path, dest_dir: str
    ) -> None:
        """Recursively copy a directory to the container."""
        # Create the destination directory
        from openhands.events.action import CmdRunAction

        result = await self.run(CmdRunAction(command=f"mkdir -p '{dest_dir}'"))

        for item in src_dir.iterdir():
            if item.is_file():
                content = item.read_text()
                await self._write_file_to_container(f"{dest_dir}/{item.name}", content)
            elif item.is_dir():
                await self._copy_directory_to_container(
                    item, f"{dest_dir}/{item.name}"
                )

    async def _write_file_to_container(self, path: str, content: str) -> None:
        """Write a file to the container."""
        from openhands.events.action import FileWriteAction

        await self.write(FileWriteAction(path=path, content=content))

    async def _write_initial_plan(self) -> None:
        """Write the initial plan file to workspace."""
        if not self.praktik_config.initial_plan:
            return

        plan_content = self.praktik_config.initial_plan.to_markdown()
        await self._write_file_to_container(self.PLAN_FILE_PATH, plan_content)
        logger.info(f"Praktik: Wrote initial plan to {self.PLAN_FILE_PATH}")

    async def _create_output_directory(self) -> None:
        """Create the output directory in workspace."""
        from openhands.events.action import CmdRunAction

        await self.run(CmdRunAction(command=f"mkdir -p '{self.OUTPUT_PATH}'"))
        logger.debug(f"Praktik: Created output directory at {self.OUTPUT_PATH}")

    async def get_plan(self) -> Plan | None:
        """Read the current plan from the workspace."""
        from openhands.events.action import FileReadAction

        try:
            result = await self.read(FileReadAction(path=self.PLAN_FILE_PATH))
            if result.content:
                return Plan.from_markdown(result.content)
        except Exception as e:
            logger.debug(f"Praktik: Could not read plan: {e}")
        return None

    async def save_plan(self, plan: Plan) -> None:
        """Save the plan to the workspace."""
        await self._write_file_to_container(
            self.PLAN_FILE_PATH, plan.to_markdown()
        )
        logger.debug(f"Praktik: Saved plan version {plan.version}")

    def get_knowledge_path(self) -> str:
        """Get the container path for the knowledge base."""
        return self.KNOWLEDGE_MOUNT_PATH

    def get_workspace_path(self) -> str:
        """Get the container path for the workspace."""
        return self.WORKSPACE_PATH

    def get_output_path(self) -> str:
        """Get the container path for outputs."""
        return self.OUTPUT_PATH
