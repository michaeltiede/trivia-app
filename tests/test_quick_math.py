import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import random_math_problem


CLUE_ID = "Hold my Eggnog_1"


class QuickMathTests(unittest.TestCase):
    def test_problems_have_correct_integer_answers(self):
        for operation in ("+", "-", "×", "÷"):
            with self.subTest(operation=operation), patch(
                "utils.game_logic.random.choice", return_value=operation
            ):
                for _ in range(50):
                    problem, answer = random_math_problem()
                    left, _, right = problem.split()
                    left, right = int(left), int(right)
                    if operation == "+":
                        self.assertEqual(answer, left + right)
                    elif operation == "-":
                        self.assertEqual(answer, left - right)
                        self.assertGreaterEqual(answer, 0)
                    elif operation == "×":
                        self.assertEqual(answer, left * right)
                    else:
                        self.assertNotEqual(right, 0)
                        self.assertEqual(left, right * answer)

    def start_game(self):
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        app = AppTest.from_file(str(app_path), default_timeout=15).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_2_1").click().run()
        self.assertIn("10 correct in 30 seconds", app.subheader[0].value)
        next(button for button in app.button if button.label == "Start 30 seconds").click().run()
        self.assertFalse(app.exception)
        return app

    def submit(self, app, value):
        app.text_input(key=f"math_answer_{CLUE_ID}").set_value(str(value))
        next(button for button in app.button if button.label == "Submit").click().run()
        self.assertFalse(app.exception)

    def test_wrong_and_correct_answers_then_win(self):
        app = self.start_game()
        game = app.session_state.math_games[CLUE_ID]
        game["problem"] = ("2 + 2", 4)
        self.submit(app, 3)
        self.assertEqual(game["correct"], 0)
        self.assertFalse(game["history"][-1][2])
        self.assertTrue(any(":red[2 + 2 = 3" in item.value for item in app.markdown))

        game["problem"] = ("2 + 2", 4)
        self.submit(app, 4)
        self.assertEqual(game["correct"], 1)
        self.assertTrue(any(":green[2 + 2 = 4" in item.value for item in app.markdown))

        game["correct"] = 9
        game["problem"] = ("2 + 2", 4)
        self.submit(app, 4)
        self.assertEqual(game["status"], "won")
        self.assertEqual(app.session_state.scores["Team 1"], 400)
        self.assertIn(CLUE_ID, app.session_state.used)

    def test_timeout_offers_a_fresh_steal(self):
        app = self.start_game()
        game = app.session_state.math_games[CLUE_ID]
        game["correct"] = 3
        game["deadline"] = 0
        app.run()
        self.assertEqual(game["status"], "timeout")
        self.assertEqual(app.selectbox[0].options, ["Team 2", "Team 3"])
        self.assertNotIn(CLUE_ID, app.session_state.used)

        next(button for button in app.button if button.label == "Start 30 seconds").click().run()
        self.assertEqual(game["team"], "Team 2")
        self.assertEqual(game["correct"], 0)
        self.assertEqual(game["history"], [])

        game["deadline"] = 0
        app.run()
        next(button for button in app.button if button.label == "Start 30 seconds").click().run()
        self.assertEqual(game["team"], "Team 3")
        game["deadline"] = 0
        app.run()
        self.assertEqual(game["status"], "none")
        self.assertIn(CLUE_ID, app.session_state.used)
        self.assertTrue(all(score == 0 for score in app.session_state.scores.values()))


if __name__ == "__main__":
    unittest.main()
