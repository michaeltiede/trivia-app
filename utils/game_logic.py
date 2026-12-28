import json
import random
import re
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
    audio: NotRequired[str]
    youtube_video_id: NotRequired[str]
    rules: NotRequired[str]
    mini_game: NotRequired[str]
    prompts: NotRequired[list[str]]
    prompt_images: NotRequired[dict[str, str | dict[str, str]]]
    timer_seconds: NotRequired[int]
    required_answer_count: NotRequired[int]
    mystery: NotRequired[bool]
    teaser: NotRequired[str]
    answers: NotRequired[list[str]]
    answer_aliases: NotRequired[dict[str, list[str]]]
    answer_images: NotRequired[dict[str, str]]
    answer_image_captions: NotRequired[list[str]]
    link: NotRequired[str]
    link_label: NotRequired[str]
    manual_points: NotRequired[bool]


DATA_DIR = Path(__file__).resolve().parent.parent / "data"
QUESTIONS_FILE = DATA_DIR / "questions.json"
MINI_GAMES = {"guess_the_state", "guess_the_country", "list_answers", "challenge", "quick_math", "charades", "lightning_round", "naughty_or_nice"}


def naughty_or_nice_changes(scores: dict[str, int], choices: dict[str, str]) -> dict[str, int]:
    if len(scores) < 2 or scores.keys() != choices.keys() or any(
        choice not in ("Nice", "Naughty") for choice in choices.values()
    ):
        raise ValueError("Naughty or Nice requires a choice for each of at least two teams.")

    changes = {team: 0 for team in scores}
    nice = [team for team in scores if choices[team] == "Nice"]
    naughty = [team for team in scores if choices[team] == "Naughty"]
    if not naughty:
        last_score = min(scores.values())
        for team in nice:
            if scores[team] == last_score:
                changes[team] = 1000
    elif not nice:
        first_score = max(scores.values())
        for team in naughty:
            if scores[team] == first_score:
                changes[team] = -1000
    else:
        share, remainder = divmod(300 * len(naughty), len(nice))
        for index, team in enumerate(nice):
            changes[team] = -share - (1 if index < remainder else 0)
        for team in naughty:
            changes[team] = 300
    return changes


def random_math_problem() -> tuple[str, int]:
    operation = random.choice(("+", "-", "×", "÷"))
    if operation == "+":
        left, right = random.randint(0, 20), random.randint(0, 20)
        answer = left + right
    elif operation == "-":
        left = random.randint(0, 20)
        right = random.randint(0, left)
        answer = left - right
    elif operation == "×":
        left, right = random.randint(0, 12), random.randint(0, 12)
        answer = left * right
    else:
        right, answer = random.randint(1, 12), random.randint(0, 12)
        left = right * answer
    return f"{left} {operation} {right}", answer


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
        if "required_answer_count" in question and mini_game != "list_answers":
            raise ValueError(
                f"Question {index} required_answer_count only works with list_answers."
            )
        if "answer_image_captions" in question and mini_game != "list_answers":
            raise ValueError(
                f"Question {index} answer_image_captions only works with list_answers."
            )
        if "timer_seconds" in question:
            timer_seconds = question["timer_seconds"]
            if mini_game != "challenge" or type(timer_seconds) is not int or timer_seconds <= 0:
                raise ValueError(
                    f"Question {index} timer_seconds must be a positive integer for a challenge."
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
        if mini_game == "charades" and not answer.strip():
            raise ValueError(f"Question {index} charades requires an answer for the actor.")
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
        if "timer_seconds" in question:
            validated_question["timer_seconds"] = question["timer_seconds"]

        if mini_game == "lightning_round":
            prompts = question.get("prompts")
            if (
                not isinstance(prompts, list)
                or len(prompts) != 10
                or not all(isinstance(item, str) and item.strip() for item in prompts)
                or len(set(prompts)) != 10
            ):
                raise ValueError(f"Question {index} lightning_round needs 10 distinct non-empty prompts.")
            validated_question["prompts"] = prompts
            prompt_images = question.get("prompt_images", {})
            if not isinstance(prompt_images, dict) or not all(
                prompt in prompts
                and (
                    (isinstance(images, str) and images.startswith("https://"))
                    or (
                        isinstance(images, dict)
                        and bool(images)
                        and all(
                            isinstance(caption, str)
                            and caption.strip()
                            and isinstance(url, str)
                            and url.startswith("https://")
                            for caption, url in images.items()
                        )
                    )
                )
                for prompt, images in prompt_images.items()
            ):
                raise ValueError(
                    f"Question {index} prompt_images must map prompts to HTTPS image URLs or labeled HTTPS image URLs."
                )
            if prompt_images:
                validated_question["prompt_images"] = prompt_images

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
            required_answer_count = question.get("required_answer_count", len(answers))
            if (
                type(required_answer_count) is not int
                or not 1 <= required_answer_count <= len(answers)
            ):
                raise ValueError(
                    f"Question {index} required_answer_count must be between 1 and "
                    f"the number of answers ({len(answers)})."
                )
            if required_answer_count < len(answers):
                validated_question["required_answer_count"] = required_answer_count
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

            answer_image_captions = question.get("answer_image_captions")
            if answer_image_captions is not None:
                if (
                    not isinstance(answer_image_captions, list)
                    or len(answer_image_captions) != len(answers)
                    or not all(
                        isinstance(caption, str) and caption
                        for caption in answer_image_captions
                    )
                ):
                    raise ValueError(
                        f"Question {index} answer_image_captions must contain one non-empty "
                        "caption per answer."
                    )
                if set(answer_images) != set(answers):
                    raise ValueError(
                        f"Question {index} needs an answer image for every answer when "
                        "answer_image_captions are given."
                    )
                validated_question["answer_image_captions"] = answer_image_captions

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

        audio = question.get("audio")
        if audio is not None:
            if (
                not isinstance(audio, str)
                or not audio
                or Path(audio).name != audio
                or Path(audio).suffix.lower() not in {".mp3", ".wav", ".ogg"}
            ):
                raise ValueError(
                    f"Question {index} audio must be an MP3, WAV, or OGG file name in data."
                )
            validated_question["audio"] = audio

        youtube_video_id = question.get("youtube_video_id")
        if youtube_video_id is not None:
            if (
                not isinstance(youtube_video_id, str)
                or not re.fullmatch(r"[A-Za-z0-9_-]{11}", youtube_video_id)
            ):
                raise ValueError(f"Question {index} youtube_video_id must be a YouTube video ID.")
            if audio is not None:
                raise ValueError(f"Question {index} cannot have both audio and a YouTube video.")
            validated_question["youtube_video_id"] = youtube_video_id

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


def list_game_is_complete(question: Question, found_answers: list[str]) -> bool:
    required_count = question.get("required_answer_count", len(question["answers"]))
    return len(found_answers) >= required_count
