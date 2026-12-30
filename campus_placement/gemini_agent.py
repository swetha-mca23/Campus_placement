"""Google Gemini API integration with function calling for Campus Placement tools."""

from __future__ import annotations

import datetime as dt
import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from agent import CampusPlacementAgent
from tools import TOOL_DEFINITIONS, answer_query_tool, user_query_tool

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"


def get_google_api_key(override_key: str | None = None) -> str | None:
    """Resolve Google Gemini API key from explicit override or environment."""
    if override_key and override_key.strip():
        return override_key.strip()
    return (
        os.environ.get("GEMINI_API_KEY")
        or os.environ.get("GOOGLE_API_KEY")
        or None
    )


@dataclass
class GeminiAgentResponse:
    """Structured response from GeminiPlacementAgent."""

    answer: str
    tools_used: list[str] = field(default_factory=list)
    mode: str = "gemini"
    model: str = DEFAULT_GEMINI_MODEL
    student_id: int | None = None
    error: str | None = None


class GeminiPlacementAgent:
    """Uses Google Gemini function calling to invoke answer_query_tool and user_query_tool."""

    def __init__(
        self,
        db_path: str | None = None,
        model: str = DEFAULT_GEMINI_MODEL,
        reference_date: dt.date | None = None,
    ) -> None:
        self.db_path = db_path
        self.model = model
        self.reference_date = reference_date
        self.local_fallback = CampusPlacementAgent(db_path=db_path, reference_date=reference_date)

    def _call_gemini(self, api_key: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Call Google Gemini generateContent REST endpoint."""
        url = f"{GEMINI_API_BASE}/{self.model}:generateContent?key={api_key}"
        data = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Gemini API HTTP {exc.code}: {body}") from exc
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Gemini API connection error: {exc.reason}") from exc

    def _execute_tool(self, name: str, args: dict[str, Any], default_student_id: int | None) -> str:
        """Execute one of the two local placement tools."""
        if name == "answer_query_tool":
            return answer_query_tool(query=str(args.get("query", "")), db_path=self.db_path)

        if name == "user_query_tool":
            sid = args.get("student_id", default_student_id)
            if sid is None:
                return (
                    "No student_id was provided. Please ask the user for their Student ID "
                    "(e.g., 101 for Arun) to check personal details."
                )
            return user_query_tool(
                student_id=int(sid),
                query=str(args.get("query", "")),
                db_path=self.db_path,
                reference_date=self.reference_date,
            )

        return f"Unknown tool: {name}"

    def handle_query(
        self,
        query: str,
        student_id: int | None = None,
        api_key: str | None = None,
    ) -> GeminiAgentResponse:
        """Answer a query using Gemini + function calling, or fall back locally if no key."""
        resolved_key = get_google_api_key(api_key)
        if not resolved_key:
            local = self.local_fallback.handle_query(query=query, student_id=student_id)
            return GeminiAgentResponse(
                answer=local.answer,
                tools_used=[local.tool_used],
                mode="local_fallback",
                model="rule-based",
                student_id=student_id,
            )

        student_context = (
            f"The currently selected student_id is {student_id}."
            if student_id is not None
            else "No student_id is currently selected (General Mode)."
        )
        system_instruction = (
            "You are the Campus Placement Assistance Agent. You help students check company "
            "eligibility, retrieve company/role details, check application status and interview "
            "schedules, and prepare for placement interviews.\n"
            f"{student_context}\n"
            "Always use the provided tools to look up facts from the database—never invent "
            "CGPA cutoffs, application statuses, or interview dates. "
            "Use `user_query_tool` for personalized/first-person questions (eligibility, "
            "why not eligible, my applications, my interviews, personalized prep) and "
            "`answer_query_tool` for general company, job role, cutoff, or general prep questions."
        )

        contents: list[dict[str, Any]] = [
            {"role": "user", "parts": [{"text": query}]}
        ]
        tools_payload = [{"functionDeclarations": TOOL_DEFINITIONS}]
        tools_used: list[str] = []

        try:
            for _ in range(4):
                payload = {
                    "systemInstruction": {"parts": [{"text": system_instruction}]},
                    "contents": contents,
                    "tools": tools_payload,
                }
                response = self._call_gemini(resolved_key, payload)
                candidates = response.get("candidates") or []
                if not candidates:
                    raise RuntimeError("Gemini returned no candidates.")

                model_content = candidates[0].get("content", {})
                parts = model_content.get("parts") or []
                function_calls = [p["functionCall"] for p in parts if "functionCall" in p]

                if not function_calls:
                    text_parts = [p.get("text", "") for p in parts if "text" in p]
                    final_text = "\n".join(t for t in text_parts if t).strip()
                    return GeminiAgentResponse(
                        answer=final_text or "I could not generate a response.",
                        tools_used=tools_used,
                        mode="gemini",
                        model=self.model,
                        student_id=student_id,
                    )

                contents.append({"role": "model", "parts": parts})
                response_parts: list[dict[str, Any]] = []
                for fc in function_calls:
                    fn_name = fc["name"]
                    fn_args = fc.get("args") or {}
                    tools_used.append(fn_name)
                    result_text = self._execute_tool(fn_name, fn_args, student_id)
                    response_parts.append(
                        {
                            "functionResponse": {
                                "name": fn_name,
                                "response": {"result": result_text},
                            }
                        }
                    )
                contents.append({"role": "user", "parts": response_parts})

            return GeminiAgentResponse(
                answer="Reached maximum tool-calling steps without a final response.",
                tools_used=tools_used,
                mode="gemini",
                model=self.model,
                student_id=student_id,
            )
        except Exception as exc:
            # Surface API errors clearly while still providing a useful local fallback answer
            local = self.local_fallback.handle_query(query=query, student_id=student_id)
            return GeminiAgentResponse(
                answer=local.answer,
                tools_used=[local.tool_used],
                mode="local_fallback",
                model="rule-based",
                student_id=student_id,
                error=str(exc),
            )
