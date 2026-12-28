import json
import tempfile
import unittest
import wave
from pathlib import Path
from unittest.mock import patch

from streamlit.testing.v1 import AppTest

from utils.game_logic import is_correct, load_questions


class MusicClueTests(unittest.TestCase):
    def test_audio_file_validation(self):
        question = {
            "category": "Test",
            "question": "Name the song.",
            "answer": "Example",
            "audio": "clue.mp3",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            for name in ("clue.mp3", "../clue.mp3", "clue.txt"):
                with self.subTest(name=name), patch("utils.game_logic.QUESTIONS_FILE", path):
                    question["audio"] = name
                    path.write_text(json.dumps([question]), encoding="utf-8")
                    if name == "clue.mp3":
                        self.assertEqual(load_questions()[0]["audio"], name)
                    else:
                        with self.assertRaises(ValueError):
                            load_questions()

    def test_music_clue_accepts_raye(self):
        questions = load_questions()
        clue = next(q for q in questions if q.get("youtube_video_id") == "oIv_Y2RPQ_A")
        self.assertTrue(is_correct(clue, "raye"))
        self.assertFalse(is_correct(clue, "Olivia Dean"))

    def test_audio_player_and_missing_file_warning(self):
        questions = load_questions()
        clue = next(q for q in questions if q.get("youtube_video_id") == "oIv_Y2RPQ_A")
        del clue["youtube_video_id"]
        clue["audio"] = "test.wav"
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        with tempfile.TemporaryDirectory() as temp_dir:
            audio_path = Path(temp_dir) / "test.wav"
            with patch("utils.game_logic.DATA_DIR", Path(temp_dir)), patch(
                "utils.game_logic.load_questions", return_value=questions
            ):
                app = AppTest.from_file(str(app_path), default_timeout=15).run()
                app.button(key="start_game").click().run()
                app.button(key="save_teams").click().run()
                app.button(key="clue_4_0").click().run()
                self.assertTrue(any("Audio file is missing" in item.value for item in app.warning))

                with wave.open(str(audio_path), "wb") as audio_file:
                    audio_file.setnchannels(1)
                    audio_file.setsampwidth(2)
                    audio_file.setframerate(8000)
                    audio_file.writeframes(b"\x00\x00" * 800)
                app.run()
                self.assertFalse(app.exception)
                self.assertEqual(len(app.get("audio")), 1)
                self.assertFalse(app.warning)

    def test_youtube_player_is_displayed(self):
        app_path = Path(__file__).resolve().parent.parent / "app.py"
        app = AppTest.from_file(str(app_path), default_timeout=15).run()
        app.button(key="start_game").click().run()
        app.button(key="save_teams").click().run()
        app.button(key="clue_4_0").click().run()
        self.assertFalse(app.exception)
        videos = app.get("video")
        self.assertEqual(len(videos), 1)
        self.assertIn("oIv_Y2RPQ_A", videos[0].proto.url)
        self.assertEqual(videos[0].proto.width_config.pixel_width, 360)
        self.assertFalse(any(item.label == "Watch on YouTube" for item in app.get("link_button")))

    def test_invalid_youtube_video_id_is_rejected(self):
        question = {
            "category": "Test",
            "question": "Name the song.",
            "answer": "Example",
            "youtube_video_id": "invalid",
        }
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "questions.json"
            path.write_text(json.dumps([question]), encoding="utf-8")
            with patch("utils.game_logic.QUESTIONS_FILE", path):
                with self.assertRaises(ValueError):
                    load_questions()


if __name__ == "__main__":
    unittest.main()
