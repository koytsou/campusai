# app/services/career/roles.py
from __future__ import annotations

from typing import Dict, List
from sqlalchemy.orm import Session

from app.models.program import Program
from app.models.department import Department
from app.models.user import User

# -------------------------
# CS roles
# -------------------------

CS_CAREER_ROLES: Dict[str, dict] = {
    "network_engineer": {
        "label": "Network Engineer",
        "description": "Ρόλος με έμφαση σε δίκτυα, υποδομές και διαχείριση συστημάτων.",
        "skills": {
            "networking_basics": 1.0,
            "tcp_ip": 0.95,
            "routing_switching": 0.9,
            "subnetting": 0.85,
            "network_security_basics": 0.8,
            "linux_basics": 0.6,
        },
        "match_terms": [
            "δίκτυα", "δικτυα", "network", "networking", "tcp", "ip",
            "routing", "switching", "subnet", "linux", "ασφάλεια_δικτύων",
            "security", "cybersecurity", "firewall", "δρομολόγηση",
        ],
    },
    "backend_developer": {
        "label": "Backend Developer",
        "description": "Ρόλος με έμφαση σε προγραμματισμό, APIs, βάσεις δεδομένων και λογική server.",
        "skills": {
            "programming_fundamentals": 1.0,
            "data_structures": 0.85,
            "databases_sql": 0.8,
            "apis_http": 0.8,
            "testing_basics": 0.6,
        },
        "match_terms": [
            "προγραμματισμός", "προγραμματισμοσ", "programming", "python", "java", "c", "c++",
            "δομές", "δομες", "δεδομένων", "δεδομενων", "data_structures",
            "λίστες", "λιστες", "πίνακες", "πινακες", "queues", "ουρές", "ουρες",
            "stacks", "στοίβες", "στοιβες", "hash", "δέντρα", "δεντρα",
            "api", "http", "backend", "sql", "βάσεις", "βασεις", "database",
        ],
    },
    "data_analyst": {
        "label": "Data Analyst",
        "description": "Ρόλος με έμφαση σε στατιστική, ανάλυση δεδομένων και οπτικοποίηση.",
        "skills": {
            "spreadsheets": 0.7,
            "statistics_basics": 1.0,
            "databases_sql": 0.75,
            "data_visualization": 0.85,
        },
        "match_terms": [
            "statistics", "στατιστική", "στατιστικη", "data", "δεδομένα", "δεδομενα",
            "analysis", "ανάλυση", "αναλυση", "visualization", "οπτικοποίηση",
            "οπτικοποιηση", "excel", "spreadsheets", "sql", "database",
        ],
    },
}

# -------------------------
# LAW roles
# -------------------------

LAW_CAREER_ROLES: Dict[str, dict] = {
    "lawyer": {
        "label": "Lawyer",
        "description": "Ρόλος με έμφαση σε νομική ανάλυση, επιχειρηματολογία και εφαρμογή δικαίου.",
        "skills": {
            "τι_είναι_το_δίκαιο": 1.0,
            "πηγές_του_δικαίου": 0.95,
            "κλάδοι_του_δικαίου": 0.90,
            "συνταγματικό_δίκαιο": 0.95,
            "αστικό_δίκαιο": 0.95,
            "ποινικό_δίκαιο": 0.95,
            "δικαστικό_σύστημα": 0.85,
        },
        "match_terms": [
            "δίκαιο", "δικαιο", "law", "lawyer", "νομική", "νομικη",
            "συνταγματικό", "συνταγματικο", "αστικό", "αστικο",
            "ποινικό", "ποινικο", "δικαστικό", "δικαστικο",
            "δικηγόρος", "δικηγορος",
        ],
    },
    "legal_consultant": {
        "label": "Legal Consultant",
        "description": "Ρόλος με έμφαση σε νομική συμβουλευτική και ερμηνεία δικαίου.",
        "skills": {
            "πηγές_του_δικαίου": 1.0,
            "κλάδοι_του_δικαίου": 0.85,
            "συνταγματικό_δίκαιο": 0.80,
            "αστικό_δίκαιο": 0.75,
            "δικαστικό_σύστημα": 0.70,
        },
        "match_terms": [
            "νομικός σύμβουλος", "νομικος συμβουλος", "legal consultant",
            "law", "δίκαιο", "δικαιο", "compliance", "σύμβουλος", "συμβουλος",
        ],
    },
    "compliance_officer": {
        "label": "Compliance Officer",
        "description": "Ρόλος με έμφαση σε κανονιστική συμμόρφωση και εφαρμογή νομικού πλαισίου.",
        "skills": {
            "πηγές_του_δικαίου": 0.90,
            "συνταγματικό_δίκαιο": 0.80,
            "δικαστικό_σύστημα": 0.75,
            "διάκριση_των_εξουσιών": 0.75,
        },
        "match_terms": [
            "compliance", "κανονιστική συμμόρφωση", "συμμόρφωση",
            "νομικό πλαίσιο", "νομικο πλαισιο", "δίκαιο", "δικαιο",
        ],
    },
}

# -------------------------
# PSY roles
# -------------------------

PSY_CAREER_ROLES: Dict[str, dict] = {
    "counseling_psychologist": {
        "label": "Counseling Psychologist",
        "description": "Ρόλος με έμφαση στη συμβουλευτική και ψυχολογική υποστήριξη.",
        "skills": {},
        "match_terms": ["psychology", "ψυχολογία", "ψυχολογια", "counseling", "therapy"],
    },
    "hr_specialist": {
        "label": "HR Specialist",
        "description": "Ρόλος με έμφαση στην κατανόηση ανθρώπινης συμπεριφοράς και οργανισμών.",
        "skills": {},
        "match_terms": ["hr", "human resources", "οργανωσιακή ψυχολογία", "συμπεριφορά"],
    },
}

DEPARTMENT_CAREER_ROLES: Dict[str, Dict[str, dict]] = {
    "CS": CS_CAREER_ROLES,
    "LAW": LAW_CAREER_ROLES,
    "PSY": PSY_CAREER_ROLES,
}

CAREER_ROLES: Dict[str, dict] = CS_CAREER_ROLES  # backward compatibility


ROLE_ALIASES: Dict[str, List[str]] = {
    "network_engineer": ["network engineer", "δικτυα", "δικτυων", "networks", "networking"],
    "backend_developer": ["backend", "backend developer", "server", "api", "programming"],
    "data_analyst": ["data analyst", "αναλυση δεδομενων", "analytics", "data"],

    "lawyer": ["lawyer", "δικηγόρος", "δικηγορος", "νομικός", "νομικος"],
    "legal_consultant": ["legal consultant", "νομικός σύμβουλος", "νομικος συμβουλος"],
    "compliance_officer": ["compliance officer", "compliance", "συμμόρφωση", "συμμορφωση"],

    "counseling_psychologist": ["psychologist", "counseling psychologist", "ψυχολόγος", "ψυχολογος"],
    "hr_specialist": ["hr", "human resources", "hr specialist"],
}


ROLE_SKILLS: Dict[str, List[str]] = {
    role_slug: list(meta.get("skills", {}).keys())
    for group in DEPARTMENT_CAREER_ROLES.values()
    for role_slug, meta in group.items()
}


def get_roles_for_user_department(db: Session, user: User) -> Dict[str, dict]:
    if not user.program_id:
        return {}

    program = db.query(Program).filter(Program.id == user.program_id).first()
    if not program or not program.department_id:
        return {}

    dept = db.query(Department).filter(Department.id == program.department_id).first()
    if not dept:
        return {}

    dept_code = (dept.code or "").strip().upper()
    return DEPARTMENT_CAREER_ROLES.get(dept_code, {})