# Web Scraping Skill

## Overview

This skill provides guidance for reliable web scraping that respects servers and produces clean data.

## Key Principles

### 1. Respect Rate Limits

Always implement rate limiting to avoid overwhelming target servers:

```python
import time
from functools import wraps

def rate_limit(calls_per_second=1):
    min_interval = 1.0 / calls_per_second
    last_call = [0]

    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            elapsed = time.time() - last_call[0]
            if elapsed < min_interval:
                time.sleep(min_interval - elapsed)
            last_call[0] = time.time()
            return func(*args, **kwargs)
        return wrapper
    return decorator
```

### 2. Handle Pagination

For paginated content, implement systematic pagination:

```python
def scrape_paginated(base_url, max_pages=100):
    """Scrape paginated content."""
    results = []
    page = 1

    while page <= max_pages:
        url = f"{base_url}?page={page}"
        data = fetch_page(url)

        if not data or not data.get('items'):
            break

        results.extend(data['items'])

        # Check for next page indicator
        if not data.get('has_next'):
            break

        page += 1
        time.sleep(1)  # Rate limit

    return results
```

### 3. Robust Error Handling

Implement retries with exponential backoff:

```python
import time
import random

def fetch_with_retry(url, max_retries=3, base_delay=1):
    """Fetch URL with retry logic."""
    for attempt in range(max_retries):
        try:
            response = fetch_url(url)
            if response.status_code == 200:
                return response
            elif response.status_code == 429:  # Rate limited
                delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                time.sleep(delay)
            else:
                response.raise_for_status()
        except Exception as e:
            if attempt == max_retries - 1:
                raise
            delay = base_delay * (2 ** attempt)
            time.sleep(delay)
    return None
```

### 4. Data Validation

Always validate scraped data:

```python
def validate_product(item):
    """Validate scraped product data."""
    required = ['name', 'price', 'url']

    for field in required:
        if field not in item or not item[field]:
            return False, f"Missing required field: {field}"

    # Validate price format
    if not isinstance(item['price'], (int, float)) or item['price'] < 0:
        return False, "Invalid price format"

    # Validate URL
    if not item['url'].startswith('http'):
        return False, "Invalid URL format"

    return True, None
```

### 5. Selector Strategy

Use robust selectors that are less likely to break:

1. **Prefer semantic selectors**: `article`, `main`, `nav` over `.class-name-123`
2. **Use data attributes**: `[data-product-id]` over positional selectors
3. **Multiple fallbacks**: Try several selector strategies

```python
def extract_price(element):
    """Extract price with multiple fallback selectors."""
    selectors = [
        '[data-price]',
        '.price-current',
        '.product-price',
        'span.price',
    ]

    for selector in selectors:
        price_el = element.select_one(selector)
        if price_el:
            return parse_price(price_el.text)

    return None
```

## Anti-Bot Considerations

### Headers

Always send appropriate headers:

```python
headers = {
    'User-Agent': 'Mozilla/5.0 (compatible; DataBot/1.0)',
    'Accept': 'text/html,application/xhtml+xml',
    'Accept-Language': 'en-US,en;q=0.9',
}
```

### Respect robots.txt

Check robots.txt before scraping:

```python
from urllib.robotparser import RobotFileParser

def can_fetch(url, user_agent='*'):
    """Check if URL can be fetched according to robots.txt."""
    from urllib.parse import urlparse

    parsed = urlparse(url)
    robots_url = f"{parsed.scheme}://{parsed.netloc}/robots.txt"

    rp = RobotFileParser()
    rp.set_url(robots_url)
    rp.read()

    return rp.can_fetch(user_agent, url)
```

## Output Format

Store scraped data in structured formats:

```python
import json
import csv

def save_results(data, output_path, format='json'):
    """Save scraped data to file."""
    if format == 'json':
        with open(output_path, 'w') as f:
            json.dump(data, f, indent=2)
    elif format == 'csv':
        if data:
            with open(output_path, 'w', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=data[0].keys())
                writer.writeheader()
                writer.writerows(data)
```

## Common Patterns

### E-commerce Product Scraping

```python
def scrape_products(url):
    """Scrape product listings."""
    products = []

    html = fetch_page(url)
    soup = parse_html(html)

    for item in soup.select('.product-item'):
        product = {
            'name': item.select_one('.product-name').text.strip(),
            'price': parse_price(item.select_one('.price').text),
            'url': item.select_one('a')['href'],
            'image': item.select_one('img')['src'],
        }

        valid, error = validate_product(product)
        if valid:
            products.append(product)

    return products
```

### News Article Scraping

```python
def scrape_article(url):
    """Scrape a news article."""
    html = fetch_page(url)
    soup = parse_html(html)

    return {
        'title': soup.select_one('h1').text.strip(),
        'author': soup.select_one('[rel="author"]').text.strip(),
        'date': soup.select_one('time')['datetime'],
        'content': '\n'.join(p.text for p in soup.select('article p')),
        'url': url,
    }
```

## Resources

Use `skill_resource` to load:
- `pagination`: Pagination handling utilities
- `rate_limiter`: Rate limiting decorator
- `data_validator`: Data validation utilities
