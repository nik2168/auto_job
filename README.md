# Auto Resume

Resume refinement and cover email generation using LangGraph. The workflow loads your resume content and job description, refines experience and projects for the role, then produces a tailored resume PDF and email.

## Prerequisites

- **Python 3.11+**
- **[uv](https://docs.astral.sh/uv/)** (recommended) or pip for dependency management
- **Ollama** running locally with a model (e.g. `gpt-oss:120b-cloud`) for the LLM steps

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
   - Put the job description in **`input/job_description.txt`** (required).
   - Optionally put your resume data in **`input/input_resume.json`**.
     Use **`input/resume_content.example.json`** as a template (copy to `input_resume.json`); if `input_resume.json` is missing, the app uses built-in default content.

## Run

**Using Make (recommended):**
```bash
make run
```

Or with uv directly:
```bash
uv run python -m src.graph
```

**Other Make targets:** `make sync` (install deps), `make clean` (remove cache), `make help` (list targets).

Results are written to **`output/`**:
- **`output_resume.pdf`** — PDF from job-tailored (refined) resume content
- **`email.json`** — generated cover email content
- **`compare.json`** — old vs new content for changed sections only (experience and projects)

## Project structure

```
auto_resume/
├── .env                    # all config (git-ignored)
├── .env.example            # template
├── input/                  # job_description.txt + optional input_resume.json
├── output/                 # output_resume.pdf, email.json, compare.json
└── src/
    ├── graph.py            # LangGraph definition + entry point
    ├── states.py           # WorkflowState TypedDict
    ├── lib/
    │   ├── config.py       # Settings dataclass, get_llm(), setup_logging()
    │   └── *.ttf           # TTF fonts (EBGaramond)
    ├── utils/
    │   ├── resume_builder.py  # PDF generation
    │   └── resume_data.py     # TypedDicts, defaults, helpers
    └── nodes/
        ├── load_inputs.py
        ├── load_resume_content.py
        ├── refine_resume.py
        ├── generate_email.py
        └── write_outputs.py
```
