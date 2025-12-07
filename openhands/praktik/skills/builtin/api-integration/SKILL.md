# API Integration Skill

## Overview

This skill provides patterns for integrating with REST APIs reliably.

## Authentication

### API Key

```python
import requests

headers = {
    'Authorization': f'Bearer {api_key}',
    # or
    'X-API-Key': api_key,
}

response = requests.get(url, headers=headers)
```

### OAuth 2.0

```python
def get_oauth_token(client_id, client_secret, token_url):
    """Get OAuth 2.0 access token."""
    response = requests.post(token_url, data={
        'grant_type': 'client_credentials',
        'client_id': client_id,
        'client_secret': client_secret,
    })
    return response.json()['access_token']
```

## Error Handling

```python
import time
import random

def api_request(url, method='GET', retries=3, backoff=1):
    """Make API request with retry logic."""
    for attempt in range(retries):
        try:
            response = requests.request(method, url)

            if response.status_code == 429:  # Rate limited
                retry_after = int(response.headers.get('Retry-After', backoff * 2))
                time.sleep(retry_after)
                continue

            response.raise_for_status()
            return response.json()

        except requests.exceptions.RequestException as e:
            if attempt == retries - 1:
                raise
            delay = backoff * (2 ** attempt) + random.uniform(0, 1)
            time.sleep(delay)

    return None
```

## Rate Limiting

```python
import time
from functools import wraps

def rate_limit(calls_per_second):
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

@rate_limit(2)  # 2 calls per second
def fetch_data(endpoint):
    return requests.get(endpoint).json()
```

## Pagination

```python
def fetch_all_pages(base_url, params=None):
    """Fetch all pages from a paginated API."""
    params = params or {}
    results = []
    page = 1

    while True:
        params['page'] = page
        response = requests.get(base_url, params=params)
        data = response.json()

        if not data.get('items'):
            break

        results.extend(data['items'])

        if not data.get('has_more', False):
            break

        page += 1
        time.sleep(0.5)  # Rate limit

    return results
```

## Data Transformation

```python
def transform_response(data, mapping):
    """Transform API response using a field mapping."""
    if isinstance(data, list):
        return [transform_response(item, mapping) for item in data]

    result = {}
    for target_field, source_path in mapping.items():
        value = data
        for key in source_path.split('.'):
            value = value.get(key) if isinstance(value, dict) else None
        result[target_field] = value

    return result

# Usage
mapping = {
    'id': 'data.id',
    'name': 'data.attributes.name',
    'email': 'data.attributes.contact.email',
}
transformed = transform_response(api_response, mapping)
```

## Best Practices

1. **Always use timeouts**: `requests.get(url, timeout=30)`
2. **Handle rate limits gracefully**: Check for 429 status and Retry-After header
3. **Use session for multiple requests**: `session = requests.Session()`
4. **Validate responses**: Check status codes and response structure
5. **Log API calls**: Track request/response for debugging
