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

To show a picture with a question, save the image in the `data` folder and add an `image` field with its file name:

```json
{
  "category": "2026 Wrapped",
  "question": "Which Knicks player made the winning basket?",
  "image": "my-photo.jpg",
  "options": ["Jalen Brunson", "OG Anunoby"],
```

To have players type their answer instead of picking from a list, leave out `options`. Typed answers ignore capitalization, spaces, and punctuation. Use `accepted_answers` to allow other spellings or nicknames:

```json
{
  "category": "2026 Wrapped",
  "question": "Which Knicks player made the winning basket?",
  "answer": "OG Anunoby",
  "accepted_answers": ["Anunoby", "OG"]
}
```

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

For a "guess the state" mini game, set `mini_game` to `"guess_the_state"`. The clue shows an outline of the US with a random dot. Teams type the state (full name or two-letter abbreviation). State lines appear, with the right state highlighted, once the clue is over:

```json
{
  "category": "Where in the World is Santa?",
  "question": "Santa dropped a present here! Which state is it in?",
  "mini_game": "guess_the_state"
}
```

Use `"guess_the_country"` instead for a globe with a random dot in a random country. Common names count (for example "USA", "UK", "DRC"). Once the clue is over, the map zooms in, country borders appear, and the right country is highlighted.

For a "name them all" question, set `mini_game` to `"list_answers"` and list every correct answer in `answers`. The host types the team's answers one at a time and each is marked ✅ or ❌. A team must name them all to win. After a wrong answer, click **CLEAR FOR STEAL** to wipe the list for the next team. Use `answer_aliases` for other accepted names:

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

For a head-to-head mini game (arm wrestling, rock-paper-scissors, and so on), set `mini_game` to `"challenge"`. The host picks the two teams, then clicks which team won. The winner gets the clue's points; there's also a **NO WINNER** button:

```json
{
  "category": "Hold my Eggnog",
  "question": "ARM WRESTLE! Challenge someone from another team.",
  "mini_game": "challenge",
  "mystery": true
}
```

With `"mystery": true`, the clue shows only a teaser until the teams are picked and the host clicks **REVEAL CHALLENGE**. Use `teaser` to change the teaser text.
