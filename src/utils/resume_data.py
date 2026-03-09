"""
Stored resume content: single source of truth for the resume.
Only 'summary', 'achievements', and experience role names are refined for the job; rest stays the same.
"""

from typing import TypedDict


class ExperienceItem(TypedDict):
    company: str
    location: str
    role: str
    date: str
    bullets: list[str]


class ProjectItem(TypedDict):
    title: str
    link_text: str
    date: str
    bullets: list[str]


class ResumeContent(TypedDict, total=False):
    name: str
    contact: dict
    summary: str
    education: dict
    skills: list[tuple[str, str]]
    experience: list[ExperienceItem]
    achievements: list[str]
    projects: list[ProjectItem]


# Default stored resume content (from generate_resume.py). Update this or load from input/input_resume.json.
DEFAULT_RESUME_CONTENT: ResumeContent = {
    "name": "NIKHIL KOSHAL",
    "contact": {
        "github_handle": "nik2168",
        "email": "nikhilyadavhry@gmail.com",
        "linkedin_label": "Linkedin",
        "portfolio_label": "Portfolio",
        "mobile": "+91 8396810722",
    },
    "summary": (
        "Software Engineer with 2 years of experience building AI-powered products — from "
        "LLM-driven chatbots and recommendation engines to real-time analytics dashboards and "
        "cross-platform mobile apps. Led state-level government projects serving thousands of "
        "daily users, with a track record of hackathon wins and performance awards."
    ),
    "education": {
        "institution": "INDIRA GANDHI UNIVERSITY",
        "location": "Rewari, Haryana",
        "degree": "Masters In Computer Applications;  CGPA: 8.9/10",
        "date": "June, 2024-2026",
    },
    "skills": [
        ("Languages:", " JavaScript, TypeScript, Python, C++, Java"),
        ("Frontend:", " React Native, React.js, Next.js, Redux, HTML, CSS, Tailwind CSS"),
        ("Backend:", " Node.js, Express.js, FastAPI, RESTful APIs, WebSockets, MongoDB, PostgreSQL, Redis"),
        ("AI/ML:", " LangChain, LangGraph, RAG, Ollama, Hugging Face, TensorFlow.js, AI Agents"),
        ("DevOps & Tools:", " Docker, Git, GitHub Actions, CI/CD, Postman"),
    ],
    "experience": [
        {
            "company": "MindCres Technologies",
            "location": "hybrid, India",
            "role": "Software Engineer – AI/Full Stack",
            "date": "Jul 2025 – Present",
            "bullets": [
                "Led end-to-end projects, including a state-level public grievance system for Andhra Pradesh — building analytics dashboards, AI chatbots, and a performance-optimized backend handling thousands of grievances daily.",
                "Engineered LLM-powered backends using LangGraph, LangChain, FastAPI, RAG, and Ollama — delivering chatbots, sentiment analysis pipelines, and model training workflows serving thousands of production users.",
                "Optimized production backend performance on OLAP-heavy workloads through database indexing, fact tables, materialized views, and API response caching — while maintaining concurrent OLTP reliability and production CI/CD pipelines.",
                "Won 1st place (116 companies) in hackathon, securing a state Government contract for the public grievance platform.",
            ],
        },
        {
            "company": "Codespark Labs",
            "location": "Delhi, India",
            "role": "Jr. Software Development Engineer",
            "date": "Jan 2025 – May 2025",
            "bullets": [
                "Resolved complex circular dependency chains between tightly coupled business logic and UI layers, improving modularity.",
                "Improved frontend performance through memoization, lazy loading — resulting faster page load times and experience..",
            ],
        },
        {
            "company": "Brihat Infotech",
            "location": "remote, India",
            "role": "Full Stack Developer Intern",
            "date": "Aug 2024 – Nov 2024",
            "bullets": [
                "Designed real-time session service with secure payment flows and session state sync over WebSockets using MERN stack..",
            ],
        },
    ],
    "achievements": [
        "Genesis Award, MindCres Technologies (Feb 2026) — Recognized for outstanding performance and project delivery.",
        "1st Place, Inter-Company Hackathon (Dec 2025) — Won against 116 companies.",
    ],
    "projects": [
        {
            "title": "SMART HOME AUTOMATION ASSISTANT",
            "link_text": "Github",
            "date": "",
            "bullets": [
                "Built an IoT home automation system using ESP32, Node.js, React Native, MQTT, and WebSockets — with an NLP-based AI assistant to parse natural-language commands into real-time device control actions.",
            ],
        },
        {
            "title": "E-COMMERCE PLATFORM WITH AI-BASED RECOMMENDATION ENGINE",
            "link_text": "Github",
            "date": "",
            "bullets": [
                "Built a full-stack e-commerce ecosystem (React Native, Next.js, Node.js) with Google OAuth, Maps API, and a TensorFlow.js-powered recommendation engine personalizing suggestions based on 50+ behavioral signals.",
            ],
        },
    ],
}


def build_compare_content(
    old_content: dict,
    refined_content: dict | None,
) -> dict:
    """
    Build a diff of refined fields: summary, achievements, and experience role names.
    Each section is included only if something changed.
    """
    result: dict = {"summary": {}, "achievements": {}, "roles": []}
    if not refined_content:
        return result

    # Compare summary
    old_summary = old_content.get("summary", "")
    new_summary = refined_content.get("summary", "")
    if old_summary != new_summary:
        result["summary"] = {"old": old_summary, "new": new_summary}

    # Compare achievements
    old_achievements = old_content.get("achievements") or []
    new_achievements = refined_content.get("achievements") or []
    if old_achievements != new_achievements:
        result["achievements"] = {"old": old_achievements, "new": new_achievements}

    # Compare experience role names
    old_exp = old_content.get("experience") or []
    new_exp = refined_content.get("experience") or []
    for old_ent, new_ent in zip(old_exp, new_exp):
        old_role = old_ent.get("role", "")
        new_role = new_ent.get("role", "")
        if old_role != new_role:
            result["roles"].append({
                "company": old_ent.get("company", ""),
                "old_role": old_role,
                "new_role": new_role,
            })

    return result


def resume_content_to_raw_text(content: ResumeContent) -> str:
    """Build plain text summary from resume content (for email)."""
    parts = [content.get("name", "")]
    contact = content.get("contact", {})
    parts.append(f"Email: {contact.get('email', '')} | Mobile: {contact.get('mobile', '')}")
    summary = content.get("summary", "")
    if summary:
        parts.append(f"Summary: {summary}")
    edu = content.get("education", {})
    parts.append(f"Education: {edu.get('institution', '')} - {edu.get('degree', '')}")
    parts.append("Experience:")
    for exp in content.get("experience", []):
        parts.append(f"  {exp.get('role', '')} at {exp.get('company', '')}")
        for b in exp.get("bullets", []):
            parts.append(f"    - {b}")
    achievements = content.get("achievements") or []
    if achievements:
        parts.append("Achievements:")
        for a in achievements:
            parts.append(f"  - {a}")
    parts.append("Projects:")
    for proj in content.get("projects", []):
        parts.append(f"  {proj.get('title', '')}")
        for b in proj.get("bullets", []):
            parts.append(f"    - {b}")
    return "\n".join(parts)
