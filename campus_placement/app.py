"""Flask API and web backend for the Campus Placement Assistance Agent."""

from __future__ import annotations

import os
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request

import db
from gemini_agent import DEFAULT_GEMINI_MODEL, GeminiPlacementAgent, get_google_api_key
from tools import _evaluate_student_for_role, _group_rules_by_role


def _load_dotenv(env_path: Path) -> None:
    """Load key=value pairs from a local .env file if present."""
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, value = stripped.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv(Path(__file__).resolve().parent / ".env")

app = Flask(__name__)
gemini_agent = GeminiPlacementAgent()


@app.after_request
def add_cors_headers(response):
    """Allow React dev server (e.g. Vite on :5173) to call /api/* endpoints."""
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Gemini-Api-Key"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/api/health")
def api_health():
    return jsonify(
        {
            "status": "ok",
            "gemini_configured": bool(get_google_api_key()),
            "model": DEFAULT_GEMINI_MODEL,
        }
    )


@app.route("/api/students")
def api_students():
    return jsonify(db.list_students())


@app.route("/api/student/<int:student_id>")
def api_student_detail(student_id: int):
    student = db.get_student(student_id)
    if not student:
        return jsonify({"error": f"Student {student_id} not found"}), 404

    rules = db.get_all_eligibility_rules()
    grouped = _group_rules_by_role(rules)
    eligibility = []
    for role_rules in grouped.values():
        first = role_rules[0]
        is_ok, reasons = _evaluate_student_for_role(student, role_rules)
        eligibility.append(
            {
                "company_name": first["company_name"],
                "job_title": first["job_title"],
                "package_lpa": first["package_lpa"],
                "location": first["location"],
                "eligible": is_ok,
                "reasons": reasons,
            }
        )

    return jsonify(
        {
            "student": student,
            "eligibility": eligibility,
            "applications": db.get_student_applications(student_id),
            "interviews": db.get_student_interviews(student_id),
        }
    )


@app.route("/api/companies")
def api_companies():
    return jsonify(db.list_companies_with_roles())


@app.route("/api/chat", methods=["POST", "OPTIONS"])
def api_chat():
    if request.method == "OPTIONS":
        return ("", 204)

    payload = request.get_json(silent=True) or {}
    query = str(payload.get("query", "")).strip()
    if not query:
        return jsonify({"error": "Query cannot be empty."}), 400

    raw_sid = payload.get("student_id")
    student_id = int(raw_sid) if raw_sid not in (None, "") else None
    api_key = request.headers.get("X-Gemini-Api-Key") or payload.get("api_key")

    result = gemini_agent.handle_query(query=query, student_id=student_id, api_key=api_key)
    tool_used = result.tools_used[-1] if result.tools_used else "gemini"
    return jsonify(
        {
            "tool_used": tool_used,
            "tools_used": result.tools_used,
            "mode": result.mode,
            "model": result.model,
            "student_id": result.student_id,
            "answer": result.answer,
            "error": result.error,
        }
    )


@app.route("/")
def index():
    return render_template_string(
        "<h2>Campus Placement API is running.</h2>"
        "<p>Start the React frontend in <code>d:\\campus_placement\\frontend</code> "
        "with <code>npm run dev</code> and open <code>http://localhost:5173</code>.</p>"
    )


if __name__ == "__main__":
    app.run(debug=True, port=5000)
