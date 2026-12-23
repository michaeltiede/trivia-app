import json
from pathlib import Path
from typing import TypedDict


class Question(TypedDict):
    category: str
    question: str
    options: list[str]
    answer: str


QUESTIONS_FILE = Path(__file__).resolve().parent.parent / "data" / "questions.json"


def load_questions() -> list[Question]:
    with QUESTIONS_FILE.open(encoding="utf-8") as questions_file:
        questions = json.load(questions_file)

    if not isinstance(questions, list) or not questions:
        raise ValueError(f"{QUESTIONS_FILE} must contain a non-empty JSON list.")

    validated_questions: list[Question] = []
    for index, question in enumerate(questions, start=1):
        if not isinstance(question, dict):
            raise ValueError(f"Question {index} must be a JSON object.")

        category = question.get("category")
        prompt = question.get("question")
        options = question.get("options")
        answer = question.get("answer")
        if (
            not isinstance(category, str)
            or not isinstance(prompt, str)
            or not isinstance(options, list)
            or not all(isinstance(option, str) for option in options)
            or not isinstance(answer, str)
            or answer not in options
        ):
            raise ValueError(
                f"Question {index} must have a category, question, string options, "
                "and an answer included in its options."
            )

        validated_questions.append(
            {
                "category": category,
                "question": prompt,
                "options": options,
                "answer": answer,
            }
        )

    return validated_questions


def is_correct(question: Question, selected_answer: str) -> bool:
    return selected_answer == question["answer"]
