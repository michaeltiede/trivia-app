# Trivia Time

A simple trivia quiz built with Streamlit.

## Run locally

From the project folder, activate the virtual environment and install the dependency:

```bash
source .venv/Scripts/activate
python -m pip install -r requirements.txt
```

Start the app:

```bash
streamlit run app.py
```

Streamlit opens the app in your browser. Questions are stored in `data/questions.json`. Each question has a category, question, list of options, and correct answer. Add or edit entries there to customize the quiz.

New sessions begin on a welcome page with the rules, categories, and question types. Select **START GAME**, set up the teams, and save them to open the board. Select **HOW TO PLAY** at any time to return to the welcome page without resetting scores.

The board's **BONUS ROUND** lets each team wager up to its current score before the question is revealed. Teams with zero or negative scores can wager zero. For the birthday clue, each team enters a rank from 1 to 366. The closest team wins its wager and all others lose theirs; if teams tie for closest, each tied team wins its wager.

To configure an exact-answer bonus question, replace the contents of `data/bonus_question.json` with:

```json
{
  "question": "Your bonus question?",
  "answer": "Correct answer",
  "accepted_answers": ["Another accepted answer"]
}
```

`accepted_answers` is optional. For a closest-rank question, set `"scoring": "closest_rank"` and provide the correct rank (1–366) as the answer. Add `"image_url"` with an HTTPS address to display an image after wagers are locked. Leave the file as `{}` until a question is ready. Resetting the board or game also resets the bonus round.

To show a picture with a question, save the image in the `data` folder and add an `image` field with its file name:

```json
{
  "category": "Santa's 2026 Wrapped",
  "question": "Which Knicks player made the winning basket?",
  "image": "my-photo.jpg",
  "options": ["Jalen Brunson", "OG Anunoby"],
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
