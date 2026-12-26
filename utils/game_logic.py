import json
import unicodedata
from pathlib import Path
from typing import NotRequired, TypedDict


class Question(TypedDict):
    category: str
    question: str
    options: NotRequired[list[str]]
    answer: str
    accepted_answers: NotRequired[list[str]]
    image: NotRequired[str]
    rules: NotRequired[str]
    mini_game: NotRequired[str]
    mystery: NotRequired[bool]
    teaser: NotRequired[str]
    answers: NotRequired[list[str]]
    answer_aliases: NotRequired[dict[str, list[str]]]
    answer_images: NotRequired[dict[str, str]]
    link: NotRequired[str]
    link_label: NotRequired[str]
    manual_points: NotRequired[bool]


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
QUESTIONS_FILE = DATA_DIR / "questions.json"
MINI_GAMES = {"guess_the_state", "guess_the_country", "list_answers", "challenge"}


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
        manual_points = question.get("manual_points", False)
        mini_game = question.get("mini_game")
        if mini_game is not None and mini_game not in MINI_GAMES:
            raise ValueError(
                f"Question {index} mini_game must be one of: {', '.join(sorted(MINI_GAMES))}."
            )
        # Manually scored questions and mini games (answer picked at random) don't need an answer.
        answer_optional = manual_points is True or mini_game is not None
        answer = question.get("answer", "" if answer_optional else None)
        accepted_answers = question.get("accepted_answers", [])
        if (
            not isinstance(category, str)
            or not isinstance(prompt, str)
            or not isinstance(answer, str)
            or not isinstance(manual_points, bool)
            or not isinstance(accepted_answers, list)
            or not all(isinstance(alt, str) for alt in accepted_answers)
        ):
            raise ValueError(
                f"Question {index} must have a category, question, and answer "
                "(accepted_answers, if given, must be a list of strings)."
            )
        if options is not None and (
            not isinstance(options, list)
            or not all(isinstance(option, str) for option in options)
            or answer not in options
        ):
            raise ValueError(
                f"Question {index} options must be a list of strings that includes the answer. "
                "Leave out options for a typed-answer question."
            )

        validated_question: Question = {
            "category": category,
            "question": prompt,
            "answer": answer,
        }
        if options is not None:
            validated_question["options"] = options
        if accepted_answers:
            validated_question["accepted_answers"] = accepted_answers
        if manual_points:
            validated_question["manual_points"] = True
        if mini_game is not None:
            validated_question["mini_game"] = mini_game

        if mini_game == "list_answers":
            answers = question.get("answers")
            answer_aliases = question.get("answer_aliases", {})
            if (
                not isinstance(answers, list)
                or not answers
                or not all(isinstance(item, str) and item for item in answers)
                or not isinstance(answer_aliases, dict)
                or not all(
                    key in answers
                    and isinstance(aliases, list)
                    and all(isinstance(alias, str) for alias in aliases)
                    for key, aliases in answer_aliases.items()
                )
            ):
                raise ValueError(
                    f"Question {index} (list_answers) needs an 'answers' list of text. "
                    "'answer_aliases', if given, must map an answer to a list of other names."
                )
            validated_question["answers"] = answers
            if answer_aliases:
                validated_question["answer_aliases"] = answer_aliases

            answer_images = question.get("answer_images", {})
            if not isinstance(answer_images, dict) or not all(
                key in answers and isinstance(file_name, str) and file_name
                for key, file_name in answer_images.items()
            ):
                raise ValueError(
                    f"Question {index} 'answer_images' must map an answer to a picture file name."
                )
            if answer_images:
                validated_question["answer_images"] = answer_images

        rules = question.get("rules")
        if rules is not None:
            if not isinstance(rules, str):
                raise ValueError(f"Question {index} rules must be text.")
            validated_question["rules"] = rules

        mystery = question.get("mystery", False)
        teaser = question.get("teaser")
        if not isinstance(mystery, bool) or (teaser is not None and not isinstance(teaser, str)):
            raise ValueError(f"Question {index} mystery must be true/false and teaser must be text.")
        if mystery:
            if mini_game != "challenge":
                raise ValueError(f"Question {index} mystery only works with the challenge mini game.")
            validated_question["mystery"] = True
        if teaser:
            validated_question["teaser"] = teaser

        link = question.get("link")
        link_label = question.get("link_label", "OPEN LINK")
        if link is not None:
            if (
                not isinstance(link, str)
                or not link.startswith(("http://", "https://"))
                or not isinstance(link_label, str)
            ):
                raise ValueError(
                    f"Question {index} link must be a web address starting with http:// or https://."
                )
            validated_question["link"] = link
            validated_question["link_label"] = link_label

        image = question.get("image")
        if image is not None:
            # A missing file is allowed (the clue page shows a warning) so you can add the picture later.
            if not isinstance(image, str) or not image:
                raise ValueError(f"Question {index} image must be a file name.")
            validated_question["image"] = image

        validated_questions.append(validated_question)

    return validated_questions


def _normalize(text: str) -> str:
    # Drop accents too, so "Côte d'Ivoire" matches "Cote d'Ivoire".
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return "".join(character for character in without_accents.casefold() if character.isalnum())


def is_correct(question: Question, selected_answer: str) -> bool:
    if "options" in question:
        return selected_answer == question["answer"]

    # Typed answers ignore case, spaces, and punctuation ("o.g. anunoby" == "OG Anunoby").
    typed = _normalize(selected_answer)
    accepted = [question["answer"], *question.get("accepted_answers", [])]
    return bool(typed) and any(typed == _normalize(option) for option in accepted)


def match_list_answer(question: Question, typed_answer: str) -> str | None:
    """For list_answers questions: which listed answer was typed (or None if it's wrong)."""
    typed = _normalize(typed_answer)
    if not typed:
        return None
    aliases = question.get("answer_aliases", {})
    for answer in question.get("answers", []):
        if any(typed == _normalize(name) for name in [answer, *aliases.get(answer, [])]):
            return answer
    return None
