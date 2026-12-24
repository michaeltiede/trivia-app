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
  "answer": "OG Anunoby"
}
```
