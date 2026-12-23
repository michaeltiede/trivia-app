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

Streamlit opens the app in your browser. The quiz includes five sample questions stored in `data/questions.json`. Each question has a category, question, list of options, and correct answer. Add or edit entries there to customize the quiz.
