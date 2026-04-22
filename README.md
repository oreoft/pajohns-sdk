# Papa John's API SDK (Unofficial)

A modern, robust, and strongly-typed Python SDK for interacting with the Papa John's ordering API. Built with `pydantic` and `requests`.

> **Disclaimer**: This is an unofficial SDK and is not affiliated with, maintained, authorized, endorsed, or sponsored by Papa John's International, Inc. or any of its affiliates.

## Features

- **Object-Oriented API**: Modern interface designed similar to Stripe and OpenAI SDKs.
- **Strong Typing**: Full `pydantic` request/response models mapping for IDE auto-completion.
- **Camel/Snake Case Mapping**: Automatically maps Python's `snake_case` to the API's `camelCase` payload requirements.
- **Stateless/Stateful Support**: Works flawlessly in stateless environments (like serverless/lambdas) and offers local session persistence out-of-the-box for local scripts.
- **Robust Error Handling**: Distinct exceptions for Network, Auth, and API errors.

## Installation

This project is managed using `uv`. To install locally:

```bash
uv pip install -e .
```

## Quick Start

```python
from pajohns import PajohnsClient

# Initialize client (will persist session locally to 'session.json' by default)
client = PajohnsClient()

# Search for a store by zip code
stores = client.store.search_stores(zip_code="10001")
print(f"Found {len(stores)} stores!")

# Login (optional, required for ordering/history)
client.login("your_email@example.com", "your_password")
```

## Project Structure

- `src/pajohns/client.py`: Core client maintaining HTTP sessions and common headers.
- `src/pajohns/resources/`: Modules representing different API domains (Auth, Cart, Store, Catalog, etc.).
- `src/pajohns/types/`: Pydantic definitions for all request and response models.
