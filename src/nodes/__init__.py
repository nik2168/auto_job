"""Workflow nodes: tailor resume, generate email, write outputs, send email, split JDs."""

from src.nodes.generate_email import generate_email
from src.nodes.send_email import send_email
from src.nodes.split_jds import clear_master_jd, delete_split_jd, split_master_jd_if_present
from src.nodes.tailor_resume import tailor_resume
from src.nodes.write_outputs import write_outputs

__all__ = [
    "tailor_resume",
    "generate_email",
    "write_outputs",
    "send_email",
    "clear_master_jd",
    "delete_split_jd",
    "split_master_jd_if_present",
]
