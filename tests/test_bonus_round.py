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

    def open_bonus(self, question):
        self.bonus_file.write_text(json.dumps(question), encoding="utf-8")
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=15).run()
        app.session_state.scores = {"Team 1": 800, "Team 2": 300, "Team 3": -100}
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


if __name__ == "__main__":
    unittest.main()
