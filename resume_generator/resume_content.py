"""
Resume content data for standalone PDF generation.
Contains the resume data dict and ResumeContent TypedDict.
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
