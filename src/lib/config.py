import logging
import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

_ROOT = Path(__file__).resolve().parent.parent.parent
load_dotenv(_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    base_dir: Path = _ROOT
    # LLM
    ollama_base_url: str = field(default_factory=lambda: os.getenv("OLLAMA_BASE_URL", "http://localhost:11434"))
    ollama_model: str = field(default_factory=lambda: os.getenv("OLLAMA_MODEL", "gpt-oss:120b-cloud"))
    ollama_temperature: float = field(default_factory=lambda: float(os.getenv("OLLAMA_TEMPERATURE", "0.3")))
    # Paths
    input_dir: Path = field(default_factory=lambda: _ROOT / os.getenv("INPUT_DIR", "input"))
    output_dir: Path = field(default_factory=lambda: _ROOT / os.getenv("OUTPUT_DIR", "output"))
    fonts_dir: Path = field(default_factory=lambda: _ROOT / os.getenv("FONTS_DIR", "src/lib"))
    # Files
    job_description_filename: str = field(default_factory=lambda: os.getenv("JOB_DESCRIPTION_FILENAME", "job_description.txt"))
    resume_content_filename: str = field(default_factory=lambda: os.getenv("RESUME_CONTENT_FILENAME", "input_resume.json"))
    resume_pdf_path: str = field(default_factory=lambda: os.getenv("RESUME_PDF_PATH", "input/resume.pdf"))
    # Resume rules
    max_bullet_1line: int = field(default_factory=lambda: int(os.getenv("MAX_BULLET_CHARS_1LINE", "120")))
    max_bullet_2line: int = field(default_factory=lambda: int(os.getenv("MAX_BULLET_CHARS_2LINE", "240")))
    # SMTP (for send_email node; leave empty to skip sending)
    smtp_host: str = field(default_factory=lambda: os.getenv("SMTP_HOST", ""))
    smtp_port: int = field(default_factory=lambda: int(os.getenv("SMTP_PORT", "587")))
    smtp_use_tls: bool = field(default_factory=lambda: os.getenv("SMTP_USE_TLS", "true").lower() == "true")
    smtp_user: str = field(default_factory=lambda: os.getenv("SMTP_USER", ""))
    smtp_password: str = field(default_factory=lambda: os.getenv("SMTP_PASSWORD", ""))
    from_email: str = field(default_factory=lambda: os.getenv("FROM_EMAIL", ""))


settings = Settings()


def get_llm():
    from langchain_ollama import ChatOllama
    return ChatOllama(base_url=settings.ollama_base_url, model=settings.ollama_model, temperature=settings.ollama_temperature)


# ANSI color codes for terminal output
_GREEN = "\033[32m"
_RED = "\033[31m"
_YELLOW = "\033[33m"
_RESET = "\033[0m"


class ColoredFormatter(logging.Formatter):
    """Format log records with green for INFO/DEBUG (success) and red for ERROR/CRITICAL."""

    def format(self, record: logging.LogRecord) -> str:
        if record.levelno >= logging.ERROR:
            record.levelname = f"{_RED}{record.levelname}{_RESET}"
            record.msg = f"{_RED}{record.getMessage()}{_RESET}"
            record.args = ()
        elif record.levelno >= logging.WARNING:
            record.levelname = f"{_YELLOW}{record.levelname}{_RESET}"
            record.msg = f"{_YELLOW}{record.getMessage()}{_RESET}"
            record.args = ()
        else:
            # DEBUG, INFO
            record.levelname = f"{_GREEN}{record.levelname}{_RESET}"
            record.msg = f"{_GREEN}{record.getMessage()}{_RESET}"
            record.args = ()
        return super().format(record)


def setup_logging(level: str = "INFO"):
    log_level = getattr(logging, level.upper(), logging.INFO)
    logging.basicConfig(level=log_level)
    root = logging.getLogger()
    root.setLevel(log_level)
    # Replace default handler with colored formatter
    for h in root.handlers[:]:
        root.removeHandler(h)
    handler = logging.StreamHandler()
    handler.setLevel(log_level)
    handler.setFormatter(
        ColoredFormatter(
            "%(asctime)s | %(levelname)s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )
    root.addHandler(handler)
    for name in ("httpx", "httpcore", "langchain"):
        logging.getLogger(name).setLevel(logging.WARNING)
