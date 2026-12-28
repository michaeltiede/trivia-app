import unittest
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import load_questions


class WelcomePageTests(unittest.TestCase):
    def test_welcome_shows_rules_and_opens_board(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.page, "welcome")
        self.assertTrue(any("Categories" == item.value for item in app.subheader))
        self.assertTrue(any("How to play" == item.value for item in app.subheader))
        rules = next(item.value for item in app.markdown if 'class="welcome-rules"' in item.value)
        for text in ("counter-clockwise", "Pick again!", "Most questions allow steals.",
                     "Fastest hand up", "the judge decides", "No cheating!", "next team in turn order picks",
                     "not the stealing team", "Tough luck!", "This game has no rules."):
            self.assertIn(text, rules)
        self.assertIn("<strong>Steals:</strong>", rules)
        self.assertIn("<strong>Losing Points:</strong>", rules)
        self.assertIn("Judge Lauren may take points and leave coal", rules)
        self.assertIn("Don't spoil the game for others!", rules)
        self.assertLess(rules.index("<strong>Losing Points:</strong>"), rules.index("<strong>Remember:</strong>"))
        categories = next(item.value for item in app.markdown if 'class="welcome-categories"' in item.value)
        descriptions = (
            "<strong>Santa&#x27;s 2026 Wrapped</strong> — Year in review.",
            "<strong>Hold my Eggnog</strong> — Mini-games and Challenges.",
            "<strong>Where in the World is Santa?</strong> — Geography.",
            "<strong>Elves&#x27; Workshop Playlist</strong> — Music.",
            "<strong>Yule Learn Something</strong> — Science and History.",
            "<strong>Mrs. Claus is Drunk</strong> — Wild-card and Crazy Questions!",
        )
        self.assertTrue(all(text in categories for text in descriptions))
        self.assertFalse(any(button.key and button.key.startswith("clue_") for button in app.button))
        app.button(key="start_game").click().run()
        self.assertEqual(app.session_state.page, "setup")
        app.number_input[0].set_value(4).run()
        app.text_input(key="team_setting_0").set_value("The Snowballs")
        app.text_input(key="team_setting_3").set_value("Team Frost")
        app.button(key="save_teams").click().run()
        self.assertEqual(app.session_state.page, "board")
        self.assertEqual(app.session_state.teams, ["The Snowballs", "Team 2", "Team 3", "Team Frost"])
        self.assertIn("The Snowballs", app.session_state.scores)
        self.assertIsNotNone(app.button(key="clue_6_4"))

    def test_category_names_are_escaped(self):
        questions = load_questions()
        questions[0]["category"] = "<img src=x>"
        with patch("utils.game_logic.load_questions", return_value=questions):
            app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        categories = next(item.value for item in app.markdown if 'class="welcome-categories"' in item.value)
        self.assertIn("&lt;img src=x&gt;", categories)
        self.assertNotIn("<img src=x>", categories)

    def test_category_rename_preserves_existing_clue_state(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        app.session_state.used.add("2026 Wrapped_0")
        app.session_state.winner_by_clue["2026 Wrapped_0"] = "Team 1"
        app.session_state.selected_question = {
            "category": "2026 Wrapped",
            "index": 0,
            "id": "2026 Wrapped_0",
            "value": 200,
        }
        app.session_state.page = "question"
        app.run()
        self.assertFalse(app.exception)
        self.assertIn("Santa's 2026 Wrapped_0", app.session_state.used)
        self.assertNotIn("2026 Wrapped_0", app.session_state.used)
        self.assertEqual(app.session_state.winner_by_clue["Santa's 2026 Wrapped_0"], "Team 1")
        self.assertEqual(app.session_state.selected_question["category"], "Santa's 2026 Wrapped")
        self.assertEqual(app.session_state.selected_question["id"], "Santa's 2026 Wrapped_0")

    def test_returning_to_welcome_preserves_game_state(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.session_state.scores["Team 1"] = 800
        app.session_state.used.add("Santa's 2026 Wrapped_0")
        app.button(key="nav_welcome").click().run()
        self.assertEqual(app.session_state.page, "welcome")
        self.assertTrue(any('class="welcome-rules"' in item.value for item in app.markdown))
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        self.assertEqual(app.session_state.scores["Team 1"], 800)
        self.assertTrue(app.button(key="clue_1_0").disabled)

    def test_saving_regular_settings_stays_on_settings(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py")).run()
        next(button for button in app.button if button.label == "GAME SETTINGS").click().run()
        app.button(key="save_teams").click().run()
        self.assertEqual(app.session_state.page, "settings")


if __name__ == "__main__":
    unittest.main()
