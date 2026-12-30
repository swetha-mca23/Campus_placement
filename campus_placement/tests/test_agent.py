"""Unit tests for the Campus Placement Assistance Agent, Gemini integration, and Flask API."""

from __future__ import annotations

import datetime as dt
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from agent import CampusPlacementAgent
from app import app
from gemini_agent import GeminiPlacementAgent
from tools import answer_query_tool, user_query_tool


class TestCampusPlacementAgent(unittest.TestCase):
    def setUp(self) -> None:
        self.agent = CampusPlacementAgent(reference_date=dt.date(2026, 12, 10))
        self.client = app.test_client()

    def test_sample_1_eligible_companies_arun(self) -> None:
        res = self.agent.handle_query("Which companies am I eligible for?", student_id=101)
        self.assertEqual(res.tool_used, "user_query_tool")
        for company in ("TCS", "Infosys", "Accenture", "Capgemini"):
            self.assertIn(company, res.answer)
        self.assertIn("Not Eligible", res.answer)
        self.assertIn("Wipro", res.answer)

    def test_sample_2_why_not_eligible_wipro_arun(self) -> None:
        res = self.agent.handle_query("Why am I not eligible for Wipro?", student_id=101)
        self.assertEqual(res.tool_used, "user_query_tool")
        self.assertIn("NOT eligible", res.answer)
        self.assertIn("8.2", res.answer)
        self.assertIn("8.5", res.answer)

    def test_sample_3_min_cgpa_tcs(self) -> None:
        res = self.agent.handle_query("What is the minimum CGPA for TCS?", student_id=101)
        self.assertEqual(res.tool_used, "answer_query_tool")
        self.assertIn("TCS", res.answer)
        self.assertIn("7.0", res.answer)

    def test_sample_4_application_status_arun(self) -> None:
        res = self.agent.handle_query("What is my application status?", student_id=101)
        self.assertEqual(res.tool_used, "user_query_tool")
        self.assertIn("TCS", res.answer)
        self.assertIn("Under Review", res.answer)
        self.assertIn("Accenture", res.answer)
        self.assertIn("Shortlisted", res.answer)

    def test_sample_5_next_interview_arun_upcoming(self) -> None:
        res = self.agent.handle_query("When is my next interview?", student_id=101)
        self.assertEqual(res.tool_used, "user_query_tool")
        self.assertIn("2026-12-15", res.answer)
        self.assertIn("TCS", res.answer)
        self.assertIn("Technical Round", res.answer)

    def test_sample_5_next_interview_arun_after_dates(self) -> None:
        late_agent = CampusPlacementAgent(reference_date=dt.date(2026, 12, 21))
        res = late_agent.handle_query("When is my next interview?", student_id=101)
        self.assertEqual(res.tool_used, "user_query_tool")
        self.assertIn("2026-12-15", res.answer)
        self.assertIn("2026-12-18", res.answer)

    def test_rahul_backlogs_and_eligibility(self) -> None:
        ans = user_query_tool(103, "Which companies am I eligible for?")
        self.assertIn("Accenture", ans)
        self.assertIn("Not Eligible", ans)

    def test_priya_eligible_for_tcs(self) -> None:
        ans = user_query_tool(102, "Am I eligible for TCS?")
        self.assertIn("ARE eligible", ans)

    def test_general_queries_answer_tool(self) -> None:
        companies_ans = answer_query_tool("List all companies and roles")
        self.assertIn("TCS", companies_ans)
        self.assertIn("Wipro", companies_ans)

        pkg_ans = answer_query_tool("Which company offers the highest package?")
        self.assertIn("7.0 LPA", pkg_ans)

        prep_ans = answer_query_tool("How should I prepare for Technical Round?")
        self.assertIn("Data Structures", prep_ans)

    def test_missing_student_id_for_personal_query(self) -> None:
        res = self.agent.handle_query("What is my application status?", student_id=None)
        self.assertEqual(res.tool_used, "user_query_tool")
        self.assertIn("Student ID", res.answer)

    def test_gemini_function_calling_mocked(self) -> None:
        gem = GeminiPlacementAgent(reference_date=dt.date(2026, 12, 10))
        responses = [
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "functionCall": {
                                        "name": "user_query_tool",
                                        "args": {
                                            "student_id": 101,
                                            "query": "Why am I not eligible for Wipro?",
                                        },
                                    }
                                }
                            ]
                        }
                    }
                ]
            },
            {
                "candidates": [
                    {
                        "content": {
                            "parts": [
                                {
                                    "text": "Arun, you are not eligible for Wipro because your CGPA is 8.2 and the cutoff is 8.5."
                                }
                            ]
                        }
                    }
                ]
            },
        ]
        with patch.object(gem, "_call_gemini", side_effect=responses):
            res = gem.handle_query(
                "Why am I not eligible for Wipro?",
                student_id=101,
                api_key="fake-test-key",
            )
        self.assertEqual(res.mode, "gemini")
        self.assertEqual(res.tools_used, ["user_query_tool"])
        self.assertIn("8.5", res.answer)

    def test_flask_api_endpoints(self) -> None:
        health = self.client.get("/api/health")
        self.assertEqual(health.status_code, 200)
        self.assertEqual(health.get_json()["status"], "ok")

        detail = self.client.get("/api/student/101")
        self.assertEqual(detail.status_code, 200)
        body = detail.get_json()
        self.assertEqual(body["student"]["student_name"], "Arun")
        self.assertEqual(len(body["applications"]), 2)

        chat = self.client.post(
            "/api/chat",
            json={"student_id": 101, "query": "What is the minimum CGPA for TCS?"},
        )
        self.assertEqual(chat.status_code, 200)
        self.assertIn("7.0", chat.get_json()["answer"])


if __name__ == "__main__":
    unittest.main()
