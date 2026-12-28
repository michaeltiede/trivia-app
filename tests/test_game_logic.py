import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from utils.game_logic import is_correct, list_game_is_complete, load_questions


class ListAnswersTests(unittest.TestCase):
    def setUp(self):
        self.question = {
            "category": "Test",
            "question": "Name two.",
            "mini_game": "list_answers",
            "answers": ["A", "B", "C"],
            "required_answer_count": 2,
        }

    def test_required_answer_count_ends_game_at_target(self):
        question = load_question(self.question)

        self.assertFalse(list_game_is_complete(question, ["A"]))
        self.assertTrue(list_game_is_complete(question, ["A", "B"]))

    def test_defaults_to_requiring_every_answer(self):
        default_question = dict(self.question)
        del default_question["required_answer_count"]
        question = load_question(default_question)

        self.assertFalse(list_game_is_complete(question, ["A", "B"]))
        self.assertTrue(list_game_is_complete(question, ["A", "B", "C"]))

    def test_ranked_image_captions_match_answers(self):
        question_data = {
            **self.question,
            "answer_images": {"A": "a.jpg", "B": "b.jpg", "C": "c.jpg"},
            "answer_image_captions": ["Year 1", "Year 2", "Year 3"],
        }
        question = load_question(question_data)

        self.assertEqual(question["answer_image_captions"], question_data["answer_image_captions"])

        question_data["answer_image_captions"] = ["Year 1", "Year 2"]
        with self.assertRaises(ValueError):
            load_question(question_data)

    def test_presidents_clue_is_400_and_mashup_moves_to_600(self):
        questions = load_questions()
        category_questions = [
            question for question in questions
            if question["category"] == "Mrs. Claus is Drunk"
        ]

        self.assertEqual(category_questions[1]["required_answer_count"], 5)
        self.assertEqual(len(category_questions[1]["answer_image_captions"]), 10)
        self.assertNotIn("link", category_questions[1])
        self.assertEqual(category_questions[2]["question"], "Who's in the mix? Name both celebrities blended into this face!")

    def test_voicemail_decode_is_second_to_last(self):
        clues = [
            question for question in load_questions()
            if question["category"] == "Mrs. Claus is Drunk"
        ]
        clue = clues[-2]
        self.assertTrue(clue["question"].startswith("VOICEMAIL DECODE:"))
        self.assertNotIn("options", clue)
        self.assertTrue(is_correct(clue, "please tell the elves the sleigh is not a hot tub whos got my slippers"))
        self.assertFalse(is_correct(clue, "Please tell the elves"))

    def test_playlist_song_order_requires_exact_order(self):
        clues = [
            question for question in load_questions()
            if question["category"] == "Elves' Workshop Playlist"
        ]
        clue = clues[4]
        self.assertTrue(clue["question"].startswith("PUT IN ORDER"))
        self.assertNotIn("options", clue)
        self.assertTrue(is_correct(clue, "2, 4, 3, 1"))
        self.assertTrue(is_correct(clue, "2431"))
        self.assertFalse(is_correct(clue, "2, 3, 4, 1"))
        self.assertTrue(is_correct(clue, "Rudolph, Jingle Bell Rock, Last Christmas, All I Want for Christmas Is You"))
        self.assertTrue(is_correct(clue, "Rudolph the Red-Nosed Reindeer, Jingle Bell Rock, Last Christmas, All I Want for Christmas Is You"))
        self.assertFalse(is_correct(clue, "Jingle Bell Rock, Rudolph, Last Christmas, All I Want for Christmas Is You"))

    def test_invalid_required_answer_counts_are_rejected(self):
        for count in (0, 4, True):
            with self.subTest(count=count):
                question = {**self.question, "required_answer_count": count}
                with self.assertRaises(ValueError):
                    load_question(question)


def load_question(question):
    with tempfile.TemporaryDirectory() as temp_dir:
        questions_file = Path(temp_dir) / "questions.json"
        questions_file.write_text(json.dumps([question]), encoding="utf-8")
        with patch("utils.game_logic.QUESTIONS_FILE", questions_file):
            return load_questions()[0]


if __name__ == "__main__":
    unittest.main()
