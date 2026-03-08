.PHONY: run run-email install sync clean help

# Default: run the workflow (no sending)
run:
	uv run python -m src.graph

# Run workflow and send the generated email to addresses extracted from job description
run-email:
	uv run python -m src.graph email

# Install/sync dependencies
install sync:
	uv sync

# Remove cache and build artifacts
clean:
	rm -rf .ruff_cache
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true

# Show help
help:
	@echo "Auto Resume - Make targets:"
	@echo "  make run        - Run the workflow (uv run python -m src.graph)"
	@echo "  make run-email  - Run workflow and send email to addresses in job description"
	@echo "  make sync       - Install/sync dependencies (uv sync)"
	@echo "  make install    - Alias for make sync"
	@echo "  make clean      - Remove __pycache__ and .ruff_cache"
	@echo "  make help       - Show this help"
