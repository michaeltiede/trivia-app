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
