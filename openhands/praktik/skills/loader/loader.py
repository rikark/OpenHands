"""
Skill loader for Praktik.

Implements three-layer progressive loading:
- Layer 1: Metadata (name, description) - loaded at startup for system prompt
- Layer 2: Instructions (SKILL.md) - loaded when skill is invoked
- Layer 3: Resources (templates, scripts) - loaded on demand
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class SkillResource(BaseModel):
    """A resource bundled with a skill."""

    name: str
    path: str
    description: str


class SkillMetadata(BaseModel):
    """Metadata for a skill (Layer 1)."""

    name: str
    description: str
    allowed_tools: list[str] = Field(default_factory=list)
    resources: list[SkillResource] = Field(default_factory=list)
    builtin: bool = True
    user_id: str | None = None

    # Internal: path to the skill directory
    skill_path: Path | None = Field(default=None, exclude=True)


class SkillNotFoundError(Exception):
    """Raised when a skill is not found."""

    def __init__(self, skill_name: str):
        self.skill_name = skill_name
        super().__init__(f"Skill not found: {skill_name}")


class ResourceNotFoundError(Exception):
    """Raised when a skill resource is not found."""

    def __init__(self, skill_name: str, resource_name: str):
        self.skill_name = skill_name
        self.resource_name = resource_name
        super().__init__(f"Resource not found: {skill_name}/{resource_name}")


class SkillLoader:
    """
    Loads and manages skills with progressive disclosure.

    Skills are organized in directories:
        skills/
        ├── builtin/
        │   └── skill-name/
        │       ├── metadata.yaml
        │       ├── SKILL.md
        │       └── resources/
        └── custom/
            └── {user_id}/
                └── skill-name/
                    ├── metadata.yaml
                    └── SKILL.md
    """

    def __init__(
        self,
        builtin_path: str | Path | None = None,
        custom_path: str | Path | None = None,
    ):
        # Default to the builtin skills directory
        if builtin_path is None:
            builtin_path = Path(__file__).parent.parent / "builtin"
        self.builtin_path = Path(builtin_path)

        # Custom skills path (can be None if not supporting custom skills)
        self.custom_path = Path(custom_path) if custom_path else None

        # Cache for loaded metadata
        self._metadata_cache: dict[str, SkillMetadata] = {}

        # Track which skills have been invoked (Layer 2 loaded)
        self._invoked_skills: set[str] = set()

    def load_all_metadata(self, user_id: str | None = None) -> list[SkillMetadata]:
        """
        Load Layer 1 metadata for all available skills.

        Args:
            user_id: Optional user ID to load custom skills for

        Returns:
            List of skill metadata objects
        """
        skills: list[SkillMetadata] = []

        # Load builtin skills
        if self.builtin_path.exists():
            for skill_dir in self.builtin_path.iterdir():
                if skill_dir.is_dir() and (skill_dir / "metadata.yaml").exists():
                    try:
                        metadata = self._load_metadata_from_dir(skill_dir, builtin=True)
                        skills.append(metadata)
                        self._metadata_cache[metadata.name] = metadata
                    except Exception as e:
                        # Log but don't fail on individual skill load errors
                        print(f"Warning: Failed to load skill from {skill_dir}: {e}")

        # Load custom skills for user
        if self.custom_path and user_id:
            user_skills_path = self.custom_path / user_id
            if user_skills_path.exists():
                for skill_dir in user_skills_path.iterdir():
                    if skill_dir.is_dir() and (skill_dir / "metadata.yaml").exists():
                        try:
                            metadata = self._load_metadata_from_dir(
                                skill_dir, builtin=False, user_id=user_id
                            )
                            skills.append(metadata)
                            self._metadata_cache[metadata.name] = metadata
                        except Exception as e:
                            print(f"Warning: Failed to load skill from {skill_dir}: {e}")

        return skills

    def _load_metadata_from_dir(
        self, skill_dir: Path, builtin: bool = True, user_id: str | None = None
    ) -> SkillMetadata:
        """Load skill metadata from a directory."""
        metadata_path = skill_dir / "metadata.yaml"
        with open(metadata_path) as f:
            data: dict[str, Any] = yaml.safe_load(f)

        # Parse resources
        resources = []
        for res_data in data.get("resources", []):
            resources.append(SkillResource(**res_data))

        return SkillMetadata(
            name=data["name"],
            description=data["description"],
            allowed_tools=data.get("allowed_tools", []),
            resources=resources,
            builtin=builtin,
            user_id=user_id,
            skill_path=skill_dir,
        )

    def get_metadata_prompt(self, user_id: str | None = None) -> str:
        """
        Generate system prompt section with all skill metadata.

        This is Layer 1 - always included in the system prompt.
        """
        # Ensure metadata is loaded
        if not self._metadata_cache:
            self.load_all_metadata(user_id)

        lines = []
        for skill in self._metadata_cache.values():
            lines.append(f"- **{skill.name}**: {skill.description}")

        if not lines:
            return "No skills available."

        return "\n".join(lines)

    def get_skill(self, skill_name: str) -> SkillMetadata | None:
        """Get metadata for a specific skill."""
        return self._metadata_cache.get(skill_name)

    def load_instructions(self, skill_name: str) -> str:
        """
        Load Layer 2 - full SKILL.md content for a skill.

        Args:
            skill_name: Name of the skill to load

        Returns:
            The full skill instructions as a string

        Raises:
            SkillNotFoundError: If the skill is not found
        """
        metadata = self._metadata_cache.get(skill_name)
        if not metadata or not metadata.skill_path:
            raise SkillNotFoundError(skill_name)

        skill_md_path = metadata.skill_path / "SKILL.md"
        if not skill_md_path.exists():
            raise SkillNotFoundError(skill_name)

        self._invoked_skills.add(skill_name)
        return skill_md_path.read_text()

    def load_resource(self, skill_name: str, resource_name: str) -> str:
        """
        Load Layer 3 - specific resource file from a skill.

        Args:
            skill_name: Name of the skill
            resource_name: Name of the resource

        Returns:
            The resource content as a string

        Raises:
            SkillNotFoundError: If the skill is not found
            ResourceNotFoundError: If the resource is not found
        """
        metadata = self._metadata_cache.get(skill_name)
        if not metadata or not metadata.skill_path:
            raise SkillNotFoundError(skill_name)

        # Find the resource
        resource = next(
            (r for r in metadata.resources if r.name == resource_name), None
        )
        if not resource:
            raise ResourceNotFoundError(skill_name, resource_name)

        resource_path = metadata.skill_path / resource.path
        if not resource_path.exists():
            raise ResourceNotFoundError(skill_name, resource_name)

        return resource_path.read_text()

    def list_resources(self, skill_name: str) -> list[SkillResource]:
        """List available resources for a skill."""
        metadata = self._metadata_cache.get(skill_name)
        if not metadata:
            raise SkillNotFoundError(skill_name)
        return metadata.resources

    def is_invoked(self, skill_name: str) -> bool:
        """Check if a skill has been invoked (Layer 2 loaded)."""
        return skill_name in self._invoked_skills

    def get_invoked_skills(self) -> list[str]:
        """Get list of all invoked skills."""
        return list(self._invoked_skills)

    def reset_invoked(self) -> None:
        """Reset the set of invoked skills (for new task execution)."""
        self._invoked_skills.clear()
