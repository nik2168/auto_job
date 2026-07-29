# Auto Resume

Resume refinement and cover email generation using LangGraph. The workflow splits a batch job-description file into individual roles via local LLM, then generates a tailored cover email for each role.

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** (recommended) or pip for dependency management
- **Ollama** running locally with a model (e.g. `qwen3.5:4b`) for the LLM steps

## Setup

1. **Clone and enter the project**
   ```bash
   cd auto_resume
   ```

2. **Install dependencies with uv**
   ```bash
   uv sync
   ```
   Or with pip:
   ```bash
   pip install -e .
   ```

3. **Configure environment**
   ```bash
   cp .env.example .env
   ```
   Edit `.env` to configure LLM settings, paths, and PDF rules. See `.env.example` for all options.

4. **Prepare input**
   - Paste a batch of job listings into **`input/jd.txt`** (master file). On each run, Ollama splits this into **`input/jd_<slug>.txt`** files automatically.
   - Or skip the master file and place pre-split **`input/jd_*.txt`** files directly.
   - Put your resume data in **`input/input_resume.json`** (required).
   - Attach **`input/resume.pdf`** for email sending (see `RESUME_PDF_PATH` in `.env`).

## Run

**Using Make (recommended):**
```bash
make run              # generate emails for each jd_*.txt
make run-email-check  # review each email, then choose send/reject
make run-email        # generate and auto-send emails

# Dynamic resume mode: tailor the resume to each JD (skills order, role titles,
# top bullets) and attach a per-JD generated PDF instead of the static resume.pdf
make run-dynamic              # tailor + generate, no sending
make run-dynamic-email-check  # tailor, review each email + PDF, then send/reject
make run-dynamic-email        # tailor and auto-send with tailored PDF attached
```

Or with uv directly:
```bash
uv run python -m src.graph
uv run python -m src.graph email-check
uv run python -m src.graph dynamic email-check
```

**Other Make targets:** `make sync` (install deps), `make clean` (remove cache), `make help` (list targets).

Results are written under **`output/<role_slug>_N/`** per job:
- **`email.json`** — generated cover email content
- **`email.txt`** — human-readable email text
- **`tailored_resume.json`** + **`<Name>_Resume.pdf`** — JD-tailored resume (dynamic mode only)

## Project structure

```
auto_resume/
├── .env                    # all config (git-ignored)
├── .env.example            # template
├── input/                  # jd.txt (batch) or jd_*.txt + input_resume.json + resume.pdf
├── output/                 # per-job email.json, email.txt
└── src/
    ├── graph.py            # LangGraph definition + entry point
    ├── states.py           # WorkflowState TypedDict
    ├── lib/
    │   ├── config.py       # Settings dataclass, get_llm(), setup_logging()
    │   └── *.ttf           # TTF fonts (EBGaramond)
    └── nodes/
        ├── split_jds.py    # LLM split of input/jd.txt -> jd_*.txt
        ├── tailor_resume.py  # LLM tailors resume to JD (dynamic mode)
        ├── generate_email.py
        ├── write_outputs.py
        └── send_email.py
```
