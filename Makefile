.PHONY: run run-email run-email-check json install sync clean help

# Default: run the workflow (no sending)
run:
	uv run python -m src.graph

# Run workflow and send the generated email to addresses extracted from job description
run-email:
	uv run python -m src.graph email

# Run workflow, then review each email in terminal (subject, body, resume path) and choose 1=Send or 2=Reject
run-email-check:
	uv run python -m src.graph email-check

# Extract input/input_resume.json from input/resume.pdf (dynamic sections)
json:
	uv run python -m resume_generator.extract_json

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
	@echo "  make run             - Run the workflow (uv run python -m src.graph)"
	@echo "  make run-email       - Run workflow and send email to addresses in job description"
	@echo "  make run-email-check - Run workflow, review each email in terminal, then choose 1=Send or 2=Reject"
	@echo "  make json            - Extract input/input_resume.json from input/resume.pdf"
	@echo "  make sync            - Install/sync dependencies (uv sync)"
	@echo "  make install         - Alias for make sync"
	@echo "  make clean           - Remove __pycache__ and .ruff_cache"
	@echo "  make help            - Show this help"
