# Contributing

1. Create a virtual environment and install: `pip install -e ".[dev]"`.
2. Never commit `.env`, API keys, the `data/` folder, downloaded PDFs or databases.
3. Every change needs tests. Run `pytest -q` before opening a pull request; CI runs it on Python 3.11, 3.12 and 3.13.
4. Changing a prompt? Bump its `PROMPT_VERSION` constant and preserve the provenance of existing results.
5. Changing the database? Bump `SCHEMA_VERSION` in `storage/database.py` and add a migration test.
6. Adding a search source? Implement `name` and `search(query, limit)`, register it in `discovery/__init__.py`,
   respect the provider's terms of use and rate limits, and add offline tests with a mocked HTTP client.
7. Run the live tests (`pytest -m live`) before a release.
