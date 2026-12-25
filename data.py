"""
Seed job listings (realistic Indian tech internships & junior roles)
with nested recursive skill trees and boolean hiring rules.
"""

from typing import Any, Dict, List

DEFAULT_PROFILE: Dict[str, Any] = {
    "name": "Smriti Singh",
    "headline": "Full Stack Engineer at Ashbourne Intelligence · B.Tech CSE (AI), SSIPMT Raipur",
    "location": "Raipur, Chhattisgarh, India",
    "linkedin_url": "https://www.linkedin.com/in/smriti-singh06",
    "skills": [
        "JavaScript", "HTML", "CSS", "Python", "C", "Java",
        "AI Prompt Engineering", "MySQL", "PHP",
        "Data Structures", "OOP", "Arduino", "IoT",
    ],
    "resume_summary": (
        "B.Tech CSE (AI) student at SSIPMT Raipur (2025-2029) and Full Stack Engineer "
        "at Ashbourne Intelligence. 3x Hackathon Winner building web apps with "
        "JavaScript, HTML, CSS, Python, MySQL, PHP, Java, C, and AI Prompt Engineering."
    ),
}

SEED_JOBS: List[Dict[str, Any]] = [
    {
        "id": 1,
        "title": "Junior Full Stack Developer",
        "company": "Zoho Labs",
        "location": "Chennai · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 8.0,
        "posted": "2d ago",
        "description": "Build responsive web portals using HTML, CSS, JavaScript, Python or PHP backends, and MySQL databases with strong problem-solving fundamentals.",
        "required_skills": ["JavaScript", "HTML", "CSS", "Python", "MySQL", "PHP"],
        "bonus_skills": ["Data Structures", "OOP", "REST APIs"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "JavaScript"},
                {"skill": "MySQL"},
                {"op": "OR", "rules": [{"skill": "Python"}, {"skill": "PHP"}]},
            ],
        },
        "skill_tree": {
            "name": "Junior Full Stack",
            "children": [
                {
                    "name": "Frontend Core",
                    "children": [{"name": "HTML"}, {"name": "CSS"}, {"name": "JavaScript"}],
                },
                {
                    "name": "Backend & Database",
                    "children": [{"name": "Python"}, {"name": "PHP"}, {"name": "MySQL"}],
                },
            ],
        },
    },
    {
        "id": 2,
        "title": "AI Prompt Engineering Intern",
        "company": "Sarvam AI Studio",
        "location": "Bengaluru · Hybrid",
        "type": "Internship",
        "salary_lpa": 6.5,
        "posted": "1d ago",
        "description": "Design structured prompts for LLMs, integrate AI workflows in Python and JavaScript, and evaluate output quality cleanly.",
        "required_skills": ["Python", "AI Prompt Engineering", "JavaScript", "JSON", "REST APIs"],
        "bonus_skills": ["LLMs", "HTML", "CSS"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "Python"},
                {"skill": "AI Prompt Engineering"},
                {"op": "OR", "rules": [{"skill": "REST APIs"}, {"skill": "JavaScript"}]},
            ],
        },
        "skill_tree": {
            "name": "AI Prompt Intern",
            "children": [
                {
                    "name": "AI Foundations",
                    "children": [{"name": "Python"}, {"name": "AI Prompt Engineering"}],
                },
                {
                    "name": "App Integration",
                    "children": [{"name": "JavaScript"}, {"name": "JSON"}, {"name": "REST APIs"}],
                },
            ],
        },
    },
    {
        "id": 3,
        "title": "Software Developer Trainee (Java & SQL)",
        "company": "TCS Digital",
        "location": "Pune · On-site",
        "type": "Full-Time",
        "salary_lpa": 7.0,
        "posted": "3d ago",
        "description": "Develop reliable enterprise modules in Java and C with strong Object-Oriented Programming, Data Structures, and MySQL queries.",
        "required_skills": ["Java", "C", "MySQL", "OOP", "Data Structures"],
        "bonus_skills": ["Algorithms", "Python", "DBMS"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "Java"},
                {"skill": "Data Structures"},
                {"skill": "MySQL"},
            ],
        },
        "skill_tree": {
            "name": "Software Trainee",
            "children": [
                {
                    "name": "Core Languages",
                    "children": [{"name": "Java"}, {"name": "C"}],
                },
                {
                    "name": "CS Fundamentals",
                    "children": [{"name": "Data Structures"}, {"name": "OOP"}, {"name": "MySQL"}],
                },
            ],
        },
    },
    {
        "id": 4,
        "title": "Frontend Web Developer Intern",
        "company": "Razorpay Campus",
        "location": "Remote · India",
        "type": "Internship",
        "salary_lpa": 8.5,
        "posted": "1d ago",
        "description": "Craft bright, accessible web interfaces with HTML, CSS, JavaScript, Git workflows, and clean UI/UX thinking.",
        "required_skills": ["HTML", "CSS", "JavaScript", "Git", "UI/UX"],
        "bonus_skills": ["TypeScript", "React", "Figma"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "HTML"},
                {"skill": "CSS"},
                {"skill": "JavaScript"},
            ],
        },
        "skill_tree": {
            "name": "Frontend Intern",
            "children": [
                {
                    "name": "UI Foundations",
                    "children": [{"name": "HTML"}, {"name": "CSS"}, {"name": "JavaScript"}],
                },
                {
                    "name": "Product & Tools",
                    "children": [{"name": "Git"}, {"name": "UI/UX"}],
                },
            ],
        },
    },
    {
        "id": 5,
        "title": "PHP & MySQL Backend Developer",
        "company": "InfoEdge Tech",
        "location": "Noida · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 6.0,
        "posted": "4d ago",
        "description": "Maintain dynamic forms, authentication systems, and MySQL database schemas using PHP, HTML, CSS, and JavaScript.",
        "required_skills": ["PHP", "MySQL", "HTML", "CSS", "JavaScript", "Linux"],
        "bonus_skills": ["REST APIs", "Git", "DBMS"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "PHP"},
                {"skill": "MySQL"},
                {"skill": "HTML"},
            ],
        },
        "skill_tree": {
            "name": "PHP Backend",
            "children": [
                {
                    "name": "Web Layer",
                    "children": [{"name": "HTML"}, {"name": "CSS"}, {"name": "JavaScript"}],
                },
                {
                    "name": "Server & Ops",
                    "children": [{"name": "PHP"}, {"name": "MySQL"}, {"name": "Linux"}],
                },
            ],
        },
    },
    {
        "id": 6,
        "title": "Python & Embedded IoT Intern",
        "company": "Bosch Rexroth India",
        "location": "Bengaluru · On-site",
        "type": "Internship",
        "salary_lpa": 6.8,
        "posted": "5d ago",
        "description": "Build sensor-driven prototypes with C, Python, Arduino, ESP32-CAM, and IoT web dashboards.",
        "required_skills": ["C", "Python", "Arduino", "IoT", "ESP32-CAM"],
        "bonus_skills": ["Raspberry Pi", "Robotics", "HTML"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "C"},
                {"skill": "Python"},
                {"op": "OR", "rules": [{"skill": "Arduino"}, {"skill": "IoT"}]},
            ],
        },
        "skill_tree": {
            "name": "Embedded IoT",
            "children": [
                {
                    "name": "Firmware Core",
                    "children": [{"name": "C"}, {"name": "Arduino"}, {"name": "ESP32-CAM"}],
                },
                {
                    "name": "Connectivity",
                    "children": [{"name": "Python"}, {"name": "IoT"}],
                },
            ],
        },
    },
    {
        "id": 7,
        "title": "Associate Software Engineer",
        "company": "Infosys Springboard",
        "location": "Hyderabad · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 7.2,
        "posted": "2d ago",
        "description": "Join product engineering teams working with Python, Java, MySQL, Data Structures, and Cloud Deployment pipelines.",
        "required_skills": ["Python", "Java", "MySQL", "Data Structures", "Cloud Deployment"],
        "bonus_skills": ["OOP", "AI Prompt Engineering", "Git"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"op": "OR", "rules": [{"skill": "Python"}, {"skill": "Java"}]},
                {"skill": "Data Structures"},
                {"skill": "MySQL"},
            ],
        },
        "skill_tree": {
            "name": "Associate SWE",
            "children": [
                {
                    "name": "Code & Logic",
                    "children": [{"name": "Python"}, {"name": "Java"}, {"name": "Data Structures"}],
                },
                {
                    "name": "Data & Cloud",
                    "children": [{"name": "MySQL"}, {"name": "Cloud Deployment"}],
                },
            ],
        },
    },
    {
        "id": 8,
        "title": "Junior Frontend & React Trainee",
        "company": "Swiggy Tech",
        "location": "Bengaluru · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 10.5,
        "posted": "1d ago",
        "description": "High-scale consumer web UIs using JavaScript, HTML, CSS, React, and TypeScript with strong performance focus.",
        "required_skills": ["JavaScript", "HTML", "CSS", "React", "TypeScript", "REST APIs"],
        "bonus_skills": ["Tailwind CSS", "Git", "UI/UX"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "JavaScript"},
                {"skill": "React"},
                {"skill": "TypeScript"},
            ],
        },
        "skill_tree": {
            "name": "React Trainee",
            "children": [
                {
                    "name": "Core Web",
                    "children": [{"name": "HTML"}, {"name": "CSS"}, {"name": "JavaScript"}],
                },
                {
                    "name": "Modern Stack",
                    "children": [{"name": "React"}, {"name": "TypeScript"}, {"name": "REST APIs"}],
                },
            ],
        },
    },
    {
        "id": 9,
        "title": "AI Applications Developer",
        "company": "Wipro AI Labs",
        "location": "India · Remote",
        "type": "Full-Time",
        "salary_lpa": 9.0,
        "posted": "6d ago",
        "description": "Ship AI-assisted web apps combining Python, LLMs, AI Prompt Engineering, SQL databases, and clean JavaScript UIs.",
        "required_skills": ["Python", "AI Prompt Engineering", "LLMs", "MySQL", "JavaScript"],
        "bonus_skills": ["AI Agents", "REST APIs", "Cloud Deployment"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "Python"},
                {"skill": "AI Prompt Engineering"},
                {"op": "OR", "rules": [{"skill": "LLMs"}, {"skill": "AI Agents"}]},
            ],
        },
        "skill_tree": {
            "name": "AI Apps Dev",
            "children": [
                {
                    "name": "LLM Layer",
                    "children": [{"name": "Python"}, {"name": "AI Prompt Engineering"}, {"name": "LLMs"}],
                },
                {
                    "name": "Full Stack",
                    "children": [{"name": "JavaScript"}, {"name": "MySQL"}],
                },
            ],
        },
    },
    {
        "id": 10,
        "title": "Graduate Systems Engineer (C & OOP)",
        "company": "Tech Mahindra",
        "location": "Nagpur · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 5.8,
        "posted": "3d ago",
        "description": "Solve algorithmic problems using C, Java, Data Structures, Algorithms, and Operating Systems concepts.",
        "required_skills": ["C", "Java", "Data Structures", "Algorithms", "Operating Systems"],
        "bonus_skills": ["OOP", "MySQL", "Linux"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "C"},
                {"skill": "Data Structures"},
                {"skill": "Algorithms"},
            ],
        },
        "skill_tree": {
            "name": "Systems Engineer",
            "children": [
                {
                    "name": "Programming",
                    "children": [{"name": "C"}, {"name": "Java"}],
                },
                {
                    "name": "Core CS",
                    "children": [{"name": "Data Structures"}, {"name": "Algorithms"}, {"name": "Operating Systems"}],
                },
            ],
        },
    },
    {
        "id": 11,
        "title": "Web Developer (HTML, CSS, PHP)",
        "company": "Raipur Digital Works",
        "location": "Raipur · On-site",
        "type": "Full-Time",
        "salary_lpa": 4.8,
        "posted": "Just now",
        "description": "Build fast business websites and admin dashboards locally using HTML, CSS, JavaScript, PHP, and MySQL.",
        "required_skills": ["HTML", "CSS", "JavaScript", "PHP", "MySQL"],
        "bonus_skills": ["UI/UX", "Communication", "Git"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "HTML"},
                {"skill": "CSS"},
                {"skill": "PHP"},
                {"skill": "MySQL"},
            ],
        },
        "skill_tree": {
            "name": "Local Web Dev",
            "children": [
                {
                    "name": "Design & UI",
                    "children": [{"name": "HTML"}, {"name": "CSS"}, {"name": "JavaScript"}],
                },
                {
                    "name": "Backend",
                    "children": [{"name": "PHP"}, {"name": "MySQL"}],
                },
            ],
        },
    },
    {
        "id": 12,
        "title": "Junior Data & SQL Analyst",
        "company": "Deloitte India",
        "location": "Mumbai · Hybrid",
        "type": "Full-Time",
        "salary_lpa": 8.2,
        "posted": "2d ago",
        "description": "Analyze business datasets with SQL, MySQL, Python, Excel, and clear storytelling to present insights to stakeholders.",
        "required_skills": ["SQL", "MySQL", "Python", "Excel", "Data Analysis"],
        "bonus_skills": ["Power BI", "Communication", "AI Prompt Engineering"],
        "hiring_rule": {
            "op": "AND",
            "rules": [
                {"skill": "Python"},
                {"op": "OR", "rules": [{"skill": "MySQL"}, {"skill": "SQL"}]},
                {"skill": "Data Analysis"},
            ],
        },
        "skill_tree": {
            "name": "Data Analyst",
            "children": [
                {
                    "name": "Querying",
                    "children": [{"name": "SQL"}, {"name": "MySQL"}, {"name": "Python"}],
                },
                {
                    "name": "Reporting",
                    "children": [{"name": "Excel"}, {"name": "Data Analysis"}],
                },
            ],
        },
    },
]
