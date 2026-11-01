.RECIPEPREFIX = >
.PHONY: check lint test test-live e2e
check: lint test
lint:
> cd backend && ruff check . && ruff format --check .
> cd frontend && npm run lint && npm run typecheck
test:
> cd backend && pytest -m "not live" -q
> cd frontend && npm run test -- --run
test-live:
> cd backend && pytest -m live -rs
e2e:
> cd frontend && npm run e2e
