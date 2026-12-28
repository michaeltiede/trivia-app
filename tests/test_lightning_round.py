import json
import tempfile
import unittest
from pathlib import Path
from time import monotonic
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import load_questions


CLUE_ID = "Mrs. Claus is Drunk_3"


class LightningRoundTests(unittest.TestCase):
    def start_game(self):
        app = AppTest.from_file(str(Path(__file__).resolve().parent.parent / "app.py"), default_timeout=15).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_6_3").click().run()
        self.assertFalse(app.exception)
        self.assertTrue(any(
            "<mark " in item.value
            and "Opinions count; make sure you say the correct one!</mark>" in item.value
            for item in app.markdown
        ))
        app.selectbox(key=f"lightning_team_{CLUE_ID}").select("Team 2").run()
        next(button for button in app.button if button.label == "Start 60 seconds").click().run()
        self.assertFalse(app.exception)
        self.assertFalse(any("RULES:" in item.value for item in app.markdown))
        return app

    def test_seven_correct_wins_and_shows_results(self):
        app = self.start_game()
        game = app.session_state.lightning_games[CLUE_ID]
        prompts = next(q["prompts"] for q in load_questions() if q.get("mini_game") == "lightning_round")
        self.assertCountEqual(game["prompts"], prompts)
        self.assertGreater(game["deadline"] - monotonic(), 55)
        self.assertLessEqual(game["deadline"] - monotonic(), 60)
        for index in range(10):
            self.assertEqual(game["index"], index)
            self.assertTrue(any(item.value == game["prompts"][index] for item in app.subheader))
            label = "Correct" if index < 7 else "Incorrect"
            next(button for button in app.button if button.label == label).click().run()
            self.assertFalse(app.exception)
            self.assertTrue(any(("✅" if index < 7 else "❌") in item.value for item in app.markdown))
            if index < 9:
                self.assertEqual(app.session_state.scores["Team 2"], 0)
        self.assertEqual(game["status"], "won")
        self.assertEqual(app.session_state.scores["Team 2"], 800)
        self.assertIn(CLUE_ID, app.session_state.used)
        self.assertTrue(any("RULES:" in item.value for item in app.markdown))
        app.run()
        self.assertEqual(app.session_state.scores["Team 2"], 800)

    def test_six_correct_does_not_win(self):
        app = self.start_game()
        for index in range(10):
            label = "Correct" if index < 6 else "Incorrect"
            next(button for button in app.button if button.label == label).click().run()
        self.assertEqual(app.session_state.lightning_games[CLUE_ID]["status"], "lost")
        self.assertEqual(app.session_state.scores["Team 2"], 0)
        self.assertIn(CLUE_ID, app.session_state.used)

    def test_pictures_appear_only_with_matching_prompts(self):
        app = self.start_game()
        game = app.session_state.lightning_games[CLUE_ID]
        image_prompt = next(prompt for prompt in game["prompts"] if "DON'T LOOK!" in prompt)
        image_index = game["prompts"].index(image_prompt)
        game["index"] = image_index
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertIn("encrypted-tbn0.gstatic.com", images[0].proto.imgs[0].url)
        elements = list(app)
        prompt_position = next(i for i, item in enumerate(elements) if item.type == "subheader" and item.value == image_prompt)
        image_position = next(i for i, item in enumerate(elements) if item.type == "image")
        self.assertLess(prompt_position, image_position)
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "Billy Mays" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://thumb.wikimedia.org/wikipedia/commons/thumb/f/fa/Billy_Mays_Portrait_Cropped.jpg/500px-Billy_Mays_Portrait_Cropped.jpg?utm_source=en.wikipedia.org&utm_campaign=parser&utm_content=thumbnail",
        )
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "Dwayne" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcSiMRdgqGSkezojmia2C6PrYxRAJnz4Tfk7tLbKbhBUOw&s=10",
        )
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "Eeyore" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQIgzqtsIuR7A1nsr5MBYanPzKs1GLXDh21_59lP5ycFg&s=10",
        )
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "Raccoons" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0].proto.imgs[0].url, "https://i.ytimg.com/vi/YOTTnXxBVnc/sddefault.jpg")
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "Ligma" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRHDZx9BZltL33sIuh-7Z-_tpjyALJMx-KIBHMH6HJrZQ&s=10",
        )
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "plane" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcQGE5PT0APwAWQSGv5wWg_2j7xrFLeNHB21J1kK9OLLnw&s=10",
        )
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if "holiday food" in prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 1)
        self.assertEqual(
            images[0].proto.imgs[0].url,
            "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcStlSqKsXLVDnUXh7ZZqbOlR1jJHDl4boZcj4Uxde_X8g&s=10",
        )
        image_prompts = next(q["prompt_images"] for q in load_questions() if q.get("mini_game") == "lightning_round")
        game["index"] = next(i for i, prompt in enumerate(game["prompts"]) if prompt not in image_prompts)
        app.run()
        self.assertFalse(app.get("image"))

    def test_kiss_marry_kill_shows_labeled_images(self):
        app = self.start_game()
        game = app.session_state.lightning_games[CLUE_ID]
        question = next(q for q in load_questions() if q.get("mini_game") == "lightning_round")
        prompt = next(prompt for prompt in question["prompts"] if "Kiss, Marry, Kill" in prompt)
        self.assertIn(":blue-background[Kiss, Marry, Kill]", prompt)
        self.assertTrue(all(f":yellow[{name}]" in prompt for name in ("Bob Ross", "Bob the Minion", "Bob the Builder")))
        game["index"] = game["prompts"].index(prompt)
        app.run()
        self.assertFalse(app.exception)
        images = app.get("image")
        self.assertEqual(len(images), 3)
        self.assertEqual(
            [(image.proto.imgs[0].caption, image.proto.imgs[0].url) for image in images],
            list(question["prompt_images"][prompt].items()),
        )
        self.assertTrue(any(button.label == "Correct" for button in app.button))
        self.assertTrue(any(button.label == "Incorrect" for button in app.button))

    def test_each_prompt_highlights_important_text(self):
        question = next(q for q in load_questions() if q.get("mini_game") == "lightning_round")
        for prompt in question["prompts"]:
            with self.subTest(prompt=prompt):
                self.assertIn(":yellow[", prompt)

    def test_timeout_marks_clue_used_without_points_and_reset_clears_state(self):
        app = self.start_game()
        game = app.session_state.lightning_games[CLUE_ID]
        next(button for button in app.button if button.label == "Correct").click().run()
        game["deadline"] = 0
        app.run()
        self.assertEqual(game["status"], "timeout")
        self.assertEqual(game["index"], 1)
        self.assertEqual(app.session_state.scores["Team 2"], 0)
        self.assertIn(CLUE_ID, app.session_state.used)
        app.query_params["reset_board"] = "1"
        app.run()
        self.assertEqual(app.session_state.lightning_games, {})

    def test_invalid_prompts_are_rejected(self):
        question = {"category": "Test", "question": "Round", "mini_game": "lightning_round"}
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            with patch("utils.game_logic.QUESTIONS_FILE", path):
                for prompts in ([], ["same"] * 10, [str(i) for i in range(9)] + [""]):
                    with self.subTest(prompts=prompts):
                        path.write_text(json.dumps([{**question, "prompts": prompts}]), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "10 distinct"):
                            load_questions()

    def test_invalid_prompt_images_are_rejected(self):
        question = {
            "category": "Test",
            "question": "Round",
            "mini_game": "lightning_round",
            "prompts": [str(i) for i in range(10)],
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            with patch("utils.game_logic.QUESTIONS_FILE", path):
                for images in (
                    {"missing": "https://example.com/image.jpg"},
                    {"0": "../image.jpg"},
                    {"0": {}},
                    {"0": {"": "https://example.com/image.jpg"}},
                    {"0": {"Name": "../image.jpg"}},
                ):
                    with self.subTest(images=images):
                        path.write_text(json.dumps([{**question, "prompt_images": images}]), encoding="utf-8")
                        with self.assertRaisesRegex(ValueError, "prompt_images"):
                            load_questions()


if __name__ == "__main__":
    unittest.main()
