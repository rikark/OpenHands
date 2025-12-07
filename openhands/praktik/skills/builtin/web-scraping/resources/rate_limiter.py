"""
Rate Limiter for Web Scraping

Provides decorators and utilities for rate-limiting HTTP requests
to avoid overwhelming target servers.
"""

import time
import threading
from functools import wraps
from collections import deque
from typing import Callable, TypeVar

T = TypeVar("T")


class RateLimiter:
    """
    Token bucket rate limiter.

    Allows bursting up to max_tokens requests, then limits to
    tokens_per_second sustained rate.
    """

    def __init__(
        self,
        tokens_per_second: float = 1.0,
        max_tokens: int = 10,
    ):
        self.tokens_per_second = tokens_per_second
        self.max_tokens = max_tokens
        self.tokens = max_tokens
        self.last_update = time.monotonic()
        self.lock = threading.Lock()

    def acquire(self, tokens: int = 1) -> float:
        """
        Acquire tokens, blocking if necessary.

        Returns the time waited in seconds.
        """
        with self.lock:
            # Refill tokens based on elapsed time
            now = time.monotonic()
            elapsed = now - self.last_update
            self.tokens = min(
                self.max_tokens,
                self.tokens + elapsed * self.tokens_per_second
            )
            self.last_update = now

            # Wait if not enough tokens
            wait_time = 0
            if self.tokens < tokens:
                wait_time = (tokens - self.tokens) / self.tokens_per_second
                time.sleep(wait_time)
                self.tokens = 0
            else:
                self.tokens -= tokens

            return wait_time


def rate_limit(
    calls_per_second: float = 1.0,
    burst: int = 1,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator to rate-limit function calls.

    Args:
        calls_per_second: Maximum sustained call rate
        burst: Maximum burst size (default 1 = no bursting)

    Usage:
        @rate_limit(calls_per_second=2)
        def fetch_page(url):
            return requests.get(url)
    """
    limiter = RateLimiter(
        tokens_per_second=calls_per_second,
        max_tokens=burst,
    )

    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            limiter.acquire()
            return func(*args, **kwargs)
        return wrapper
    return decorator


class DomainRateLimiter:
    """
    Rate limiter that tracks limits per domain.

    Different domains can have different rate limits.
    """

    def __init__(
        self,
        default_rate: float = 1.0,
        domain_rates: dict[str, float] | None = None,
    ):
        self.default_rate = default_rate
        self.domain_rates = domain_rates or {}
        self.limiters: dict[str, RateLimiter] = {}
        self.lock = threading.Lock()

    def get_limiter(self, domain: str) -> RateLimiter:
        """Get or create a rate limiter for a domain."""
        with self.lock:
            if domain not in self.limiters:
                rate = self.domain_rates.get(domain, self.default_rate)
                self.limiters[domain] = RateLimiter(tokens_per_second=rate)
            return self.limiters[domain]

    def acquire(self, domain: str) -> float:
        """Acquire a token for the given domain."""
        return self.get_limiter(domain).acquire()


def extract_domain(url: str) -> str:
    """Extract domain from URL."""
    from urllib.parse import urlparse
    return urlparse(url).netloc


# Global domain rate limiter for convenience
_domain_limiter = DomainRateLimiter()


def rate_limit_by_domain(
    url_arg: str = "url",
    default_rate: float = 1.0,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """
    Decorator to rate-limit by domain.

    Args:
        url_arg: Name of the URL argument in the function
        default_rate: Default rate for unknown domains

    Usage:
        @rate_limit_by_domain()
        def fetch(url):
            return requests.get(url)
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        @wraps(func)
        def wrapper(*args, **kwargs) -> T:
            # Get URL from args or kwargs
            url = kwargs.get(url_arg)
            if url is None and args:
                url = args[0]

            if url:
                domain = extract_domain(url)
                _domain_limiter.acquire(domain)

            return func(*args, **kwargs)
        return wrapper
    return decorator
