"""Interactive CLI for the Campus Placement Assistance Agent."""

from __future__ import annotations

import argparse

from agent import CampusPlacementAgent
import db


def main() -> None:
    parser = argparse.ArgumentParser(description="Campus Placement Assistance Agent CLI")
    parser.add_argument("--student-id", type=int, default=101, help="Active student ID (default: 101)")
    parser.add_argument("--query", type=str, help="Run a single query and exit")
    parser.add_argument("--db", type=str, default=None, help="Path to campus_placement.db")
    args = parser.parse_args()

    agent = CampusPlacementAgent(db_path=args.db)

    if args.query:
        res = agent.handle_query(args.query, student_id=args.student_id)
        print(f"[{res.tool_used}]\n{res.answer}")
        return

    student = db.get_student(args.student_id, args.db)
    student_label = f"{student['student_id']} ({student['student_name']})" if student else str(args.student_id)
    print(f"Campus Placement Assistance Agent | Active Student: {student_label}")
    print("Type 'exit' or 'quit' to stop, or 'student <id>' to switch student.\n")

    current_student_id: int | None = args.student_id
    while True:
        try:
            user_input = input("You> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye!")
            break

        if not user_input:
            continue
        if user_input.lower() in {"exit", "quit"}:
            print("Goodbye!")
            break
        if user_input.lower().startswith("student "):
            try:
                current_student_id = int(user_input.split(maxsplit=1)[1])
                s = db.get_student(current_student_id, args.db)
                label = f"{s['student_id']} ({s['student_name']})" if s else f"{current_student_id} (not found)"
                print(f"Switched active student to {label}\n")
            except ValueError:
                print("Usage: student <numeric_id>\n")
            continue

        res = agent.handle_query(user_input, student_id=current_student_id)
        print(f"\n[{res.tool_used}]\n{res.answer}\n")


if __name__ == "__main__":
    main()
