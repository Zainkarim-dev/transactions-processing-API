# Changelog

## Unreleased

- Add Pocket Ledger, a responsive React dashboard for the personal-finance
  sandbox, with account, simulated-deposit, transfer, and activity views.
- Serve the built frontend and API together through Docker Compose.
- Require database and signing secrets from environment configuration instead
  of providing unsafe application defaults.
- Add environment-based Docker Compose configuration and a checked-in example
  environment file.
- Add offline pytest coverage, Ruff checks, and GitHub Actions CI.
- Pin dependencies, audit the dependency lockfile, and use PyJWT for token
  handling.
- Centralize logging for Redis cache and rate-limit failures.
