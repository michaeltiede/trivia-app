import unittest
from pathlib import Path
from time import monotonic

from streamlit.testing.v1 import AppTest

from utils.game_logic import naughty_or_nice_changes


CLUE_ID = "Mrs. Claus is Drunk_4"


class NaughtyOrNiceScoringTests(unittest.TestCase):
    def test_all_nice_rewards_every_last_place_team(self):
        scores = {"A": 1000, "B": 500, "C": 500}
        choices = {team: "Nice" for team in scores}
        self.assertEqual(naughty_or_nice_changes(scores, choices), {"A": 0, "B": 1000, "C": 1000})

    def test_all_naughty_penalizes_every_first_place_team(self):
        scores = {"A": 1000, "B": 1000, "C": 500}
        choices = {team: "Naughty" for team in scores}
        self.assertEqual(naughty_or_nice_changes(scores, choices), {"A": -1000, "B": -1000, "C": 0})

    def test_mixed_splits_stolen_points_in_team_order(self):
        scores = {team: 0 for team in ("A", "B", "C", "D", "E", "F", "G", "H")}
        choices = {team: "Nice" for team in scores}
        choices["H"] = "Naughty"
        changes = naughty_or_nice_changes(scores, choices)
        self.assertEqual(changes, {"A": -43, "B": -43, "C": -43, "D": -43, "E": -43, "F": -43, "G": -42, "H": 300})
        self.assertEqual(sum(changes.values()), 0)

    def test_multiple_naughty_teams_each_receive_300(self):
        scores = {team: 0 for team in ("A", "B", "C", "D", "E")}
        choices = {"A": "Naughty", "B": "Nice", "C": "Naughty", "D": "Nice", "E": "Nice"}
        self.assertEqual(naughty_or_nice_changes(scores, choices), {"A": 300, "B": -200, "C": 300, "D": -200, "E": -200})

    def test_missing_or_invalid_choices_are_rejected(self):
        for choices in ({"A": "Nice"}, {"A": "Nice", "B": "Maybe"}):
            with self.subTest(choices=choices), self.assertRaises(ValueError):
                naughty_or_nice_changes({"A": 0, "B": 0}, choices)


class NaughtyOrNiceAppTests(unittest.TestCase):
    def start_game(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=15).run()
        app.session_state.scores = {"Team 1": 1000, "Team 2": 500, "Team 3": 500}
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_6_4").click().run()
        self.assertFalse(app.exception)
        rules = next(item.value for item in app.markdown if "RULES:" in item.value)
        self.assertIn("<br><mark", rules)
        self.assertIn("1,000.<br><mark", rules)
        self.assertIn("Mixed:</mark>", rules)
        next(button for button in app.button if button.label == "Start 90 seconds").click().run()
        game = app.session_state.naughty_or_nice_games[CLUE_ID]
        self.assertGreater(game["deadline"] - monotonic(), 85)
        self.assertLessEqual(game["deadline"] - monotonic(), 90)
        self.assertFalse(app.radio)
        game["deadline"] = 0
        app.run()
        self.assertFalse(app.exception)
        self.assertEqual(game["status"], "reveal")
        return app

    def test_mixed_reveal_requires_all_choices_and_scores_once(self):
        app = self.start_game()
        app.radio(key=f"naughty_or_nice_{CLUE_ID}_0").set_value("Naughty")
        next(button for button in app.button if button.label == "Apply scores").click().run()
        self.assertTrue(any("every team" in warning.value for warning in app.warning))
        self.assertEqual(app.session_state.scores, {"Team 1": 1000, "Team 2": 500, "Team 3": 500})
        app.radio(key=f"naughty_or_nice_{CLUE_ID}_1").set_value("Nice")
        app.radio(key=f"naughty_or_nice_{CLUE_ID}_2").set_value("Nice")
        next(button for button in app.button if button.label == "Apply scores").click().run()
        self.assertFalse(app.exception)
        self.assertEqual(app.session_state.scores, {"Team 1": 1300, "Team 2": 350, "Team 3": 350})
        self.assertIn(CLUE_ID, app.session_state.used)
        self.assertFalse(app.radio)
        app.run()
        self.assertEqual(app.session_state.scores, {"Team 1": 1300, "Team 2": 350, "Team 3": 350})
        app.query_params["reset_board"] = "1"
        app.run()
        self.assertEqual(app.session_state.naughty_or_nice_games, {})

    def test_teams_changed_during_round_require_restart(self):
        app = self.start_game()
        app.session_state.teams = ["Team 1", "Team 2", "New team"]
        app.run()
        self.assertTrue(any("teams changed" in warning.value for warning in app.warning))
        self.assertFalse(app.radio)
        next(button for button in app.button if button.label == "Restart discussion").click().run()
        self.assertEqual(app.session_state.naughty_or_nice_games[CLUE_ID]["status"], "ready")

    def test_unanimous_reveals_apply_to_all_tied_teams(self):
        for choice, expected in (
            ("Nice", {"Team 1": 1000, "Team 2": 1500, "Team 3": 1500}),
            ("Naughty", {"Team 1": 0, "Team 2": 500, "Team 3": 500}),
        ):
            with self.subTest(choice=choice):
                app = self.start_game()
                for index in range(3):
                    app.radio(key=f"naughty_or_nice_{CLUE_ID}_{index}").set_value(choice)
                next(button for button in app.button if button.label == "Apply scores").click().run()
                self.assertFalse(app.exception)
                self.assertEqual(app.session_state.scores, expected)


if __name__ == "__main__":
    unittest.main()
