import json
import tempfile
import unittest
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import load_questions


CLUE_ID = "Hold my Eggnog_4"


class ChallengeTimerTests(unittest.TestCase):
    def test_worldguessr_mystery_reveals_then_awards_the_winner(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_3_4").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("MYSTERY CHALLENGE" in item.value for item in app.subheader))
        self.assertFalse(any("WORLDGUESSR" in item.value for item in app.subheader))
        self.assertFalse(app.get("link_button"))
        self.assertFalse(any("closest guess" in item.value for item in app.markdown))
        self.assertFalse(any(button.label.endswith("WINS") for button in app.button))

        clue_id = "Where in the World is Santa?_4"
        app.selectbox(key=f"challenger_{clue_id}").select("Team 2").run()
        app.selectbox(key=f"opponent_{clue_id}").select("Team 3").run()
        next(button for button in app.button if button.label == "REVEAL CHALLENGE").click().run()

        self.assertFalse(app.exception)
        self.assertTrue(any("WORLDGUESSR SHOWDOWN" in item.value for item in app.subheader))
        self.assertTrue(any("closest guess" in item.value for item in app.markdown))
        self.assertEqual(app.get("link_button")[0].label, "OPEN WORLDGUESSR")
        next(button for button in app.button if button.label == "Team 3 WINS").click().run()
        self.assertEqual(app.session_state.scores["Team 3"], 1000)
        self.assertEqual(app.session_state.scores["Team 2"], 0)
        self.assertIn(clue_id, app.session_state.used)
        app.run()
        self.assertEqual(app.session_state.scores["Team 3"], 1000)

    def start_challenge(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_2_4").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(any(button.label.endswith("WINS") for button in app.button))
        next(button for button in app.button if button.label == "Start 30 seconds").click().run()
        self.assertFalse(app.exception)
        state = app.session_state.challenge_results[CLUE_ID]
        self.assertGreater(state["deadline"] - monotonic(), 20)
        self.assertLessEqual(state["deadline"] - monotonic(), 30)
        return app

    def test_challenger_can_win_before_timeout(self):
        app = self.start_challenge()
        next(button for button in app.button if button.label == "Team 1 WINS").click().run()
        self.assertEqual(app.session_state.scores["Team 1"], 1000)
        self.assertIn(CLUE_ID, app.session_state.used)
        app.run()
        self.assertEqual(app.session_state.scores["Team 1"], 1000)

    def test_timeout_prompts_host_to_select_winner(self):
        app = self.start_challenge()
        state = app.session_state.challenge_results[CLUE_ID]
        state["deadline"] = 0
        app.run()
        self.assertTrue(state["timed_out"])
        self.assertTrue(any("Time's up" in warning.value for warning in app.warning))
        self.assertEqual(sum(app.session_state.scores.values()), 0)
        next(button for button in app.button if button.label == "Team 2 WINS").click().run()
        self.assertEqual(app.session_state.scores["Team 2"], 1000)
        self.assertIn(CLUE_ID, app.session_state.used)

    def test_timer_validation(self):
        question = {"category": "Test", "question": "Challenge", "mini_game": "challenge"}
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            with patch("utils.game_logic.QUESTIONS_FILE", path):
                for value in (0, -1, True, "30"):
                    with self.subTest(value=value):
                        path.write_text(json.dumps([{**question, "timer_seconds": value}]), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "timer_seconds"):
                            load_questions()
                path.write_text(json.dumps([{"category": "Test", "question": "Test", "answer": "A", "timer_seconds": 30}]), encoding="utf-8")
                with self.assertRaisesRegex(ValueError, "timer_seconds"):
                    load_questions()


if __name__ == "__main__":
    unittest.main()
