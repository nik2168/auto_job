"""
Stored resume content: single source of truth for the resume.
Only 'experience' and 'projects' are refined for the job; rest stay the same.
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
    education: dict
    skills: list[tuple[str, str]]
    experience: list[ExperienceItem]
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
    "education": {
        "institution": "INDIRA GANDHI UNIVERSITY",
        "location": "Rewari, Haryana",
        "degree": "Masters In Computer Applications;  CGPA: 8.9",
        "date": "June, 2024-2026",
        "courses": "Software Engineering, Data Structures and Algorithms, Computer Networking, Software Development, Object-Oriented Programming, Database Management System, Operating System, Machine Learning, AI",
    },
    "skills": [
        ("Languages:", " JavaScript, TypeScript, Python, C++, C, Java"),
        ("Frontend:", " React Native, React.js, Next.js, Redux, Streamlit, HTML, CSS"),
        ("Backend:", " Node.js, Express.js, Fast API, RESTful APIs, WebSockets"),
        ("Technical Skills:", " Frontend Development, Backend Development, Web Optimization, Microservices"),
        ("AI/ML (basics):", " LangChain, Langgraph, Clustering, Hugging Face, AI agents, RAG"),
        ("DevOps & Tools:", " Docker, Git, Postman"),
    ],
    "experience": [
        {
            "company": "MindCres Technologies",
            "location": "hybrid, India",
            "role": "Jr. Software Engineer - Full Stack",
            "date": "Jul 2025 – current",
            "bullets": [
                "Developing and maintaining cross-platform mobile applications using React Native for both iOS and Android.",
                "Built a LangGraph-based FastAPI backend for review sentimental analysis using RAG & LangChain.",
            ],
        },
        {
            "company": "Codespark Labs",
            "location": "Delhi, India",
            "role": "Software Development Engineer - Full Stack",
            "date": "Jan 2025 – May2025",
            "bullets": [
                "Eliminated complex circular dependencies caused by tightly coupled business and UI login, leading to better modularity.",
                "Worked on smooth UI animation using Framer Motion, along with lazy load & functions memorization to improve loading time.",
            ],
        },
        {
            "company": "Brihat Infotech",
            "location": "remote, India",
            "role": "Full Stack Developer Intern",
            "date": "Aug 2024 – Nov 2024",
            "bullets": [
                "Designed a live session management service between mentors and clients using websockets & MERN stack.",
                "Integrated secure payment flows and session state sync over sockets, ensuring reliability during transactions and preventing unauthorized access using webhooks.",
            ],
        },
    ],
    "projects": [
        {
            "title": "E-COMMERCE PLATFORM WITH AI-BASED RECOMMENDATION ENGINE",
            "link_text": "Github",
            "date": "June 2025",
            "bullets": [
                "Built a full-stack e-commerce ecosystem including a React Native mobile app, web dashboard, and Node.js backend integrated with Google OAuth and Maps APIs.",
                "Engineered an AI-driven recommendation system using TensorFlow.js and cosine similarity to personalize product suggestions based on 50+ behavioral and contextual data points.",
                "Enhanced user engagement with a natural-language AI assistant for order placement and support.",
            ],
        },
        {
            "title": "GRIEVANCE ANALYSIS SYSTEM",
            "link_text": "Github",
            "date": "May 2025",
            "bullets": [
                "Built a LangGraph, LangChain based sentiment analysis system for user's grievances.",
                "Implemented Rag for better LLM utilization for token efficiency, and to find similar embedded documents using cosine-similarities.",
            ],
        },
    ],
}


def build_compare_content(
    old_content: dict,
    refined_content: dict | None,
) -> dict:
    """
    Build a diff of only changed sections (experience and projects) between
    old and refined resume content. Each entry is included only if at least
    one bullet differs. Returns dict with keys 'experience' and 'projects'.
    """
    result: dict = {"experience": [], "projects": []}
    if not refined_content:
        return result

    old_exp = old_content.get("experience") or []
    new_exp = refined_content.get("experience") or []
    for i, (old_ent, new_ent) in enumerate(zip(old_exp, new_exp)):
        old_bullets = old_ent.get("bullets") or []
        new_bullets = new_ent.get("bullets") or []
        if old_bullets != new_bullets:
            result["experience"].append({
                "company": old_ent.get("company", ""),
                "role": old_ent.get("role", ""),
                "date": old_ent.get("date", ""),
                "old_bullets": old_bullets,
                "new_bullets": new_bullets,
            })

    old_proj = old_content.get("projects") or []
    new_proj = refined_content.get("projects") or []
    for old_ent, new_ent in zip(old_proj, new_proj):
        old_bullets = old_ent.get("bullets") or []
        new_bullets = new_ent.get("bullets") or []
        if old_bullets != new_bullets:
            result["projects"].append({
                "title": old_ent.get("title", ""),
                "date": old_ent.get("date", ""),
                "old_bullets": old_bullets,
                "new_bullets": new_bullets,
            })

    return result


def resume_content_to_raw_text(content: ResumeContent) -> str:
    """Build plain text summary from resume content (for email)."""
    parts = [content.get("name", "")]
    contact = content.get("contact", {})
    parts.append(f"Email: {contact.get('email', '')} | Mobile: {contact.get('mobile', '')}")
    edu = content.get("education", {})
    parts.append(f"Education: {edu.get('institution', '')} - {edu.get('degree', '')}")
    parts.append("Experience:")
    for exp in content.get("experience", []):
        parts.append(f"  {exp.get('role', '')} at {exp.get('company', '')}")
        for b in exp.get("bullets", []):
            parts.append(f"    - {b}")
    parts.append("Projects:")
    for proj in content.get("projects", []):
        parts.append(f"  {proj.get('title', '')}")
        for b in proj.get("bullets", []):
            parts.append(f"    - {b}")
    return "\n".join(parts)
