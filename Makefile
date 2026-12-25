.DEFAULT_GOAL := help
export TEST_SQS_ENDPOINT ?= http://127.0.0.1:59325
COMPOSE := docker compose -f compose.test.yaml

.PHONY: help deps lint test clean image

help: ## List the commands
	@grep -E '^[a-z-]+:.*## ' $(MAKEFILE_LIST) | awk -F ':.*## ' '{printf "  %-8s %s\n", $$1, $$2}'

deps: ## Start a local SQS for the tests
	$(COMPOSE) up -d --wait

lint: ## Check style and types
	uv run ruff check .
	uv run ruff format --check .
	uv run mypy

test: deps ## Run every test
	uv run pytest

clean: ## Stop the test dependencies
	$(COMPOSE) down -v

image: ## Build the container image
	docker build -t authorizer:dev .
