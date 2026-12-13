.PHONY: ci lint test build requirements

requirements:
	@echo 'Updating requirements.txt'
	uv export --locked --no-default-groups --format requirements.txt --output-file requirements.txt

ci:
	uv sync --locked --all-groups
	uv run --locked prek run --fail-fast --show-diff-on-failure --no-progress
	uv build
	git diff --exit-code

lint:
	uv run --locked prek run --all-files

test:
	uv run --locked pytest

build:
	uv build
