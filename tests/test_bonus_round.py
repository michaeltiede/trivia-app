import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest


class BonusRoundTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.bonus_file = Path(self.temp_dir.name) / "bonus_question.json"
        data_dir_patch = patch("utils.game_logic.DATA_DIR", Path(self.temp_dir.name))
        data_dir_patch.start()
        self.addCleanup(data_dir_patch.stop)

    def open_bonus(self, question, scores=None):
        self.bonus_file.write_text(json.dumps(question), encoding="utf-8")
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=15).run()
        app.session_state.scores = scores if scores is not None else {"Team 1": 800, "Team 2": 300, "Team 3": -100}
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="bonus_round_button").click().run()
        self.assertFalse(app.exception)
        return app

    def test_unset_and_invalid_question_are_reported(self):
        app = self.open_bonus({})
        self.assertTrue(any("coming soon" in item.value for item in app.info))
        self.assertIsNone(app.session_state.bonus_round)

        self.bonus_file.write_text('{"question": "Missing answer"}', encoding="utf-8")
        app.run()
        self.assertTrue(any("Cannot load" in item.value for item in app.error))
        self.assertIsNone(app.session_state.bonus_round)

    def test_wagers_answers_scoring_and_board_reset(self):
        app = self.open_bonus({
            "question": "Which planet?",
            "answer": "Earth",
            "accepted_answers": ["The Earth"],
        })
        self.assertFalse(any(item.value == "Which planet?" for item in app.subheader))
        self.assertEqual(app.number_input(key="bonus_wager_0").max, 800)
        self.assertEqual(app.number_input(key="bonus_wager_2").max, 0)
        app.number_input(key="bonus_wager_0").set_value(600)
        app.number_input(key="bonus_wager_1").set_value(300)
        next(button for button in app.button if button.label == "LOCK WAGERS & REVEAL QUESTION").click().run()
        self.assertTrue(any(item.value == "Which planet?" for item in app.subheader))
        app.text_input(key="bonus_answer_0").set_value("the earth")
        app.text_input(key="bonus_answer_1").set_value("Mars")
        next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
        self.assertTrue(any("every team" in item.value for item in app.warning))
        self.assertEqual(app.session_state.scores, {"Team 1": 800, "Team 2": 300, "Team 3": -100})
        app.text_input(key="bonus_answer_2").set_value("Earth")
        next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.scores, {"Team 1": 1400, "Team 2": 0, "Team 3": -100})
        app.run()
        self.assertEqual(app.session_state.scores, {"Team 1": 1400, "Team 2": 0, "Team 3": -100})
        next(button for button in app.button if button.label == "Return to board").click().run()
        app.query_params["reset_board"] = "1"
        app.run()
        self.assertIsNone(app.session_state.bonus_round)

    def test_score_change_requires_round_restart(self):
        app = self.open_bonus({"question": "Which planet?", "answer": "Earth"})
        app.session_state.scores["Team 1"] = 100
        app.run()
        self.assertTrue(any("scores changed" in item.value for item in app.warning))
        next(button for button in app.button if button.label == "Restart bonus round").click().run()
        self.assertEqual(app.number_input(key="bonus_wager_0").max, 100)

    def test_closest_rank_ties_win_and_other_team_loses(self):
        image_url = "https://example.com/birthdays.jpg"
        app = self.open_bonus(
            {"question": "Rank?", "answer": "6", "scoring": "closest_rank", "image_url": image_url},
            {"Team 1": 800, "Team 2": 500, "Team 3": 400},
        )
        self.assertFalse(app.get("image"))
        for index, wager in enumerate((200, 300, 100)):
            app.number_input(key=f"bonus_wager_{index}").set_value(wager)
        next(button for button in app.button if button.label == "LOCK WAGERS & REVEAL QUESTION").click().run()
        self.assertEqual(app.get("image")[0].proto.imgs[0].url, image_url)
        for index, answer in enumerate(("5", "7", "")):
            app.text_input(key=f"bonus_answer_{index}").set_value(answer)
        for invalid, message in (("", "every team"), ("abc", "whole-number rank"), ("0", "whole-number rank"), ("367", "whole-number rank")):
            app.text_input(key="bonus_answer_2").set_value(invalid)
            next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
            self.assertTrue(any(message in warning.value for warning in app.warning))
            self.assertEqual(app.session_state.scores, {"Team 1": 800, "Team 2": 500, "Team 3": 400})
        app.text_input(key="bonus_answer_2").set_value("20")
        next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.scores, {"Team 1": 1000, "Team 2": 800, "Team 3": 300})
        self.assertTrue(app.session_state.bonus_round["results"]["Team 1"]["correct"])
        self.assertTrue(app.session_state.bonus_round["results"]["Team 2"]["correct"])
        headings = [item.value for item in app.subheader]
        self.assertIn(r":green[Team 1: 5 — Closest, \+200 points]", headings)
        self.assertIn(r":green[Team 2: 7 — Closest, \+300 points]", headings)
        self.assertIn(r":red[Team 3: 20 — Not closest, \-100 points]", headings)
        app.run()
        self.assertEqual(app.session_state.scores, {"Team 1": 1000, "Team 2": 800, "Team 3": 300})

    def test_exact_rank_beats_nearby_guesses(self):
        app = self.open_bonus(
            {"question": "Rank?", "answer": "6", "scoring": "closest_rank"},
            {"Team 1": 800, "Team 2": 500, "Team 3": 400},
        )
        for index in range(3):
            app.number_input(key=f"bonus_wager_{index}").set_value(100)
        next(button for button in app.button if button.label == "LOCK WAGERS & REVEAL QUESTION").click().run()
        for index, answer in enumerate(("5", "6", "7")):
            app.text_input(key=f"bonus_answer_{index}").set_value(answer)
        next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
        self.assertEqual(app.session_state.scores, {"Team 1": 700, "Team 2": 600, "Team 3": 300})

    def test_existing_round_without_scoring_field_uses_exact_answers(self):
        app = self.open_bonus({"question": "Which planet?", "answer": "Earth"})
        del app.session_state.bonus_round["question"]["scoring"]
        app.number_input(key="bonus_wager_0").set_value(100)
        next(button for button in app.button if button.label == "LOCK WAGERS & REVEAL QUESTION").click().run()
        for index in range(3):
            app.text_input(key=f"bonus_answer_{index}").set_value("Earth")
        next(button for button in app.button if button.label == "REVEAL RESULTS").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.scores["Team 1"], 900)


if __name__ == "__main__":
    unittest.main()
