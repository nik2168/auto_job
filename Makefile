.PHONY: run install sync clean help

# Default: run the workflow
run:
	uv run python -m src.graph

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
	@echo "  make run     - Run the workflow (uv run python -m src.graph)"
	@echo "  make sync    - Install/sync dependencies (uv sync)"
	@echo "  make install - Alias for make sync"
	@echo "  make clean   - Remove __pycache__ and .ruff_cache"
	@echo "  make help    - Show this help"
