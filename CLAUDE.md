# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Commands

```bash
make run              # run workflow, generate emails only (uv run python -m src.graph)
make run-email        # generate AND auto-send to addresses found in each JD
make run-email-check  # generate, then review each email in terminal and choose 1=Send / 2=Reject

# Dynamic resume mode: LLM tailors the resume per JD and a per-JD PDF is built + attached
make run-dynamic             # tailor + generate emails, no sending
make run-dynamic-email       # tailor + auto-send with the tailored PDF attached
make run-dynamic-email-check # tailor + terminal review (shows tailored PDF path), 1=Send / 2=Reject

make sync             # uv sync (install/update deps)
make clean            # remove __pycache__ and .ruff_cache

# Standalone resume PDF (NOT part of the workflow):
uv run python -m resume_generator.generator   # -> resume_generator/output_resume.pdf
```

CLI dispatch is positional argv in `src/graph.py`: `email` sets the send flag, `email-check` enables review mode, `dynamic` enables dynamic-resume tailoring (composes with the other two); no args = generate only.

There is no test suite and no configured linter (the Makefile only clears a `.ruff_cache`).

## Prerequisites
- Python 3.11+, [uv](https://docs.astral.sh/uv/).
- A running **Ollama** server with the configured model (default `OLLAMA_MODEL`, e.g. `qwen3.5:4b`). Both LLM steps degrade gracefully if Ollama/JSON parsing fails, so a missing server won't crash the run — it silently falls back (static email template; no JD split).

## Architecture

Two concerns live in this repo:

1. **`src/` — the LangGraph email workflow** (the main program).
2. **`resume_generator/` — a standalone reportlab PDF builder.** In the default modes it is NOT imported by the workflow, which attaches a *pre-existing* PDF (`RESUME_PDF_PATH`, default `input/resume.pdf`). The one bridge is **dynamic mode**: `write_outputs.py` lazily imports `build_resume_pdf` to render the tailored per-JD PDF. They also share font files in `src/lib/`.

### Workflow control flow
`run_workflow()` in `src/graph.py` is the orchestrator; the compiled graph is 4 nodes run once per JD file:

```
split_master_jd_if_present()  (LLM splits input/jd.txt -> input/jd_*.txt)
        |
   glob input/jd_*.txt, then per file invoke the graph:
        |
   tailor_resume -> generate_email -> write_outputs -> (send_email if send flag) -> END
```

- `src/states.py` `WorkflowState` (a `total=False` TypedDict) is the contract passed between nodes. Each node returns a partial dict that LangGraph merges in.
- **JD lifecycle is stateful and file-based:** the master `input/jd.txt` is split into `input/jd_<slug>.txt` and is *never processed directly*. A split file is **deleted** after its email is successfully sent (`delete_split_jd`), and the master `jd.txt` is **cleared** once all splits are sent (`clear_master_jd`). So re-running is idempotent-ish: already-sent jobs disappear. Editing/removing `input/jd_*.txt` files directly affects what gets processed.
- `email-check` mode never auto-sends inside the graph; it runs generate+write, then `_review_and_maybe_send` prompts in the terminal and calls the `send_email` node directly on approval.
- **Dynamic resume mode** (`dynamic` argv): `tailor_resume` LLM-patches the resume per JD (skills reorder/trim/adjacent-adds, all experience role titles re-framed toward the JD's target role, top-role bullets reordered/reworded), `write_outputs` renders `tailored_resume.json` + `<Name>_Resume.pdf` into the output dir, and `send_email` attaches that PDF instead of `RESUME_PDF_PATH`. `tailor_resume` is a no-op when the flag is off; every failure (LLM, validation, one-page overflow) falls back to the original content/static PDF.

### Nodes (`src/nodes/`)
- `split_jds.py` — LLM extracts a `jobs[]` array from the batch file and re-renders each as standardized emoji-formatted JD text (`_format_jd_text`). Slugs are deduped.
- `tailor_resume.py` — dynamic mode only. LLM returns a **constrained patch** (`target_job_title`, `experience_role_titles`, `skills`, `top_experience_bullets`), never the full resume JSON; `_apply_patch` validates each field against the original (skills rows capped at ~105 chars/one PDF line, bullet count/length limits, markdown `[label](url)` links must survive) and keeps the original piece on any mismatch.
- `generate_email.py` — LLM-first email generation (`_generate_email_via_llm`) with a static template fallback (`_build_email`) and a hardcoded last-resort `_FALLBACK_EMAIL`. `_extract_job_info` regex-parses title/company (also used by `graph.py` to name output dirs). Contact links are appended post-hoc by `_append_contact_links`.
- `send_email.py` — recipients are **regex-scraped from the JD text itself** (`_extract_emails`), not configured. Sends one SMTP message: first address in `To`, the rest `Bcc`. Skips silently if `SMTP_HOST`/`FROM_EMAIL` are unset.
- `write_outputs.py` — writes `email.json` + human-readable `email.txt` into the per-job output dir; in dynamic mode also `tailored_resume.json` + the tailored PDF (falls back to no PDF on `ResumeOverflowError`).

### Config (`src/lib/config.py`)
- All configuration is environment-driven: `.env` is loaded at import, parsed into a single frozen `Settings` dataclass, exposed as the module-level `settings` singleton. Import and read `settings`; do not re-read `os.getenv` elsewhere.
- `get_llm()` is the single chokepoint constructing the `ChatOllama` client — route all LLM calls through it.
- `setup_logging()` installs a `ColoredFormatter` (green INFO / yellow WARN / red ERROR) and is called only from the `__main__` blocks.

### Inputs / outputs
- Inputs in `input/`: `jd.txt` (batch, optional) or pre-split `jd_*.txt`, plus `input_resume.json` (required resume data) and `resume.pdf` (attachment).
- Outputs in `output/<role_slug>_<N>/` — N auto-increments to avoid clobbering (`_next_output_dir`). Dynamic mode adds `tailored_resume.json` and `<Name>_Resume.pdf` per job.

## Conventions
- Run as modules from the project root (`python -m src.graph`, `python -m resume_generator.generator`) — imports are absolute (`from src...`) and paths resolve relative to repo root via `Settings.base_dir`.
- LLM helpers must tolerate failure: every LLM call is wrapped to fall back rather than raise, and JSON responses are run through a fence-stripper before `json.loads`. Preserve this pattern when adding LLM steps.
