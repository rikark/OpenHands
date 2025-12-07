"""
Pagination Utilities for Web Scraping

Provides utilities for handling paginated content across different
pagination styles (page numbers, cursors, offsets, etc.).
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, Callable, Generic, Iterator, TypeVar

T = TypeVar("T")


@dataclass
class Page(Generic[T]):
    """A single page of results."""

    items: list[T]
    page_number: int | None = None
    cursor: str | None = None
    has_next: bool = False
    total_items: int | None = None
    total_pages: int | None = None


class PaginationStrategy(ABC, Generic[T]):
    """Base class for pagination strategies."""

    @abstractmethod
    def get_first_page_params(self) -> dict[str, Any]:
        """Get parameters for the first page."""
        pass

    @abstractmethod
    def get_next_page_params(self, current_page: Page[T]) -> dict[str, Any] | None:
        """Get parameters for the next page, or None if no more pages."""
        pass

    @abstractmethod
    def parse_page(self, response: Any) -> Page[T]:
        """Parse a response into a Page object."""
        pass


class PageNumberPagination(PaginationStrategy[T]):
    """
    Standard page number pagination.

    Example: ?page=1, ?page=2, etc.
    """

    def __init__(
        self,
        page_param: str = "page",
        start_page: int = 1,
        items_key: str = "items",
        total_key: str | None = "total",
        per_page: int | None = None,
    ):
        self.page_param = page_param
        self.current_page = start_page
        self.items_key = items_key
        self.total_key = total_key
        self.per_page = per_page

    def get_first_page_params(self) -> dict[str, Any]:
        return {self.page_param: self.current_page}

    def get_next_page_params(self, current_page: Page[T]) -> dict[str, Any] | None:
        if not current_page.has_next:
            return None
        self.current_page += 1
        return {self.page_param: self.current_page}

    def parse_page(self, response: dict[str, Any]) -> Page[T]:
        items = response.get(self.items_key, [])
        total = response.get(self.total_key) if self.total_key else None

        # Determine if there's a next page
        has_next = len(items) > 0
        if total and self.per_page:
            total_pages = (total + self.per_page - 1) // self.per_page
            has_next = self.current_page < total_pages

        return Page(
            items=items,
            page_number=self.current_page,
            has_next=has_next,
            total_items=total,
        )


class OffsetPagination(PaginationStrategy[T]):
    """
    Offset-based pagination.

    Example: ?offset=0&limit=20, ?offset=20&limit=20, etc.
    """

    def __init__(
        self,
        offset_param: str = "offset",
        limit_param: str = "limit",
        limit: int = 20,
        items_key: str = "items",
        total_key: str | None = "total",
    ):
        self.offset_param = offset_param
        self.limit_param = limit_param
        self.limit = limit
        self.items_key = items_key
        self.total_key = total_key
        self.current_offset = 0

    def get_first_page_params(self) -> dict[str, Any]:
        return {
            self.offset_param: 0,
            self.limit_param: self.limit,
        }

    def get_next_page_params(self, current_page: Page[T]) -> dict[str, Any] | None:
        if not current_page.has_next:
            return None
        self.current_offset += self.limit
        return {
            self.offset_param: self.current_offset,
            self.limit_param: self.limit,
        }

    def parse_page(self, response: dict[str, Any]) -> Page[T]:
        items = response.get(self.items_key, [])
        total = response.get(self.total_key) if self.total_key else None

        has_next = len(items) == self.limit
        if total:
            has_next = self.current_offset + len(items) < total

        return Page(
            items=items,
            has_next=has_next,
            total_items=total,
        )


class CursorPagination(PaginationStrategy[T]):
    """
    Cursor-based pagination.

    Example: ?cursor=abc123
    """

    def __init__(
        self,
        cursor_param: str = "cursor",
        items_key: str = "items",
        cursor_key: str = "next_cursor",
    ):
        self.cursor_param = cursor_param
        self.items_key = items_key
        self.cursor_key = cursor_key
        self.current_cursor: str | None = None

    def get_first_page_params(self) -> dict[str, Any]:
        return {}

    def get_next_page_params(self, current_page: Page[T]) -> dict[str, Any] | None:
        if not current_page.cursor:
            return None
        return {self.cursor_param: current_page.cursor}

    def parse_page(self, response: dict[str, Any]) -> Page[T]:
        items = response.get(self.items_key, [])
        next_cursor = response.get(self.cursor_key)

        return Page(
            items=items,
            cursor=next_cursor,
            has_next=bool(next_cursor),
        )


class Paginator(Generic[T]):
    """
    Generic paginator that handles fetching and iterating through pages.
    """

    def __init__(
        self,
        fetch_fn: Callable[[dict[str, Any]], Any],
        strategy: PaginationStrategy[T],
        rate_limit_seconds: float = 1.0,
        max_pages: int | None = None,
    ):
        """
        Args:
            fetch_fn: Function that takes params and returns response
            strategy: Pagination strategy to use
            rate_limit_seconds: Delay between page fetches
            max_pages: Maximum number of pages to fetch
        """
        self.fetch_fn = fetch_fn
        self.strategy = strategy
        self.rate_limit_seconds = rate_limit_seconds
        self.max_pages = max_pages

    def pages(self) -> Iterator[Page[T]]:
        """Iterate through all pages."""
        params = self.strategy.get_first_page_params()
        page_count = 0

        while params is not None:
            if self.max_pages and page_count >= self.max_pages:
                break

            response = self.fetch_fn(params)
            page = self.strategy.parse_page(response)
            yield page

            page_count += 1
            params = self.strategy.get_next_page_params(page)

            if params and self.rate_limit_seconds > 0:
                time.sleep(self.rate_limit_seconds)

    def all_items(self) -> list[T]:
        """Fetch all items from all pages."""
        items: list[T] = []
        for page in self.pages():
            items.extend(page.items)
        return items

    def items(self) -> Iterator[T]:
        """Iterate through all items across all pages."""
        for page in self.pages():
            yield from page.items
