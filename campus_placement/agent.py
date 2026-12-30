"""Campus Placement Assistance Agent."""

from __future__ import annotations

import datetime as dt
import re
from dataclasses import dataclass

from tools import answer_query_tool, user_query_tool


_PERSONAL_PATTERNS = (
    r"\bmy\b",
    r"\bi\b",
    r"\bme\b",
    r"\bam i\b",
    r"\bi'm\b",
    r"\bfor me\b",
)


@dataclass
class AgentResponse:
    """Structured response from CampusPlacementAgent."""

    tool_used: str
    answer: str
    student_id: int | None = None


class CampusPlacementAgent:
    """Routes placement queries to User Query Tool or Answer Query Tool."""

    def __init__(self, db_path: str | None = None, reference_date: dt.date | None = None) -> None:
        self.db_path = db_path
        self.reference_date = reference_date

    @staticmethod
    def is_user_specific_query(query: str) -> bool:
        """Detect whether a query is personalized (first-person) vs general."""
        q_lower = query.lower()
        return any(re.search(pattern, q_lower) for pattern in _PERSONAL_PATTERNS)

    def handle_query(self, query: str, student_id: int | None = None) -> AgentResponse:
        """Route a query to the appropriate tool and return the response."""
        if self.is_user_specific_query(query):
            if student_id is None:
                return AgentResponse(
                    tool_used="user_query_tool",
                    answer=(
                        "Please provide your Student ID (for example, 101 for Arun) "
                        "so I can check your personal eligibility, applications, and interviews."
                    ),
                    student_id=None,
                )
            answer = user_query_tool(
                student_id=student_id,
                query=query,
                db_path=self.db_path,
                reference_date=self.reference_date,
            )
            return AgentResponse(tool_used="user_query_tool", answer=answer, student_id=student_id)

        answer = answer_query_tool(query=query, db_path=self.db_path)
        return AgentResponse(tool_used="answer_query_tool", answer=answer, student_id=student_id)
