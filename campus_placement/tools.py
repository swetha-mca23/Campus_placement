"""Agent tools for the Campus Placement Assistance Agent.

Implements the two required tools:
1. answer_query_tool: Answers general questions about jobs, companies,
   eligibility criteria, interviews, applications, and placement preparation.
2. user_query_tool: Answers personalized, student-specific queries using the
   student's profile, eligibility, applications, and interview schedule.
"""

from __future__ import annotations

import datetime as dt
import re
from typing import Any

import db


def _extract_company_name(query: str, db_path: str | None = None) -> str | None:
    """Find a company name mentioned in the query using the database companies list."""
    q_lower = query.lower()
    companies = db.list_companies_with_roles(db_path)
    seen: list[str] = []
    for row in companies:
        name = row["company_name"]
        if name not in seen:
            seen.append(name)
    # Match longer names first to avoid partial collisions
    for name in sorted(seen, key=len, reverse=True):
        if re.search(rf"\b{re.escape(name.lower())}\b", q_lower):
            return name
    return None


def _evaluate_student_for_role(
    student: dict[str, Any],
    role_rules: list[dict[str, Any]],
) -> tuple[bool, list[str]]:
    """Evaluate whether a student is eligible for a role given its criteria rows.

    Returns (is_eligible, failure_reasons).
    """
    if not role_rules:
        return True, []

    dept = student["department"]
    cgpa = float(student["cgpa"])
    backlogs = int(student["backlogs"])

    dept_rules = [
        r for r in role_rules if r["eligible_department"].strip().lower() == dept.strip().lower()
    ]
    if not dept_rules:
        allowed_depts = ", ".join(sorted({r["eligible_department"] for r in role_rules}))
        return False, [f"your department ({dept}) is not in the eligible departments ({allowed_depts})"]

    reasons: list[str] = []
    for rule in dept_rules:
        rule_reasons: list[str] = []
        min_cgpa = float(rule["min_cgpa"])
        max_backlogs = int(rule["max_backlogs"])
        if cgpa < min_cgpa:
            rule_reasons.append(f"your CGPA ({cgpa}) is below the minimum required CGPA ({min_cgpa})")
        if backlogs > max_backlogs:
            rule_reasons.append(
                f"your backlogs ({backlogs}) exceed the maximum allowed ({max_backlogs})"
            )
        if not rule_reasons:
            return True, []
        reasons.extend(rule_reasons)

    # Deduplicate while preserving order
    unique_reasons = list(dict.fromkeys(reasons))
    return False, unique_reasons


def _group_rules_by_role(rules: list[dict[str, Any]]) -> dict[int, list[dict[str, Any]]]:
    """Group eligibility rule rows by role_id."""
    grouped: dict[int, list[dict[str, Any]]] = {}
    for row in rules:
        grouped.setdefault(row["role_id"], []).append(row)
    return grouped


def _placement_prep_guidance(round_name: str | None = None, company_name: str | None = None) -> str:
    """Return structured placement preparation guidance."""
    header = "Placement Preparation Guide"
    if company_name and round_name:
        header = f"Preparation Guide for {company_name} ({round_name})"
    elif company_name:
        header = f"Preparation Guide for {company_name}"
    elif round_name:
        header = f"Preparation Guide ({round_name})"

    if round_name and "hr" in round_name.lower():
        return (
            f"{header}:\n"
            "- Prepare a crisp 60-second self-introduction covering academics, projects, and strengths.\n"
            "- Review STAR-method stories (Situation, Task, Action, Result) for teamwork and problem-solving.\n"
            "- Research the company's core services, recent news, and role expectations.\n"
            "- Be ready for standard questions: strengths/weaknesses, relocation, and why this company."
        )

    if round_name and "technical" in round_name.lower():
        return (
            f"{header}:\n"
            "- Revise core CS fundamentals: Data Structures, Algorithms, OOPs, DBMS/SQL, and OS/CN basics.\n"
            "- Practice medium-level coding problems (arrays, strings, trees, hashing, recursion).\n"
            "- Be ready to explain your resume projects in depth: architecture, trade-offs, and your exact contribution.\n"
            "- Review SQL joins, normalization, and writing clean queries."
        )

    return (
        f"{header}:\n"
        "1. Aptitude & Coding: Practice quantitative aptitude, logical reasoning, and DSA fundamentals.\n"
        "2. Core Subjects: Brush up on OOPs, DBMS/SQL, Operating Systems, and Computer Networks.\n"
        "3. Projects & Resume: Prepare clear explanations of your projects, tech stack, and challenges solved.\n"
        "4. HR Readiness: Practice your introduction, behavioral STAR examples, and company research."
    )


def answer_query_tool(query: str, db_path: str | None = None) -> str:
    """Answer general user questions about jobs, companies, eligibility, interviews, and applications."""
    q = query.strip()
    if not q:
        return "Please provide a question about companies, job roles, eligibility criteria, interviews, or placement preparation."

    q_lower = q.lower()
    company_name = _extract_company_name(q, db_path)

    # 1. Placement preparation queries
    if any(kw in q_lower for kw in ("prepare", "preparation", "prep", "tips", "how to crack", "study")):
        round_hint = "HR Round" if "hr" in q_lower else ("Technical Round" if "technical" in q_lower else None)
        return _placement_prep_guidance(round_name=round_hint, company_name=company_name)

    # 2. Specific company queries (minimum CGPA, backlogs, departments, role, package, location, website)
    if company_name:
        rows = db.get_company_details(company_name, db_path)
        if not rows:
            return f"No details found for {company_name}."

        first = rows[0]
        role_title = first.get("job_title") or "N/A"
        package = first.get("package_lpa")
        location = first.get("location") or "N/A"
        website = first.get("website") or "N/A"
        job_desc = first.get("job_description") or "N/A"

        cgpas = sorted({r["min_cgpa"] for r in rows if r.get("min_cgpa") is not None})
        backlogs = sorted({r["max_backlogs"] for r in rows if r.get("max_backlogs") is not None})
        depts = sorted({r["eligible_department"] for r in rows if r.get("eligible_department")})

        if "cgpa" in q_lower or "minimum" in q_lower or "cutoff" in q_lower:
            cgpa_str = ", ".join(str(c) for c in cgpas) if cgpas else "Not specified"
            dept_str = ", ".join(depts) if depts else "Not specified"
            backlog_str = ", ".join(str(b) for b in backlogs) if backlogs else "Not specified"
            return (
                f"The minimum CGPA required for {first['company_name']} ({role_title}) is {cgpa_str}.\n"
                f"Eligible departments: {dept_str} | Max allowed backlogs: {backlog_str}."
            )

        if any(kw in q_lower for kw in ("eligible", "eligibility", "criteria", "backlog", "department", "branch")):
            cgpa_str = ", ".join(str(c) for c in cgpas) if cgpas else "Not specified"
            dept_str = ", ".join(depts) if depts else "Not specified"
            backlog_str = ", ".join(str(b) for b in backlogs) if backlogs else "Not specified"
            return (
                f"Eligibility criteria for {first['company_name']} - {role_title}:\n"
                f"- Minimum CGPA: {cgpa_str}\n"
                f"- Eligible Departments: {dept_str}\n"
                f"- Max Backlogs: {backlog_str}"
            )

        pkg_str = f"{package} LPA" if package is not None else "N/A"
        dept_str = ", ".join(depts) if depts else "N/A"
        cgpa_str = ", ".join(str(c) for c in cgpas) if cgpas else "N/A"
        backlog_str = ", ".join(str(b) for b in backlogs) if backlogs else "N/A"
        return (
            f"{first['company_name']} ({location}) - {website}\n"
            f"- Role: {role_title} ({pkg_str})\n"
            f"- Description: {job_desc}\n"
            f"- Eligibility: Min CGPA {cgpa_str}, Departments: {dept_str}, Max Backlogs: {backlog_str}"
        )

    # 3. General interview schedule overview
    if "interview" in q_lower:
        interviews = db.get_all_interviews(db_path)
        if not interviews:
            return "There are currently no interviews scheduled."
        lines = ["Scheduled Interviews:"]
        for iv in interviews:
            lines.append(
                f"- {iv['interview_date']}: {iv['student_name']} (ID {iv['student_id']}) - "
                f"{iv['company_name']} ({iv['job_title']}) | {iv['interview_round']} [{iv['interview_status']}]"
            )
        return "\n".join(lines)

    # 4. General applications overview
    if "application" in q_lower:
        apps = db.get_all_applications(db_path)
        if not apps:
            return "No applications have been submitted yet."
        lines = ["Applications Summary:"]
        for app in apps:
            lines.append(
                f"- App #{app['application_id']}: {app['student_name']} (ID {app['student_id']}) -> "
                f"{app['company_name']} ({app['job_title']}) on {app['application_date']} [{app['application_status']}]"
            )
        return "\n".join(lines)

    # 5. General eligibility criteria across all companies
    if any(kw in q_lower for kw in ("cgpa", "eligibility", "eligible", "criteria", "backlog")):
        rules = db.get_all_eligibility_rules(db_path)
        grouped = _group_rules_by_role(rules)
        lines = ["Eligibility Criteria Across Companies:"]
        for role_rules in grouped.values():
            first = role_rules[0]
            depts = ", ".join(r["eligible_department"] for r in role_rules)
            lines.append(
                f"- {first['company_name']} ({first['job_title']}, {first['package_lpa']} LPA): "
                f"Min CGPA {first['min_cgpa']}, Max Backlogs {first['max_backlogs']}, Departments: {depts}"
            )
        return "\n".join(lines)

    # 6. General companies / job roles / packages list
    companies = db.list_companies_with_roles(db_path)
    if not companies:
        return "No companies or job roles found in the database."

    if any(kw in q_lower for kw in ("highest", "top package", "max package", "salary", "package", "lpa")):
        ranked = sorted(
            [c for c in companies if c.get("package_lpa") is not None],
            key=lambda c: float(c["package_lpa"]),
            reverse=True,
        )
        lines = ["Job Roles Ranked by Package (LPA):"]
        for c in ranked:
            lines.append(f"- {c['company_name']} | {c['job_title']}: {c['package_lpa']} LPA ({c['location']})")
        return "\n".join(lines)

    lines = ["Companies & Job Roles Available:"]
    for c in companies:
        lines.append(
            f"- {c['company_name']} ({c['location']}): {c['job_title']} - {c['package_lpa']} LPA | {c['job_description']}"
        )
    return "\n".join(lines)


def user_query_tool(
    student_id: int,
    query: str,
    db_path: str | None = None,
    reference_date: dt.date | None = None,
) -> str:
    """Understand user-specific queries and provide personalized responses for a student."""
    student = db.get_student(student_id, db_path)
    if not student:
        return f"Student with ID {student_id} was not found in the database."

    q = query.strip()
    if not q:
        return f"Hi {student['student_name']}, how can I help you with your campus placement today?"

    q_lower = q.lower()
    company_name = _extract_company_name(q, db_path)
    name = student["student_name"]

    # 1. Why am I not eligible / am I eligible for <company>?
    if company_name and any(
        kw in q_lower for kw in ("eligible", "eligibility", "why", "qualify", "criteria", "can i apply")
    ):
        company_rows = db.get_company_details(company_name, db_path)
        if not company_rows:
            return f"Company '{company_name}' was not found."
        grouped = _group_rules_by_role([r for r in company_rows if r.get("role_id") is not None])
        lines: list[str] = []
        for role_rules in grouped.values():
            first = role_rules[0]
            eligible, reasons = _evaluate_student_for_role(student, role_rules)
            if eligible:
                lines.append(
                    f"Yes, {name}, you ARE eligible for {first['company_name']} ({first['job_title']}, "
                    f"{first['package_lpa']} LPA). Your profile (Dept: {student['department']}, "
                    f"CGPA: {student['cgpa']}, Backlogs: {student['backlogs']}) meets all criteria."
                )
            else:
                reason_text = "; ".join(reasons)
                lines.append(
                    f"Hi {name}, you are NOT eligible for {first['company_name']} ({first['job_title']}) because {reason_text}."
                )
        return "\n".join(lines)

    # 2. Which companies am I eligible for?
    if any(kw in q_lower for kw in ("which companies", "eligible for", "eligibility", "can i apply", "qualify")):
        rules = db.get_all_eligibility_rules(db_path)
        grouped = _group_rules_by_role(rules)
        eligible_list: list[str] = []
        ineligible_list: list[str] = []
        for role_rules in grouped.values():
            first = role_rules[0]
            is_ok, reasons = _evaluate_student_for_role(student, role_rules)
            if is_ok:
                eligible_list.append(
                    f"- {first['company_name']} ({first['job_title']}, {first['package_lpa']} LPA, {first['location']})"
                )
            else:
                ineligible_list.append(f"- {first['company_name']}: {'; '.join(reasons)}")

        header = (
            f"Eligibility Summary for {name} (ID {student_id} | "
            f"Dept: {student['department']}, CGPA: {student['cgpa']}, Backlogs: {student['backlogs']}):"
        )
        if not eligible_list:
            return f"{header}\nYou are currently not eligible for any listed roles.\n" + "\n".join(ineligible_list)

        result = f"{header}\nEligible Companies:\n" + "\n".join(eligible_list)
        if ineligible_list:
            result += "\n\nNot Eligible:\n" + "\n".join(ineligible_list)
        return result

    # 3. Application status
    if any(kw in q_lower for kw in ("application", "applied", "status")):
        apps = db.get_student_applications(student_id, db_path)
        if company_name:
            apps = [a for a in apps if a["company_name"].lower() == company_name.lower()]
        if not apps:
            target = f" for {company_name}" if company_name else ""
            return f"Hi {name}, you have no recorded applications{target}."

        lines = [f"Application Status for {name} (ID {student_id}):"]
        for app in apps:
            lines.append(
                f"- {app['company_name']} ({app['job_title']}, {app['package_lpa']} LPA) | "
                f"Applied: {app['application_date']} | Status: {app['application_status']}"
            )
        return "\n".join(lines)

    # 4. Next interview / interview schedule
    if "interview" in q_lower:
        interviews = db.get_student_interviews(student_id, db_path)
        if company_name:
            interviews = [i for i in interviews if i["company_name"].lower() == company_name.lower()]
        if not interviews:
            return f"Hi {name}, you currently have no interviews scheduled."

        today = reference_date or dt.date.today()
        scheduled = [i for i in interviews if (i.get("interview_status") or "").lower() == "scheduled"]
        upcoming = [
            i for i in scheduled if dt.date.fromisoformat(i["interview_date"]) >= today
        ]

        if "next" in q_lower:
            if upcoming:
                nxt = upcoming[0]
                return (
                    f"Hi {name}, your next interview is:\n"
                    f"- {nxt['company_name']} ({nxt['job_title']}) - {nxt['interview_round']} "
                    f"on {nxt['interview_date']} (Status: {nxt['interview_status']})"
                )
            if scheduled:
                lines = [
                    f"Hi {name}, you have no upcoming interviews on or after {today.isoformat()}, "
                    "but here are your scheduled interviews on record:"
                ]
                for iv in scheduled:
                    lines.append(
                        f"- {iv['company_name']} ({iv['job_title']}) - {iv['interview_round']} "
                        f"on {iv['interview_date']} (Status: {iv['interview_status']})"
                    )
                return "\n".join(lines)

        lines = [f"Interview Schedule for {name} (ID {student_id}):"]
        for iv in interviews:
            lines.append(
                f"- {iv['interview_date']}: {iv['company_name']} ({iv['job_title']}) - "
                f"{iv['interview_round']} [{iv['interview_status']}]"
            )
        return "\n".join(lines)

    # 5. Personalized placement preparation guidance
    if any(kw in q_lower for kw in ("prepare", "preparation", "prep", "tips", "improve", "guide")):
        interviews = db.get_student_interviews(student_id, db_path)
        if interviews:
            target = interviews[0]
            prep = _placement_prep_guidance(
                round_name=target["interview_round"],
                company_name=company_name or target["company_name"],
            )
            return f"Hi {name}, based on your interview schedule:\n{prep}"
        return f"Hi {name},\n{_placement_prep_guidance(company_name=company_name)}"

    # 6. Student profile summary
    if any(kw in q_lower for kw in ("profile", "my details", "who am i", "cgpa", "backlog", "department")):
        return (
            f"Student Profile (ID {student_id}):\n"
            f"- Name: {name}\n"
            f"- Email: {student.get('email') or 'N/A'}\n"
            f"- Department: {student['department']}\n"
            f"- CGPA: {student['cgpa']}\n"
            f"- Backlogs: {student['backlogs']}"
        )

    # Fallback: delegate general questions to answer_query_tool
    return answer_query_tool(query, db_path=db_path)


TOOL_DEFINITIONS = [
    {
        "name": "answer_query_tool",
        "description": (
            "Answers general user questions about jobs, companies, eligibility criteria, "
            "interviews, applications, and placement preparation."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "The general placement question."}
            },
            "required": ["query"],
        },
    },
    {
        "name": "user_query_tool",
        "description": (
            "Understands user-specific queries and provides personalized responses based on "
            "the student's profile, eligibility, applications, and interview schedule."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "student_id": {"type": "integer", "description": "The student's ID (e.g., 101)."},
                "query": {"type": "string", "description": "The personalized student query."},
            },
            "required": ["student_id", "query"],
        },
    },
]
