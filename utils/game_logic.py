import json
from pathlib import Path
from typing import NotRequired, TypedDict


class Question(TypedDict):
    category: str
    question: str
    options: list[str]
    answer: str
    image: NotRequired[str]


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
QUESTIONS_FILE = DATA_DIR / "questions.json"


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

        validated_question: Question = {
            "category": category,
            "question": prompt,
            "options": options,
            "answer": answer,
        }

        image = question.get("image")
        if image is not None:
            if not isinstance(image, str) or not (DATA_DIR / image).is_file():
                raise ValueError(
                    f"Question {index} image {image!r} was not found in {DATA_DIR}."
                )
            validated_question["image"] = image

        validated_questions.append(validated_question)

    return validated_questions


def is_correct(question: Question, selected_answer: str) -> bool:
    return selected_answer == question["answer"]
