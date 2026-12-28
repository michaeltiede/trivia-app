# Michael's Wild Trivia

A Christmas-themed, team trivia game with a game board, live scores, pictures, music, and mini-games.

**[Play the game](https://xmas-trivia.streamlit.app/)**

![Trivia board with categories, point values, team rankings, and bonus round](board-screenshot.png)

## How to play

1. Select **START GAME**, choose 3–12 teams, enter their names, and save.
2. The team with the closest birthday picks the first clue. Choose a category and point value, then answer the question or follow the challenge instructions.
3. A correct answer earns the clue's points. On most questions, another team can steal after a wrong answer. The host judges responses and manages the turns.
4. Keep playing through the board. Watch the live rankings or open **SCOREBOARD** to see or adjust points.
5. Play the **BONUS ROUND**: each team locks in a wager before seeing the question, then enters a hidden answer. For the birthday question, the closest guess wins its wager; the others lose theirs. If teams tie for closest, each wins its wager. Teams with zero or negative points can wager zero.

For example, a team might choose a $400 clue, answer correctly, and add 400 points to its score. If it misses, another team can try to steal when the clue allows it.

Use **HOW TO PLAY** to revisit the rules. **RESET BOARD** clears played clues and the bonus round but keeps scores; **Reset game** in settings also clears scores.

## Technical details

The app is built with Python, Streamlit, and Plotly. It loads and validates the clue data at startup, groups clues by category, and assigns point values by their position on the board. Streamlit session state keeps the current teams, scores, played clues, and mini-game progress between interactions. There is no persistent game database: a new browser session or a lost session can start a new game.

- [`app.py`](app.py): Streamlit interface, navigation, scoring, and mini-game flows.
- [`data/questions.json`](data/questions.json): board clues and their options, answers, media, and mini-game settings.
- [`data/bonus_question.json`](data/bonus_question.json): bonus question and scoring configuration.
- [`utils/`](utils/): question validation, answer matching, scoring helpers, and geography logic.
- [`tests/`](tests/): automated tests for game logic and app flows.

External images, YouTube videos, and linked games require access to their respective hosts.

### Run locally

Install Python 3.11 or newer. From the project folder, create and activate a virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

On macOS or Linux, use `source .venv/bin/activate` instead of the PowerShell activation command.

Install the dependencies and start the app:

```bash
python -m pip install -r requirements.txt
streamlit run app.py
```

Streamlit opens the app in your browser. To run the tests:

```bash
python -m unittest discover -s tests
```

### Configure questions

Edit `data/questions.json` to customize the board. Standard questions have a category, question, and answer; `options` is optional. Mini-games and manually scored clues use their own fields, described below.

### Configure the bonus round

To configure an exact-answer bonus question, replace the contents of `data/bonus_question.json` with:

```json
{
  "question": "Your bonus question?",
  "answer": "Correct answer",
  "accepted_answers": ["Another accepted answer"]
}
```

`accepted_answers` is optional. Exact answers earn the wager; incorrect answers lose it. For a closest-rank question, set `"scoring": "closest_rank"` and provide the correct rank (1–366) as the answer. Add `"image_url"` with an HTTPS address to display an image after wagers are locked. Leave the file as `{}` until a question is ready. Resetting the board or game also resets the bonus round.

### Question types and media

To show a picture with a question, save the image in the `data` folder and add an `image` field with its file name:

```json
{
  "category": "Santa's 2026 Wrapped",
  "question": "Which Knicks player made the winning basket?",
  "image": "my-photo.jpg",
  "options": ["Jalen Brunson", "OG Anunoby"],
  "answer": "OG Anunoby"
}
```

To have players type their answer instead of picking from a list, leave out `options`. Typed answers ignore capitalization, spaces, and punctuation. Use `accepted_answers` to allow other spellings or nicknames:

```json
{
  "category": "Santa's 2026 Wrapped",
  "question": "Which Knicks player made the winning basket?",
  "answer": "OG Anunoby",
  "accepted_answers": ["Anunoby", "OG"]
}
```

For a music clue, put an MP3, WAV, or OGG file you have permission to use in the `data` folder and add its file name as `"audio"`. Use a neutral file name to avoid giving away the answer. Alternatively, set `"youtube_video_id"` to a YouTube video ID to display a normal YouTube player; the video and its title may reveal the answer. Use either `audio` or `youtube_video_id`, not both.

For an outside game (like WorldGuessr), add a `link` to show a button that opens the site in a new tab, and set `manual_points` to `true`. Instead of an answer, the host types in the points each team earned. The team awarded the most points gets the clue's outline color. Any question can also have a `rules` line, which is shown under the question:

```json
{
  "category": "Where in the World is Santa?",
  "question": "Where in the world is Santa? Open WorldGuessr and find out!",
  "rules": "Each team gets a chance to guess. The closest team gets the points.",
  "link": "https://www.worldguessr.com/",
  "link_label": "OPEN WORLDGUESSR",
  "manual_points": true
}
```

In `rules`, surround text with `**` to highlight it.

For a "guess the state" mini game, set `mini_game` to `"guess_the_state"`. The clue shows an outline of the US with a random dot. Teams type the state (full name or two-letter abbreviation). State lines appear, with the right state highlighted, once the clue is over:

```json
{
  "category": "Where in the World is Santa?",
  "question": "Santa dropped a present here! Which state is it in?",
  "mini_game": "guess_the_state"
}
```

Use `"guess_the_country"` instead for a globe with a random dot in a random country. Common names count (for example "USA", "UK", "DRC"). Once the clue is over, the map zooms in, country borders appear, and the right country is highlighted.

For a timed math clue, set `mini_game` to `"quick_math"`. The selected team has 30 seconds to answer 10 random arithmetic problems correctly. Wrong answers appear in red and the game moves on; if time runs out, another team can steal with a fresh 30 seconds.

For a `"lightning_round"` clue, provide 10 distinct questions in `prompts`. The app shuffles them and starts a 60-second countdown. The host marks each spoken response **Correct** or **Incorrect**; answering all 10 in time with at least 7 correct wins the clue.

To show an image below a lightning-round prompt, add `prompt_images` mapping the exact prompt to an HTTPS image URL. For several labeled images, map the prompt to an object of captions and HTTPS image URLs instead.

For `"naughty_or_nice"`, teams have 90 seconds to negotiate before revealing their choices simultaneously. The host enters those choices and the app applies the scores: all Nice gives each last-place team 1,000; all Naughty takes 1,000 from each first-place team; otherwise each Naughty team gains 300, split as evenly as possible among Nice teams. Any leftover points are taken from Nice teams in team order.

For charades, set `mini_game` to `"charades"` and put the secret prompt in `answer`. The actor reveals and hides the prompt while teammates look away, then starts the 45-second timer. The host clicks **Team guessed correctly** before time runs out to award the clue's points.

For a "name them all" question, set `mini_game` to `"list_answers"` and list every correct answer in `answers`. The host types the team's answers one at a time and each is marked ✅ or ❌. By default, a team must name them all to win; set `required_answer_count` if any N correct answers are enough. After a wrong answer, click **CLEAR FOR STEAL** to wipe the list for the next team. Use `answer_aliases` for other accepted names:

```json
{
  "category": "Where in the World is Santa?",
  "question": "List the 7 countries that start with the letter U",
  "mini_game": "list_answers",
  "answers": ["Uganda", "Ukraine", "United Arab Emirates", "United Kingdom", "United States", "Uruguay", "Uzbekistan"],
  "answer_aliases": { "United States": ["USA", "US"] }
}
```

Add `answer_images` to show a picture of each answer as soon as it's named (and all of them at the end). Put the pictures in the `data` folder:

```json
"answer_images": { "Benedict Cumberbatch": "cumberbatch.webp", "Tom Hiddleston": "hiddleston.webp" }
```

To show all answer pictures before guessing, add an `answer_image_captions` list in the same order as `answers`. The captions appear under each picture with its rank number; answer names stay hidden until the list game ends.

For example, this lets a team win after naming any five answers:

```json
"required_answer_count": 5
```

For a head-to-head mini game (arm wrestling, rock-paper-scissors, and so on), set `mini_game` to `"challenge"`. The host picks the two teams, then clicks which team won. The winner gets the clue's points; there's also a **NO WINNER** button:

```json
{
  "category": "Hold my Eggnog",
  "question": "ARM WRESTLE! Challenge someone from another team.",
  "mini_game": "challenge",
  "mystery": true
}
```

With `"mystery": true`, the clue shows only a teaser until the teams are picked and the host clicks **REVEAL CHALLENGE**. The question, rules, and any link remain hidden until then. Use `teaser` to change the teaser text.

Add `"timer_seconds": 30` to a challenge to show a countdown. After starting it, the host selects the winner; when time expires, the app prompts the host to choose a winner.
