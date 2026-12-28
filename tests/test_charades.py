import json
import tempfile
import unittest
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import load_questions


CLUE_ID = "Hold my Eggnog_3"
PROMPT = "Untangling Christmas lights while wearing oven mitts"


class CharadesTests(unittest.TestCase):
    def start_game(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_2_3").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.info)
        app.selectbox(key=f"charades_team_{CLUE_ID}").select("Team 2").run()
        next(button for button in app.button if button.label == "Show secret prompt").click().run()
        self.assertEqual(app.info[0].value, PROMPT)
        next(button for button in app.button if button.label == "Hide prompt").click().run()
        self.assertFalse(app.info)
        next(button for button in app.button if button.label == "Start 45 seconds").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(app.info)
        return app

    def test_correct_guess_awards_points_once(self):
        app = self.start_game()
        game = app.session_state.charades_games[CLUE_ID]
        self.assertGreater(game["deadline"] - monotonic(), 35)
        self.assertLessEqual(game["deadline"] - monotonic(), 45)
        next(button for button in app.button if button.label == "Team guessed correctly").click().run()
        self.assertEqual(game["status"], "won")
        self.assertEqual(app.session_state.scores["Team 2"], 800)
        self.assertIn(CLUE_ID, app.session_state.used)
        app.run()
        self.assertEqual(app.session_state.scores["Team 2"], 800)

    def test_timeout_awards_nothing_and_reset_clears_state(self):
        app = self.start_game()
        game = app.session_state.charades_games[CLUE_ID]
        game["deadline"] = 0
        app.run()
        self.assertEqual(game["status"], "timeout")
        self.assertEqual(app.session_state.scores["Team 2"], 0)
        self.assertIn(CLUE_ID, app.session_state.used)
        self.assertFalse(any(button.label == "Team guessed correctly" for button in app.button))
        app.query_params["reset_board"] = "1"
        app.run()
        self.assertEqual(app.session_state.charades_games, {})

    def test_charades_requires_a_prompt(self):
        question = {"category": "Test", "question": "Act it out", "mini_game": "charades"}
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            path.write_text(json.dumps([question]), encoding="utf-8")
            with patch("utils.game_logic.QUESTIONS_FILE", path):
                with self.assertRaisesRegex(ValueError, "charades requires an answer"):
                    load_questions()


if __name__ == "__main__":
    unittest.main()
