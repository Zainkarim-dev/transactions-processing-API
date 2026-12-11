# Contributing

## Development setup

Use Python 3.11. To run the API locally, copy `.env.example` to `.env`, set a
local database password and a random `SECRET_KEY` of at least 32 characters,
then start PostgreSQL and Redis. Never use production credentials in a local
environment or commit `.env`.

The unit tests do not require either service:

```bash
python -m pip install -r req-dev.txt
ruff check app scripts tests
pytest
```

Frontend checks run from `frontend/`:

```bash
npm ci
npm run lint
npm run build
```

## Changes and pull requests

- Keep changes focused and include tests for changed behavior.
- Run the lint and test commands above before opening a pull request.
- Keep the dashboard aligned with the API schemas and preserve the sandbox-only
  messaging; this project must not be presented as a real banking service.
- Update `req.txt` and `requirements-lock.txt` together when changing runtime
  dependencies.
- Describe any database or environment configuration changes in the pull
  request.
