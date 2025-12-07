"""
Data Validation Utilities for Web Scraping

Provides validation functions for common data types and patterns
encountered in web scraping.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Callable
from urllib.parse import urlparse


@dataclass
class ValidationResult:
    """Result of a validation check."""

    valid: bool
    errors: list[str]
    warnings: list[str]

    @property
    def has_errors(self) -> bool:
        return len(self.errors) > 0

    @property
    def has_warnings(self) -> bool:
        return len(self.warnings) > 0


class Validator:
    """
    Composable validator for scraped data.

    Usage:
        validator = Validator()
        validator.require('name', str)
        validator.require('price', (int, float), lambda x: x > 0)
        validator.optional('description', str)

        result = validator.validate(item)
        if not result.valid:
            print(result.errors)
    """

    def __init__(self):
        self.rules: list[tuple[str, Callable[[Any], tuple[bool, str | None]]]] = []
        self.required_fields: set[str] = set()
        self.optional_fields: set[str] = set()

    def require(
        self,
        field: str,
        type_: type | tuple[type, ...] | None = None,
        validator: Callable[[Any], bool] | None = None,
        error_message: str | None = None,
    ) -> "Validator":
        """Add a required field validation rule."""
        self.required_fields.add(field)

        def check(data: dict[str, Any]) -> tuple[bool, str | None]:
            if field not in data or data[field] is None:
                return False, f"Missing required field: {field}"

            value = data[field]

            if type_ and not isinstance(value, type_):
                return False, f"Field '{field}' must be {type_}, got {type(value)}"

            if validator and not validator(value):
                return False, error_message or f"Field '{field}' failed validation"

            return True, None

        self.rules.append((field, check))
        return self

    def optional(
        self,
        field: str,
        type_: type | tuple[type, ...] | None = None,
        validator: Callable[[Any], bool] | None = None,
        error_message: str | None = None,
    ) -> "Validator":
        """Add an optional field validation rule."""
        self.optional_fields.add(field)

        def check(data: dict[str, Any]) -> tuple[bool, str | None]:
            if field not in data or data[field] is None:
                return True, None  # Optional, so OK if missing

            value = data[field]

            if type_ and not isinstance(value, type_):
                return False, f"Field '{field}' must be {type_}, got {type(value)}"

            if validator and not validator(value):
                return False, error_message or f"Field '{field}' failed validation"

            return True, None

        self.rules.append((field, check))
        return self

    def custom(
        self,
        name: str,
        validator: Callable[[dict[str, Any]], bool],
        error_message: str,
    ) -> "Validator":
        """Add a custom validation rule."""
        def check(data: dict[str, Any]) -> tuple[bool, str | None]:
            if validator(data):
                return True, None
            return False, error_message

        self.rules.append((name, check))
        return self

    def validate(self, data: dict[str, Any]) -> ValidationResult:
        """Validate data against all rules."""
        errors: list[str] = []
        warnings: list[str] = []

        for name, check in self.rules:
            valid, message = check(data)
            if not valid and message:
                errors.append(message)

        # Check for unknown fields (warning only)
        known_fields = self.required_fields | self.optional_fields
        for field in data:
            if field not in known_fields and known_fields:
                warnings.append(f"Unknown field: {field}")

        return ValidationResult(
            valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
        )


# Common validators
def is_url(value: str) -> bool:
    """Check if value is a valid URL."""
    try:
        result = urlparse(value)
        return all([result.scheme, result.netloc])
    except Exception:
        return False


def is_email(value: str) -> bool:
    """Check if value is a valid email."""
    pattern = r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$"
    return bool(re.match(pattern, value))


def is_price(value: Any) -> bool:
    """Check if value is a valid price."""
    if isinstance(value, (int, float)):
        return value >= 0
    if isinstance(value, str):
        try:
            # Remove currency symbols and parse
            cleaned = re.sub(r"[^\d.]", "", value)
            return float(cleaned) >= 0
        except (ValueError, TypeError):
            return False
    return False


def is_date(value: str, formats: list[str] | None = None) -> bool:
    """Check if value is a valid date string."""
    if formats is None:
        formats = [
            "%Y-%m-%d",
            "%Y-%m-%dT%H:%M:%S",
            "%Y-%m-%dT%H:%M:%SZ",
            "%d/%m/%Y",
            "%m/%d/%Y",
        ]

    for fmt in formats:
        try:
            datetime.strptime(value, fmt)
            return True
        except ValueError:
            continue
    return False


def min_length(n: int) -> Callable[[str], bool]:
    """Create a minimum length validator."""
    return lambda x: len(x) >= n


def max_length(n: int) -> Callable[[str], bool]:
    """Create a maximum length validator."""
    return lambda x: len(x) <= n


def in_range(min_val: float, max_val: float) -> Callable[[float], bool]:
    """Create a range validator."""
    return lambda x: min_val <= x <= max_val


def matches_pattern(pattern: str) -> Callable[[str], bool]:
    """Create a regex pattern validator."""
    regex = re.compile(pattern)
    return lambda x: bool(regex.match(x))


# Pre-built validators for common use cases
def create_product_validator() -> Validator:
    """Create a validator for product data."""
    return (
        Validator()
        .require("name", str, min_length(1), "Product name is required")
        .require("price", (int, float, str), is_price, "Invalid price format")
        .require("url", str, is_url, "Invalid product URL")
        .optional("description", str)
        .optional("image_url", str, is_url, "Invalid image URL")
        .optional("sku", str)
        .optional("availability", str)
    )


def create_article_validator() -> Validator:
    """Create a validator for article data."""
    return (
        Validator()
        .require("title", str, min_length(1), "Article title is required")
        .require("url", str, is_url, "Invalid article URL")
        .optional("author", str)
        .optional("date", str)
        .optional("content", str)
        .optional("summary", str)
    )


def create_contact_validator() -> Validator:
    """Create a validator for contact/person data."""
    return (
        Validator()
        .require("name", str, min_length(1), "Name is required")
        .optional("email", str, is_email, "Invalid email format")
        .optional("phone", str)
        .optional("company", str)
        .optional("title", str)
        .optional("url", str, is_url, "Invalid URL")
    )
