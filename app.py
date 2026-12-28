from collections import defaultdict
import json
from math import ceil
from random import sample
import re
from time import monotonic

import plotly.graph_objects as go
import streamlit as st
from html import escape

from utils.game_logic import (
    DATA_DIR,
    is_correct,
    list_game_is_complete,
    load_questions,
    match_list_answer,
    naughty_or_nice_changes,
    random_math_problem,
)
from utils.us_states import random_state_point
from utils.world_countries import random_country_point


st.set_page_config(page_title="Jeopardy", layout="wide")

QUESTIONS = load_questions()
questions_by_category = defaultdict(list)
for question in QUESTIONS:
    questions_by_category[question["category"]].append(question)

categories = list(questions_by_category)

if "teams" not in st.session_state:
    st.session_state.teams = ["Team 1", "Team 2", "Team 3"]
if "scores" not in st.session_state:
    st.session_state.scores = {team: 0 for team in st.session_state.teams}
if "used" not in st.session_state:
    st.session_state.used = set()
if "winner_by_clue" not in st.session_state:
    st.session_state.winner_by_clue = {}

TEAM_COLORS = [
    "#FF4D4D", "#50C878", "#B57EDC", "#54A0FF", "#FF9F43",
    "#79E2FF", "#FFD84D", "#FD79A8", "#F7F9FF", "#A3CB38",
    "#E17055", "#D63031",
]

def get_team_color(team: str) -> str:
    if team not in st.session_state.teams:
        return "#FFFFFF"
    team_index = st.session_state.teams.index(team)
    return TEAM_COLORS[team_index % len(TEAM_COLORS)]


def answer_input(question, label: str, key: str | None = None) -> str | None:
    """Radio buttons for multiple-choice questions, a text box for typed-answer questions."""
    if "options" in question:
        return st.radio(label, question["options"], index=None, key=key)
    typed_answer = st.text_input(label.replace("Choose", "Type"), key=key)
    return typed_answer.strip() or None


def show_question_title(title: str) -> None:
    with st.container(key="question-title"):
        st.subheader(title)


def show_bonus_question(question) -> None:
    show_question_title(question["question"])
    if question.get("image_url"):
        st.image(question["image_url"], width=634, alt="Image for the bonus round question")


def load_bonus_question():
    with (DATA_DIR / "bonus_question.json").open(encoding="utf-8") as file:
        data = json.load(file)
    if data == {}:
        return None
    if (
        not isinstance(data, dict)
        or not isinstance(data.get("question"), str)
        or not data["question"].strip()
        or not isinstance(data.get("answer"), str)
        or not data["answer"].strip()
        or not isinstance(data.get("accepted_answers", []), list)
        or not all(isinstance(answer, str) and answer.strip() for answer in data.get("accepted_answers", []))
    ):
        raise ValueError("Provide a question, an answer, and optional accepted_answers as a list of text.")
    scoring = data.get("scoring", "exact")
    if scoring not in ("exact", "closest_rank"):
        raise ValueError("Bonus scoring must be exact or closest_rank.")
    if scoring == "closest_rank" and (
        not re.fullmatch(r"[0-9]{1,3}", data["answer"].strip())
        or not 1 <= int(data["answer"].strip()) <= 366
    ):
        raise ValueError("The correct rank must be a whole number from 1 to 366.")
    image_url = data.get("image_url")
    if image_url is not None and (
        not isinstance(image_url, str) or not image_url.startswith("https://")
    ):
        raise ValueError("The bonus image URL must start with https://.")
    return {
        "category": "Bonus Round",
        "question": data["question"],
        "answer": data["answer"],
        "accepted_answers": data.get("accepted_answers", []),
        "scoring": scoring,
        "image_url": image_url,
    }


DEFAULT_MYSTERY_TEASER = "MYSTERY CHALLENGE! Pick a player from your team, then pick a team to challenge."

MAP_GAMES = {
    # mini_game: (random point picker, Plotly location mode for highlighting the answer)
    "guess_the_state": (random_state_point, "USA-states"),
    "guess_the_country": (random_country_point, "ISO-3"),
}


def show_map_game(spot: dict, mini_game: str, reveal: bool) -> None:
    """Map with a dot and no borders; when revealed, show borders and highlight the answer."""
    figure = go.Figure()
    if reveal:
        figure.add_trace(
            go.Choropleth(
                locationmode=MAP_GAMES[mini_game][1],
                locations=[spot["code"]],
                z=[1],
                colorscale=[[0, "#FFD84D"], [1, "#FFD84D"]],
                showscale=False,
                marker_line_color="#FFFFFF",
                hoverinfo="skip",
            )
        )
    figure.add_trace(
        go.Scattergeo(
            lon=[spot["lon"]],
            lat=[spot["lat"]],
            mode="markers",
            marker={
                "size": 12 if reveal else 18,
                "color": "#FF2D2D",
                "line": {"width": 2 if reveal else 3, "color": "#FFFFFF"},
            },
            hoverinfo="skip",
        )
    )
    figure.update_geos(
        bgcolor="rgba(0,0,0,0)",
        showland=True,
        landcolor="#2457B8",
        showlakes=False,
        showcoastlines=True,
        coastlinecolor="#FFFFFF",
        showframe=False,
    )
    if mini_game == "guess_the_state":
        # US outline only; state lines are the "subunits" and appear on reveal.
        figure.update_geos(
            scope="usa",
            showcountries=True,
            countrycolor="#FFFFFF",
            showsubunits=reveal,
            subunitcolor="#FFFFFF",
            subunitwidth=1,
        )
    else:
        figure.update_geos(
            showocean=True,
            oceancolor="#071B52",
            showcountries=reveal,
            countrycolor="#FFFFFF",
            countrywidth=1,
        )
        if reveal:
            # Zoom in on a flat map around the dot so even small countries are easy to see.
            # 60° wide x 34° tall matches the chart's shape, so it fills the full width.
            figure.update_geos(
                projection_type="equirectangular",
                lonaxis_range=[spot["lon"] - 30, spot["lon"] + 30],
                lataxis_range=[max(spot["lat"] - 17, -85), min(spot["lat"] + 17, 85)],
            )
        else:
            # A globe turned so the dot faces the viewer, with no country borders.
            figure.update_geos(
                projection_type="orthographic",
                projection_rotation={"lon": spot["lon"], "lat": spot["lat"]},
            )
    figure.update_layout(
        height=460,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        showlegend=False,
    )
    # A static image: no zooming or hover tooltips that could give away the answer.
    st.plotly_chart(figure, config={"staticPlot": True}, theme=None)


def show_answer_images(question, names: list[str]) -> None:
    """Side-by-side pictures (with captions) for the given answers, if the question has them."""
    pictures = [
        (name, DATA_DIR / question["answer_images"][name])
        for name in names
        if name in question.get("answer_images", {})
    ]
    if not pictures:
        return
    # Empty columns on both sides keep the pictures centered.
    columns = st.columns([1] * (len(pictures) + 2))[1:-1]
    for column, (name, path) in zip(columns, pictures):
        with column:
            if path.is_file():
                st.image(str(path), caption=name, width=180)
            else:
                st.warning(f"Picture not found: data\\{path.name}")


def show_ranked_answer_images(question) -> None:
    """Show every answer image in answer order without revealing its name."""
    answers = question["answers"]
    captions = question["answer_image_captions"]
    image_files = question["answer_images"]

    for row_start in range(0, len(answers), 5):
        row_answers = answers[row_start:row_start + 5]
        columns = st.columns(len(row_answers))
        for offset, (column, answer) in enumerate(zip(columns, row_answers)):
            image_path = DATA_DIR / image_files[answer]
            with column:
                if image_path.is_file():
                    caption = f"#{row_start + offset + 1} - {captions[row_start + offset]}"
                    st.image(str(image_path), caption=caption, width=160)
                else:
                    st.warning(f"Picture not found: data\\{image_path.name}")


def render_list_game(question, selected) -> None:
    """A team types answers one at a time until they've named them all or get one wrong."""
    clue_id = selected["id"]
    game = st.session_state.list_games.setdefault(
        clue_id, {"team": None, "guesses": [], "attempted": [], "result": None}
    )
    answers = question["answers"]
    required_answer_count = question.get("required_answer_count", len(answers))
    found = [guess["match"] for guess in game["guesses"] if guess["match"] and not guess["duplicate"]]
    last_guess_wrong = bool(game["guesses"]) and game["guesses"][-1]["match"] is None

    if game["result"] is None:
        if question.get("answer_image_captions"):
            show_ranked_answer_images(question)

        available_teams = [team for team in st.session_state.teams if team not in game["attempted"]]
        if game["attempted"]:
            st.subheader("STEAL")
        if game["team"] is None:
            team_column, _ = st.columns([1, 4])
            with team_column:
                picked_team = st.selectbox(
                    "Stealing team" if game["attempted"] else "Answering team",
                    available_teams,
                    key=f"list_team_{clue_id}_{len(game['attempted'])}",
                )
        else:
            picked_team = game["team"]
            st.markdown(
                f'<div style="font-size:22px; font-weight:800; color:{get_team_color(picked_team)};">'
                f"{escape(picked_team)} is answering</div>",
                unsafe_allow_html=True,
            )

        guess_lines = []
        for guess in game["guesses"]:
            if guess["match"] is None:
                icon, note, color = "❌", "", "#FF9A9A"
            elif guess["duplicate"]:
                icon, note, color = "⚠️", " (already listed)", "#FFD84D"
            else:
                icon, note, color = "✅", "", "#8FFFC1"
            guess_lines.append(
                f'<div style="color:{color};">{icon} {escape(guess["text"])}{note}</div>'
            )
        st.markdown(
            f"""
            <div style="
                background: rgba(5, 20, 61, 0.42);
                border: 1px solid rgba(255, 255, 255, 0.16);
                border-radius: 10px;
                font-size: 24px;
                font-weight: 800;
                margin: 10px 0;
                padding: 14px 18px;
            ">
                <div style="color:#FFD84D; margin-bottom:6px;">FOUND {len(found)} OF {required_answer_count}</div>
                {"".join(guess_lines)}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if not question.get("answer_image_captions"):
            show_answer_images(question, found)

        if not last_guess_wrong:
            with st.form(key=f"list_form_{clue_id}", clear_on_submit=True):
                typed_answer = st.text_input("Type an answer:")
                answer_submitted = st.form_submit_button("Submit", type="primary")

            if answer_submitted and typed_answer.strip():
                game["team"] = picked_team
                match = match_list_answer(question, typed_answer)
                game["guesses"].append(
                    {"text": typed_answer.strip(), "match": match, "duplicate": match in found}
                )
                if (
                    match
                    and match not in found
                    and list_game_is_complete(question, [*found, match])
                ):
                    game["result"] = "won"
                    st.session_state.scores[picked_team] += selected["value"]
                    st.session_state.winner_by_clue[clue_id] = picked_team
                    st.session_state.used.add(clue_id)
                st.rerun()
        else:
            teams_left = [team for team in available_teams if team != game["team"]]
            st.error(f"{game['team']} got one wrong.")
            if teams_left:
                # Clears only this clue's list so the next team starts fresh.
                if st.button("CLEAR FOR STEAL", type="primary"):
                    game["attempted"].append(game["team"])
                    game["team"] = None
                    game["guesses"] = []
                    st.rerun()
            elif st.button("REVEAL ANSWERS", type="primary"):
                game["attempted"].append(game["team"])
                game["result"] = "none"
                st.session_state.used.add(clue_id)
                st.rerun()
    else:
        all_label = "both" if len(answers) == 2 else f"all {len(answers)}"
        if game["result"] == "won":
            if required_answer_count < len(answers):
                headline = (
                    f"{escape(game['team'])} named {required_answer_count} of "
                    f"{len(answers)}! +${selected['value']}"
                )
            else:
                headline = f"{escape(game['team'])} named {all_label}! +${selected['value']}"
            background, border = "linear-gradient(135deg, #0B7A3E 0%, #20C997 100%)", "#8FFFC1"
        else:
            if required_answer_count < len(answers):
                headline = f"No team named {required_answer_count} of {len(answers)}"
            else:
                headline = f"No team named {all_label}"
            background, border = "linear-gradient(135deg, #8B1E1E 0%, #E44D4D 100%)", "#FF9A9A"
        answer_chips = "".join(
            f'<span style="display:inline-block; margin:4px; padding:6px 12px; background:#FFFFFF; '
            f'color:#071B52; border-radius:6px; font-size:22px;">{escape(answer)}</span>'
            for answer in answers
        )
        st.markdown(
            f"""
            <div style="
                background: {background};
                border: 3px solid {border};
                border-radius: 10px;
                color: white;
                font-size: 28px;
                font-weight: 900;
                margin: 18px 0;
                padding: 22px;
                text-align: center;
            ">
                {headline}
                <div style="font-size: 20px; font-weight: 700; margin: 10px 0 4px;">The answers are:</div>
                {answer_chips}
            </div>
            """,
            unsafe_allow_html=True,
        )
        show_answer_images(question, answers)
        if st.button("Return to board", type="primary"):
            return_to_board()


def show_countdown(remaining: float) -> None:
    with st.container(key="countdown"):
        st.metric("Time remaining", f"{ceil(remaining)} seconds")


@st.fragment(run_every=1)
def show_math_timer(clue_id: str) -> None:
    game = st.session_state.math_games[clue_id]
    remaining = game["deadline"] - monotonic()
    if remaining <= 0:
        game["attempted"].append(game["team"])
        game["status"] = "timeout"
        st.rerun()
    show_countdown(remaining)


def render_quick_math(selected) -> None:
    clue_id = selected["id"]
    game = st.session_state.math_games.setdefault(
        clue_id,
        {"status": "ready", "team": None, "attempted": [], "correct": 0, "history": []},
    )
    if game["status"] in ("ready", "timeout"):
        if game["status"] == "timeout":
            st.error(f"Time's up! {game['team']} got {game['correct']} correct.")
        available_teams = [team for team in st.session_state.teams if team not in game["attempted"]]
        if available_teams:
            team = st.selectbox(
                "Stealing team" if game["attempted"] else "Answering team",
                available_teams,
                key=f"math_team_{clue_id}_{len(game['attempted'])}",
            )
            if st.button("Start 30 seconds", type="primary"):
                game.update(
                    status="running",
                    team=team,
                    correct=0,
                    history=[],
                    problem=random_math_problem(),
                    deadline=monotonic() + 30,
                )
                st.rerun()
        else:
            game["status"] = "none"
            st.session_state.used.add(clue_id)
            st.rerun()
    elif game["status"] == "running":
        show_math_timer(clue_id)
        st.subheader(f"{game['team']}: {game['correct']} of 10 correct")
        problem, answer = game["problem"]
        st.subheader(f"{problem} = ?")
        with st.form(key=f"math_form_{clue_id}", clear_on_submit=True):
            typed_answer = st.text_input("Your answer", key=f"math_answer_{clue_id}")
            submitted = st.form_submit_button("Submit", type="primary")
        if submitted:
            if monotonic() >= game["deadline"]:
                game["attempted"].append(game["team"])
                game["status"] = "timeout"
                st.rerun()
            try:
                guess = int(typed_answer.strip())
            except ValueError:
                st.warning("Enter a whole number.")
            else:
                correct = guess == answer
                game["history"].append((problem, guess, correct))
                if correct:
                    game["correct"] += 1
                if game["correct"] == 10:
                    game["status"] = "won"
                    st.session_state.scores[game["team"]] += selected["value"]
                    st.session_state.winner_by_clue[clue_id] = game["team"]
                    st.session_state.used.add(clue_id)
                else:
                    game["problem"] = random_math_problem()
                st.rerun()
        for previous_problem, guess, correct in reversed(game["history"]):
            result = "green" if correct else "red"
            label = "Correct" if correct else "Wrong"
            st.markdown(f":{result}[{previous_problem} = {guess} — {label}]")
    else:
        if game["status"] == "won":
            st.success(f"{game['team']} got 10 correct! +${selected['value']}")
        else:
            st.error("No team got 10 correct in time.")
        if st.button("Return to board", type="primary"):
            return_to_board()


@st.fragment(run_every=1)
def show_lightning_timer(clue_id: str) -> None:
    game = st.session_state.lightning_games[clue_id]
    remaining = game["deadline"] - monotonic()
    if remaining <= 0:
        game["status"] = "timeout"
        st.session_state.used.add(clue_id)
        st.rerun()
    show_countdown(remaining)


def render_lightning_round(question, selected) -> None:
    clue_id = selected["id"]
    duration = 60
    game = st.session_state.lightning_games.setdefault(clue_id, {"status": "ready"})
    if game.get("results"):
        marks = " ".join("✅" if result else "❌" for result in game["results"])
        st.markdown(
            f'<div style="font-size: 40px; line-height: 1.3;">{marks}</div>',
            unsafe_allow_html=True,
        )
    if game["status"] == "ready":
        team = st.selectbox("Answering team", st.session_state.teams, key=f"lightning_team_{clue_id}")
        if st.button(f"Start {duration} seconds", type="primary"):
            game.update(
                status="running",
                team=team,
                prompts=sample(question["prompts"], len(question["prompts"])),
                index=0,
                results=[],
                deadline=monotonic() + duration,
            )
            st.rerun()
    elif game["status"] == "running":
        controls_column, prompt_column = st.columns([1, 3])
        with controls_column:
            show_lightning_timer(clue_id)
            st.subheader(f"{game['team']}: Question {game['index'] + 1} of 10")
            correct_column, incorrect_column = st.columns(2)
            with correct_column:
                correct = st.button("Correct", type="primary", use_container_width=True)
            with incorrect_column:
                incorrect = st.button("Incorrect", use_container_width=True)
        with prompt_column:
            with st.container(key="lightning-prompt"):
                prompt = game["prompts"][game["index"]]
                st.subheader(prompt)
                images = question.get("prompt_images", {}).get(prompt)
                if isinstance(images, str):
                    st.image(images, width=200)
                elif images:
                    for column, (caption, image_url) in zip(st.columns(len(images)), images.items()):
                        with column:
                            st.image(image_url, caption=caption, width=180)
        if correct or incorrect:
            if monotonic() >= game["deadline"]:
                game["status"] = "timeout"
                st.session_state.used.add(clue_id)
            else:
                game["results"].append(correct)
                game["index"] += 1
                if game["index"] == 10:
                    game["status"] = "won" if sum(game["results"]) >= 7 else "lost"
                    if game["status"] == "won":
                        st.session_state.scores[game["team"]] += selected["value"]
                        st.session_state.winner_by_clue[clue_id] = game["team"]
                    st.session_state.used.add(clue_id)
            st.rerun()
    else:
        if game["status"] == "won":
            st.success(f"{game['team']} got {sum(game['results'])} of 10 correct! +${selected['value']}")
        elif game["status"] == "lost":
            st.error(f"{game['team']} got {sum(game['results'])} of 10 correct. No points awarded.")
        else:
            st.error(
                f"Time's up! {game['team']} answered {game['index']} of 10 "
                f"with {sum(game['results'])} correct. No points awarded."
            )
        if st.button("Return to board", type="primary"):
            return_to_board()


@st.fragment(run_every=1)
def show_naughty_or_nice_timer(clue_id: str) -> None:
    game = st.session_state.naughty_or_nice_games[clue_id]
    remaining = game["deadline"] - monotonic()
    if remaining <= 0:
        game["status"] = "reveal"
        st.rerun()
    show_countdown(remaining)


def render_naughty_or_nice(selected) -> None:
    clue_id = selected["id"]
    game = st.session_state.naughty_or_nice_games.setdefault(clue_id, {"status": "ready"})

    if game["status"] != "done" and len(set(st.session_state.teams)) != len(st.session_state.teams):
        st.error("Team names must be unique before playing Naughty or Nice.")
        return
    if game["status"] in ("discussing", "reveal") and game["teams"] != st.session_state.teams:
        st.warning("The teams changed during this round. Restart the discussion with the current teams.")
        if st.button("Restart discussion"):
            game.clear()
            game["status"] = "ready"
            st.rerun()
        return

    if game["status"] == "ready":
        if st.button("Start 90 seconds", type="primary"):
            game.update(
                status="discussing",
                teams=list(st.session_state.teams),
                deadline=monotonic() + 90,
            )
            st.rerun()
    elif game["status"] == "discussing":
        show_naughty_or_nice_timer(clue_id)
        st.info("Teams may talk, bargain, and lie until time is up.")
    elif game["status"] == "reveal":
        st.subheader("Time's up! Captains reveal on the count of three.")
        st.caption("After the reveal, enter each team's choice. Choices cannot be changed after scoring.")
        with st.form(key=f"naughty_or_nice_form_{clue_id}"):
            selections = {}
            for index, team in enumerate(game["teams"]):
                selections[team] = st.radio(
                    team, ["Nice", "Naughty"], index=None, horizontal=True,
                    key=f"naughty_or_nice_{clue_id}_{index}",
                )
            submitted = st.form_submit_button("Apply scores", type="primary")
        if submitted:
            if any(choice is None for choice in selections.values()):
                st.warning("Choose Nice or Naughty for every team.")
            else:
                choices = {team: choice for team, choice in selections.items() if choice is not None}
                scores = {team: st.session_state.scores[team] for team in game["teams"]}
                changes = naughty_or_nice_changes(scores, choices)
                for team, points in changes.items():
                    st.session_state.scores[team] += points
                game.update(status="done", choices=choices, changes=changes)
                st.session_state.used.add(clue_id)
                st.rerun()
    else:
        st.subheader("Results")
        for team, points in game["changes"].items():
            st.write(f"{team}: {game['choices'][team]} — {points:+,} points")
        if st.button("Return to board", type="primary"):
            return_to_board()


@st.fragment(run_every=1)
def show_charades_timer(clue_id: str) -> None:
    game = st.session_state.charades_games[clue_id]
    remaining = game["deadline"] - monotonic()
    if remaining <= 0:
        game["status"] = "timeout"
        st.session_state.used.add(clue_id)
        st.rerun()
    show_countdown(remaining)


def render_charades(question, selected) -> None:
    clue_id = selected["id"]
    game = st.session_state.charades_games.setdefault(
        clue_id,
        {"status": "ready", "team": None, "prompt_visible": False, "prompt_seen": False},
    )
    if game["status"] == "ready":
        team = st.selectbox("Answering team", st.session_state.teams, key=f"charades_team_{clue_id}")
        st.caption("Everyone except the actor should look away while the prompt is visible.")
        if game["prompt_visible"]:
            st.info(question["answer"])
            if st.button("Hide prompt"):
                game["prompt_visible"] = False
                game["prompt_seen"] = True
                st.rerun()
        else:
            if st.button("Show secret prompt"):
                game["prompt_visible"] = True
                st.rerun()
            if game["prompt_seen"] and st.button("Start 45 seconds", type="primary"):
                game.update(status="running", team=team, deadline=monotonic() + 45)
                st.rerun()
    elif game["status"] == "running":
        show_charades_timer(clue_id)
        st.subheader(f"{game['team']}: act it out!")
        if st.button("Team guessed correctly", type="primary"):
            if monotonic() >= game["deadline"]:
                game["status"] = "timeout"
            else:
                game["status"] = "won"
                st.session_state.scores[game["team"]] += selected["value"]
                st.session_state.winner_by_clue[clue_id] = game["team"]
            st.session_state.used.add(clue_id)
            st.rerun()
    else:
        if game["status"] == "won":
            st.success(f"{game['team']} guessed it! +${selected['value']}")
        else:
            st.error("Time's up! No points awarded.")
        st.write(f"The prompt was: {question['answer']}")
        if st.button("Return to board", type="primary"):
            return_to_board()


@st.fragment(run_every=1)
def show_challenge_timer(clue_id: str) -> None:
    state = st.session_state.challenge_results[clue_id]
    remaining = state["deadline"] - monotonic()
    if remaining <= 0:
        state["timed_out"] = True
        st.rerun()
    show_countdown(remaining)


def render_challenge_game(question, selected) -> None:
    """Head-to-head challenge between two teams; the host clicks who won.

    With "mystery": true, the teams are picked first and the challenge stays hidden
    until the host clicks REVEAL CHALLENGE."""
    clue_id = selected["id"]
    state = st.session_state.challenge_results.get(clue_id)

    def winner_buttons(challenger: str, opponent: str) -> None:
        st.subheader("WHO WON?")
        winner_columns = st.columns(3)
        outcomes = [(challenger, f"{challenger} WINS"), (opponent, f"{opponent} WINS"), (None, "NO WINNER")]
        for column, (team, label) in zip(winner_columns, outcomes):
            with column:
                if st.button(label, key=f"challenge_{clue_id}_{label}", use_container_width=True):
                    if team is not None:
                        st.session_state.scores[team] += selected["value"]
                        st.session_state.winner_by_clue[clue_id] = team
                    st.session_state.used.add(clue_id)
                    st.session_state.challenge_results[clue_id] = {
                        "teams": [challenger, opponent],
                        "winner": team,
                        "done": True,
                    }
                    st.rerun()

    if state is None:
        teams = st.session_state.teams
        challenger_column, opponent_column = st.columns(2)
        with challenger_column:
            challenger = st.selectbox("Challenging team", teams, key=f"challenger_{clue_id}")
        with opponent_column:
            opponent = st.selectbox(
                "Challenged team",
                [team for team in teams if team != challenger],
                key=f"opponent_{clue_id}",
            )

        if question.get("mystery"):
            if st.button("REVEAL CHALLENGE", type="primary", use_container_width=True):
                st.session_state.challenge_results[clue_id] = {
                    "teams": [challenger, opponent],
                    "winner": None,
                    "done": False,
                }
                st.rerun()
        elif question.get("timer_seconds"):
            if st.button(f"Start {question['timer_seconds']} seconds", type="primary"):
                st.session_state.challenge_results[clue_id] = {
                    "teams": [challenger, opponent],
                    "winner": None,
                    "done": False,
                    "deadline": monotonic() + question["timer_seconds"],
                    "timed_out": False,
                }
                st.rerun()
        else:
            winner_buttons(challenger, opponent)
    elif not state["done"]:
        challenger, opponent = state["teams"]
        st.markdown(
            f'<div style="text-align:center; font-size:30px; font-weight:900; margin:8px 0;">'
            f'<span style="color:{get_team_color(challenger)};">{escape(challenger)}</span>'
            f' <span style="color:#FFD84D;">vs</span> '
            f'<span style="color:{get_team_color(opponent)};">{escape(opponent)}</span></div>',
            unsafe_allow_html=True,
        )
        if question.get("timer_seconds"):
            if "deadline" not in state:
                if st.button(f"Start {question['timer_seconds']} seconds", type="primary"):
                    state["deadline"] = monotonic() + question["timer_seconds"]
                    state["timed_out"] = False
                    st.rerun()
                return
            if state["timed_out"]:
                st.warning("Time's up! Choose the winning team.")
            else:
                show_challenge_timer(clue_id)
        winner_buttons(challenger, opponent)
    else:
        winner = state["winner"]
        if winner:
            headline = f"{escape(winner)} WINS! +${selected['value']}"
            background, border = "linear-gradient(135deg, #0B7A3E 0%, #20C997 100%)", "#8FFFC1"
        else:
            headline = "NO WINNER"
            background, border = "linear-gradient(135deg, #8B1E1E 0%, #E44D4D 100%)", "#FF9A9A"
        matchup = " vs ".join(escape(team) for team in state["teams"])
        st.markdown(
            f"""
            <div style="
                background: {background};
                border: 3px solid {border};
                border-radius: 10px;
                color: white;
                font-size: 30px;
                font-weight: 900;
                margin: 18px 0;
                padding: 22px;
                text-align: center;
            ">
                {headline}
                <div style="font-size: 20px; font-weight: 700; margin-top: 8px;">{matchup}</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Return to board", type="primary"):
            return_to_board()


def return_to_board() -> None:
    st.session_state.selected_question = None
    st.session_state.question_answered = False
    st.session_state.original_answering_team = None
    st.session_state.steal_attempted = False
    st.session_state.steal_correct = False
    st.session_state.stealing_team = None
    st.session_state.steal_attempted_teams = []
    st.session_state.manual_awards = {}
    st.session_state.page = "board"
    st.rerun()

if "selected_question" not in st.session_state:
    st.session_state.selected_question = None
if "page" not in st.session_state:
    st.session_state.page = "welcome"
if "question_answered" not in st.session_state:
    st.session_state.question_answered = False
if "last_answer_correct" not in st.session_state:
    st.session_state.last_answer_correct = False
if "original_answering_team" not in st.session_state:
    st.session_state.original_answering_team = None
if "steal_attempted" not in st.session_state:
    st.session_state.steal_attempted = False
if "steal_correct" not in st.session_state:
    st.session_state.steal_correct = False
if "stealing_team" not in st.session_state:
    st.session_state.stealing_team = None
if "steal_attempted_teams" not in st.session_state:
    st.session_state.steal_attempted_teams = []
if "score_history" not in st.session_state:
    st.session_state.score_history = [
        {"Round": 0, **st.session_state.scores}
    ]
if "map_game_points" not in st.session_state:
    # Random dot for each map mini game clue, kept so it doesn't move on reruns.
    st.session_state.map_game_points = {}
if "list_games" not in st.session_state:
    # Progress for each "list the answers" clue: current team, guesses, teams that already tried.
    st.session_state.list_games = {}
if "challenge_results" not in st.session_state:
    # Outcome of each head-to-head challenge clue: the two teams and the winner (or None).
    st.session_state.challenge_results = {}
if "math_games" not in st.session_state:
    st.session_state.math_games = {}
if "charades_games" not in st.session_state:
    st.session_state.charades_games = {}
if "lightning_games" not in st.session_state:
    st.session_state.lightning_games = {}
if "naughty_or_nice_games" not in st.session_state:
    st.session_state.naughty_or_nice_games = {}
if "bonus_round" not in st.session_state:
    st.session_state.bonus_round = None

old_prefix = "2026 Wrapped_"
new_prefix = "Santa's 2026 Wrapped_"
for old_id in [clue_id for clue_id in st.session_state.used if clue_id.startswith(old_prefix)]:
    st.session_state.used.remove(old_id)
    st.session_state.used.add(new_prefix + old_id[len(old_prefix):])
for old_id in [clue_id for clue_id in st.session_state.winner_by_clue if clue_id.startswith(old_prefix)]:
    new_id = new_prefix + old_id[len(old_prefix):]
    st.session_state.winner_by_clue.setdefault(new_id, st.session_state.winner_by_clue.pop(old_id))
selected = st.session_state.selected_question
if selected and selected["category"] == "2026 Wrapped":
    selected["category"] = "Santa's 2026 Wrapped"
    selected["id"] = new_prefix + selected["id"][len(old_prefix):]

if st.query_params.get("reset_board") == "1":
    st.session_state.used = set()
    st.session_state.winner_by_clue = {}
    st.session_state.map_game_points = {}
    st.session_state.list_games = {}
    st.session_state.challenge_results = {}
    st.session_state.math_games = {}
    st.session_state.charades_games = {}
    st.session_state.lightning_games = {}
    st.session_state.naughty_or_nice_games = {}
    st.session_state.bonus_round = None
    st.session_state.selected_question = None
    st.session_state.question_answered = False
    st.session_state.last_answer_correct = False
    st.session_state.original_answering_team = None
    st.session_state.steal_attempted = False
    st.session_state.steal_correct = False
    st.session_state.stealing_team = None
    st.session_state.steal_attempted_teams = []
    st.query_params.clear()
    st.rerun()

st.markdown(
    """
    <style>
    :root {
        --jeopardy-blue: #071B52;
        --panel-blue: #123B91;
        --gold: #FFD84D;
        --soft-white: #F7F9FF;
    }
    .stApp {
        background-image:
            radial-gradient(circle at 20px 30px, rgba(255, 255, 255, 0.75) 1.5px, transparent 2px),
            radial-gradient(circle at 70px 90px, rgba(255, 255, 255, 0.5) 1px, transparent 1.5px),
            radial-gradient(circle at 110px 40px, rgba(255, 255, 255, 0.6) 2px, transparent 2.5px),
            radial-gradient(circle at top, #123B91 0, #071B52 52%, #05143D 100%);
        background-size: 145px 145px, 185px 185px, 250px 250px, 100% 100%;
        background-attachment: fixed;
        color: white;
    }
    .block-container {
        max-width: 1180px;
        padding-top: 0 !important;
        padding-bottom: 3rem;
    }
    header[data-testid="stHeader"] {
        display: none !important;
        height: 0 !important;
        min-height: 0 !important;
    }
    [data-testid="stAppViewContainer"] {
        padding-top: 0 !important;
    }
    [data-testid="stAppViewBlockContainer"] {
        padding-top: 0 !important;
        margin-top: 0 !important;
    }
    h1, h2, h3, p, label {
        color: var(--soft-white) !important;
    }
    h1 {
        text-align: center;
        width: 100%;
        margin-bottom: 0.35rem;
        letter-spacing: 0;
    }
    [data-testid="stCaptionContainer"] {
        color: #DCE6FF;
    }
    .st-key-welcome-content [data-testid="stVerticalBlock"] {
        gap: 0.4rem;
    }
    .st-key-welcome-content [data-testid="stMarkdownContainer"] p,
    .st-key-welcome-content [data-testid="stMarkdownContainer"] li {
        font-size: 20px;
        line-height: 1.3;
    }
    .st-key-welcome-content h2,
    .st-key-welcome-content h3 {
        padding: 0.2rem 0;
    }
    .st-key-welcome-content [data-testid="stHeading"] [data-testid="stMarkdownContainer"]:has(h3) {
        margin-bottom: 0;
    }
    .st-key-welcome-content [data-testid="stColumn"]:has(.welcome-rules) h3 {
        color: #FF9B9B !important;
    }
    .st-key-welcome-content [data-testid="stColumn"]:has(.welcome-categories) h3 {
        color: #8FFFC1 !important;
    }
    .welcome-rules, .welcome-categories {
        border-radius: 6px;
        color: #F7F9FF;
        font-size: 20px;
        line-height: 1.3;
        padding: 12px 16px;
    }
    .welcome-rules {
        background: rgba(141, 29, 43, 0.8);
        border-left: 4px solid #FF9B9B;
    }
    .welcome-categories {
        background: rgba(7, 91, 50, 0.8);
        border-left: 4px solid #8FFFC1;
    }
    .welcome-rules div + div, .welcome-categories div + div {
        margin-top: 0.35rem;
    }
    .welcome-rules strong {
        color: #FF9B9B;
    }
    .welcome-categories strong {
        color: #8FFFC1;
    }
    .st-key-question-title [data-testid="stHeading"] p,
    .st-key-lightning-prompt [data-testid="stHeading"] p {
        font-size: 20px;
        font-weight: 600;
        line-height: 1.4;
        margin-top: 6px;
        white-space: pre-line;
    }
    .st-key-bonus_round_button div.stButton {
        height: 90px;
        min-height: 90px;
    }
    .st-key-bonus_round_button div.stButton > button {
        background: linear-gradient(110deg, #9c1825, #126b38) !important;
        border: 3px solid #FFD84D !important;
        border-radius: 12px;
        height: 90px;
        min-height: 90px;
        max-height: 90px;
        line-height: 90px;
    }
    .st-key-bonus_round_button button p {
        color: white !important;
        font-size: 30px;
        font-weight: 900;
        letter-spacing: 0.06em;
    }
    .st-key-countdown [data-testid="stMetric"] {
        background: #FFD84D;
        border: 3px solid #FFF2A6;
        border-radius: 12px;
        box-shadow: 0 0 18px rgba(255, 216, 77, 0.55);
        max-width: 320px;
        padding: 10px 18px;
    }
    .st-key-countdown [data-testid="stMetricLabel"] p {
        color: #071B52 !important;
        font-size: 19px !important;
        font-weight: 800;
    }
    .st-key-countdown [data-testid="stMetricValue"] p {
        color: #071B52 !important;
        font-size: clamp(36px, 5vw, 48px) !important;
        font-weight: 900;
        line-height: 1.15;
    }
    .category {
        background: #145336;
        color: white;
        text-align: center;
        font-size: clamp(17px, 1.6vw, 22px);
        line-height: 1.15;
        font-weight: 800;
        height: 86px;
        min-height: 86px;
        margin-bottom: 8px;
        border: 2px solid #dcbf67;
        border-radius: 6px;
        display: flex;
        align-items: center;
        justify-content: center;
        padding: 8px;
        box-shadow: 0 8px 18px rgba(0, 0, 0, 0.18);
    }
    .category.category-long {
        font-size: 17px;
        line-height: 1.1;
        padding: 6px;
    }
    div.stButton {
        height: 68px;
        min-height: 68px;
        margin: 0;
    }
    div.stButton > button {
        background: linear-gradient(110deg, #9c1825, #126b38);
        color: #FFD84D;
        border: 1px solid #e4c76d;
        border-radius: 6px;
        height: 68px;
        min-height: 68px;
        max-height: 68px;
        width: 100%;
        font-size: 25px;
        font-weight: 800;
        line-height: 68px;
        box-shadow: 0 5px 12px rgba(0, 0, 0, 0.16);
        transition: transform 120ms ease, filter 120ms ease;
    }
    div.stButton > button p {
        color: #FFD84D !important;
        margin: 0;
        line-height: inherit;
        text-align: center;
    }
    div.stButton > button:not(:disabled):hover {
        filter: brightness(1.2);
        color: #FFD84D;
        border-color: #fff0b0;
        transform: translateY(-1px);
    }
    div.stButton > button:disabled {
        height: 68px;
        min-height: 68px;
        max-height: 68px;
        background: #12392d;
        color: #FFD84D;
        border: 2px solid #9faea3;
        box-shadow: none;
    }
    [data-testid="stHorizontalBlock"] {
        gap: 8px !important;
    }
    [data-testid="stHorizontalBlock"] [data-testid="stVerticalBlock"] {
        gap: 8px !important;
    }
    [data-testid="stColumn"] {
        padding-left: 4px !important;
        padding-right: 4px !important;
    }
    [data-testid="stHorizontalBlock"] [data-testid="stVerticalBlock"] [data-testid="element-container"] {
        margin-bottom: 0;
        padding-bottom: 0;
    }
    [data-testid="stHorizontalBlock"]:has(> [data-testid="column"]:nth-child(5))
    > [data-testid="column"] [data-testid="stVerticalBlock"]
    > [data-testid="element-container"]:nth-child(2) [data-testid="stButton"] {
        margin-top: 8px !important;
    }
    div[role="radiogroup"] label {
        width: 100%;
        min-height: 52px;
        margin: 5px 0;
        padding: 10px 14px;
        background: rgba(18, 59, 145, 0.78);
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-radius: 8px;
        align-items: center;
    }
    div[role="radiogroup"] label:hover {
        background: #2457B8;
        border-color: var(--gold);
    }
    div[role="radiogroup"] label p {
        font-size: 21px;
        font-weight: 700;
    }
    div[role="radiogroup"] svg {
        width: 20px;
        height: 20px;
    }
    [data-testid="stForm"] {
        border: 1px solid rgba(255, 255, 255, 0.16);
        border-radius: 10px;
        background: rgba(5, 20, 61, 0.42);
        padding: 18px;
    }
    [data-testid="stFormSubmitButton"] button {
        background: linear-gradient(110deg, #9c1825, #126b38);
        border-color: #e4c76d;
        min-height: 46px;
        width: auto;
        padding: 0 24px;
        margin-top: 8px;
    }
    [data-testid="stSuccess"] {
        background-color: #145A32;
        color: #FFFFFF !important;
        border: 2px solid #5CDB95;
        border-radius: 8px;
        font-size: 22px;
        font-weight: 800;
        text-align: center;
        box-shadow: 0 6px 16px rgba(92, 219, 149, 0.24);
    }
    [data-testid="stError"] {
        background-color: #8B1E1E;
        color: #FFFFFF !important;
        border: 2px solid #FF6B6B;
        border-radius: 8px;
        font-size: 22px;
        font-weight: 800;
        text-align: center;
        box-shadow: 0 6px 16px rgba(255, 107, 107, 0.24);
    }
    [data-testid="stSuccess"] p,
    [data-testid="stError"] p {
        color: #FFFFFF !important;
        font-size: 22px;
        font-weight: 800;
    }
    [data-testid="stImage"] img {
        max-height: 480px;
        width: auto !important;
        object-fit: contain;
        margin: 0 auto;
    }
    .st-key-lightning-prompt [data-testid="stImage"] img {
        max-height: min(180px, 24vh);
    }
    .st-key-lightning-prompt .stMarkdownColoredText {
        color: #FFD84D !important;
    }
    .st-key-lightning-prompt .stMarkdownColoredBackground {
        background-color: #75D7FF !important;
        color: #071B52 !important;
    }
    [data-testid="stImageCaption"] {
        color: #FFFFFF !important;
        font-size: 20px;
        font-weight: 800;
        text-align: center;
    }
    [data-testid="stImage"] {
        align-items: center;
    }
    [data-testid="stLinkButton"] a {
        background: linear-gradient(110deg, #9c1825, #126b38) !important;
        border: 2px solid #e4c76d !important;
        min-height: 56px;
        box-shadow: 0 6px 16px rgba(255, 216, 77, 0.3);
    }
    [data-testid="stLinkButton"] a p {
        color: #FFD84D !important;
        font-size: 22px;
        font-weight: 900;
    }
    [data-testid="stLinkButton"] a:hover {
        filter: brightness(1.2);
    }
    .reset-board-button {
        position: fixed;
        left: 16px;
        bottom: 16px;
        z-index: 1000;
        display: inline-flex;
        align-items: center;
        justify-content: center;
        height: 36px;
        padding: 0 12px;
        border: 1px solid #FFD84D;
        border-radius: 6px;
        background: #721b25;
        color: #FFD84D !important;
        font-size: 13px;
        font-weight: 800;
        text-decoration: none !important;
        box-shadow: 0 5px 14px rgba(0, 0, 0, 0.28);
    }
    .reset-board-button:hover {
        background: #a52c35;
        color: white !important;
        border-color: white;
    }
    .live-score-panel {
        position: fixed;
        top: 88px;
        left: 16px;
        z-index: 900;
        width: 210px;
        display: flex;
        flex-direction: column;
        gap: 7px;
    }
    .live-score-label {
        color: #DCE6FF;
        font-size: 12px;
        font-weight: 900;
        letter-spacing: 0;
        margin-bottom: 1px;
    }
    .live-score-strip {
        display: flex;
        flex-direction: column;
        gap: 6px;
    }
    .live-score-card {
        width: 210px;
        height: 54px;
        box-sizing: border-box;
        display: grid;
        grid-template-columns: 44px minmax(58px, 1fr) auto;
        align-items: center;
        gap: 7px;
        background: #103f30;
        border: 1px solid rgba(255, 255, 255, 0.22);
        border-left: 4px solid #FFD84D;
        border-radius: 6px;
        padding: 6px 8px;
        box-shadow: 0 6px 16px rgba(0, 0, 0, 0.24);
    }
    .live-place {
        width: 36px;
        height: 36px;
        border-radius: 50%;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: 13px;
        font-weight: 900;
    }
    .live-team {
        color: white;
        font-size: 14px;
        font-weight: 800;
        overflow: hidden;
        text-overflow: ellipsis;
        white-space: nowrap;
    }
    .live-score {
        color: #FFD84D;
        font-size: 16px;
        font-weight: 900;
    }
    @media (max-width: 900px) {
        .live-score-panel {
            position: static;
            width: 100%;
            margin-bottom: 10px;
        }
        .live-score-strip {
            flex-direction: row;
            flex-wrap: wrap;
        }
        .live-score-card {
            width: 210px;
        }
        .reset-board-button {
            left: 12px;
            bottom: 12px;
        }
    }
    </style>
    """,
    unsafe_allow_html=True,
)

if st.session_state.page in ("question", "bonus"):
    st.markdown(
        """
        <style>
        [data-testid="stHeading"] h2,
        [data-testid="stHeading"] h3,
        .st-key-question-title [data-testid="stHeading"] p,
        .st-key-lightning-prompt [data-testid="stHeading"] p {
            color: #FFD84D !important;
            font-weight: 900;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )
elif st.session_state.page == "board":
    st.markdown(
        """
        <style>
        [data-testid="stMainBlockContainer"] {
            padding-left: clamp(16px, calc(832px - 50vw), 240px) !important;
            padding-bottom: 8px;
        }
        h1 {
            font-size: clamp(26px, 4.5vh, 40px) !important;
            padding: 2px 0 !important;
        }
        hr {
            margin: 4px 0 !important;
        }
        div.stButton,
        div.stButton > button,
        div.stButton > button:disabled {
            height: clamp(36px, 6vh, 52px);
            min-height: clamp(36px, 6vh, 52px);
            max-height: clamp(36px, 6vh, 52px);
            line-height: 1.1;
        }
        div.stButton > button p {
            font-size: clamp(14px, 2.4vh, 20px);
        }
        [data-testid="stHorizontalBlock"]:has(.st-key-nav_welcome) button p {
            font-size: clamp(11px, 1.3vw, 16px);
        }
        .category {
            height: 60px;
            min-height: 60px;
            margin-bottom: 16px;
            padding: 4px;
            font-size: clamp(14px, 1.4vw, 19px);
        }
        .category.category-long {
            padding: 4px;
            font-size: clamp(13px, 1.3vw, 17px);
        }
        .st-key-bonus_round_button div.stButton,
        .st-key-bonus_round_button div.stButton > button {
            height: clamp(48px, 8vh, 64px);
            min-height: clamp(48px, 8vh, 64px);
            max-height: clamp(48px, 8vh, 64px);
            line-height: 1.1;
        }
        .st-key-bonus_round_button div.stButton > button p {
            font-size: clamp(20px, 3.8vh, 28px);
        }
        .live-score-panel {
            position: fixed;
            top: 88px;
            left: 16px;
            width: 210px;
            margin-bottom: 0;
        }
        .live-score-strip {
            flex-direction: column;
            flex-wrap: nowrap;
            max-height: calc(100vh - 120px);
            overflow-y: auto;
        }
        </style>
        """,
        unsafe_allow_html=True,
    )

st.title("MICHAELS WILD TRIVIA!")

nav0, nav1, nav2, nav3 = st.columns(4)
with nav0:
    if st.button("HOW TO PLAY", key="nav_welcome", width="stretch"):
        st.session_state.page = "welcome"
        st.rerun()
with nav1:
    if st.button("TRIVIA BOARD", use_container_width=True):
        st.session_state.page = "board"
        st.rerun()
with nav2:
    if st.button("SCOREBOARD", use_container_width=True):
        st.session_state.page = "scoreboard"
        st.rerun()
with nav3:
    if st.button("GAME SETTINGS", use_container_width=True):
        st.session_state.page = "settings"
        st.rerun()

st.divider()

if st.session_state.page == "welcome":
    with st.container(key="welcome-content"):
        st.header("Welcome to Michael's Crazy Trivia!")
        st.write("Expect trivia, pictures, music, maps, and team challenges.")
        if st.button("START GAME", key="start_game", type="primary"):
            st.session_state.page = "setup"
            st.rerun()

        rules_column, categories_column = st.columns([3, 2])
        with rules_column:
            st.subheader("How to play")
            st.markdown(
                """
                <div class="welcome-rules">
                    <div><strong>Start:</strong> Team with closest birthday goes first! Clues rise by 200 points per row.</div>
                    <div><strong>Turns:</strong> Pick counter-clockwise. Correct answer? Pick again!</div>
                    <div><strong>Steals:</strong> Most questions allow steals. Fastest hand up goes first; the judge decides. No cheating!</div>
                    <div><strong>Correct steal:</strong> The next team in turn order picks, not the stealing team.</div>
                    <div><strong>Surprises:</strong> Clues can be unfair, give points away, or add points. Tough luck!</div>
                    <div><strong>Losing Points:</strong> Judge Lauren may take points and leave coal for distractions, excessive noise, or not paying attention. Don't spoil the game for others!</div>
                    <div><strong>Remember:</strong> This game has no rules.</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with categories_column:
            st.subheader("Categories")
            category_descriptions = {
                "Santa's 2026 Wrapped": "Year in review.",
                "Hold my Eggnog": "Mini-games and Challenges.",
                "Where in the World is Santa?": "Geography.",
                "Elves' Workshop Playlist": "Music.",
                "Yule Learn Something": "Science and History.",
                "Mrs. Claus is Drunk": "Wild-card and Crazy Questions!",
            }
            category_rows = []
            for category in categories:
                description = category_descriptions.get(category)
                detail = f" — {escape(description)}" if description else ""
                category_rows.append(f"<div><strong>{escape(category)}</strong>{detail}</div>")
            st.markdown(
                '<div class="welcome-categories">' + "".join(category_rows) + "</div>",
                unsafe_allow_html=True,
            )

elif st.session_state.page == "board":
    ranked_board_teams = sorted(
        st.session_state.teams,
        key=lambda team: st.session_state.scores[team],
        reverse=True,
    )
    live_place_colors = {
        1: ("#FFD84D", "#5B4300"),
        2: ("#C9D3E3", "#39465A"),
        3: ("#D9A066", "#603B1F"),
    }

    live_score_cards = ['<div class="live-score-panel"><div class="live-score-label">LIVE RANKINGS</div><div class="live-score-strip">']
    for place, team in enumerate(ranked_board_teams, start=1):
        place_label = {1: "1st", 2: "2nd", 3: "3rd"}.get(place, str(place))
        badge_background, badge_text = live_place_colors.get(
            place,
            ("#2457B8", "#FFFFFF"),
        )
        live_score_cards.append(
            f'<div class="live-score-card">'
            f'<div class="live-place" style="background:{badge_background};color:{badge_text};">{place_label}</div>'
            f'<div class="live-team" style="color:{get_team_color(team)};">{escape(team)}</div>'
            f'<div class="live-score">${st.session_state.scores[team]:,}</div>'
            f'</div>'
        )
    live_score_cards.append('</div></div>')

    st.markdown("".join(live_score_cards), unsafe_allow_html=True)

    st.caption(
        f"Played {len(st.session_state.used)} of {len(QUESTIONS)} clues"
    )
    board_columns = st.columns(len(categories))
    board_border_rules = []

    for category_index, (column, category) in enumerate(zip(board_columns, categories), start=1):
        with column:
            category_class = "category category-long" if len(category) > 20 else "category"
            st.markdown(
                f'<div class="{category_class}">{escape(category)}</div>',
                unsafe_allow_html=True,
            )
            for index, _question in enumerate(questions_by_category[category]):
                question_id = f"{category}_{index}"
                value = (index + 1) * 200
                was_used = question_id in st.session_state.used
                # Streamlit adds a "st-key-<key>" CSS class to the button's container,
                # so this key must stay CSS-safe (no spaces) for the winner border below.
                button_key = f"clue_{category_index}_{index}"

                if st.button(
                    "—" if was_used else f"${value}",
                    key=button_key,
                    use_container_width=True,
                    disabled=was_used,
                ):
                    st.session_state.selected_question = {
                        "category": category,
                        "index": index,
                        "id": question_id,
                        "value": value,
                    }
                    st.session_state.question_answered = False
                    st.session_state.page = "question"
                    st.rerun()

                winning_team = st.session_state.winner_by_clue.get(question_id)
                if was_used and winning_team:
                    team_color = get_team_color(winning_team)
                    board_border_rules.append(
                        f"""
                        .st-key-{button_key} button {{
                            border: 4px solid {team_color} !important;
                            box-shadow: 0 0 14px {team_color} !important;
                            background: #12392d !important;
                            color: #FFD84D !important;
                        }}
                        """
                    )

    if board_border_rules:
        st.markdown(
            "<style>" + "\n".join(board_border_rules) + "</style>",
            unsafe_allow_html=True,
        )

    if st.button("BONUS ROUND", key="bonus_round_button", width="stretch"):
        st.session_state.page = "bonus"
        st.rerun()

    st.markdown(
        '<a class="reset-board-button" href="?reset_board=1" target="_top">RESET BOARD</a>',
        unsafe_allow_html=True,
    )

elif st.session_state.page == "bonus":
    st.header("BONUS ROUND")
    game = st.session_state.bonus_round
    scoring = game["question"].get("scoring", "exact") if game is not None else "exact"
    if game is None:
        try:
            bonus_question = load_bonus_question()
        except (OSError, ValueError) as error:
            st.error(f"Cannot load the bonus question: {error}")
        else:
            if bonus_question is None:
                st.info("The bonus question is coming soon!")
            elif len(set(st.session_state.teams)) != len(st.session_state.teams):
                st.error("Team names must be unique before starting the bonus round.")
            else:
                st.session_state.bonus_round = {
                    "status": "wagers",
                    "teams": list(st.session_state.teams),
                    "scores": dict(st.session_state.scores),
                    "question": bonus_question,
                }
                st.rerun()
    elif game["status"] != "done" and (
        game["teams"] != st.session_state.teams or game["scores"] != st.session_state.scores
    ):
        st.warning("Teams or scores changed during the bonus round. Restart it to enter new wagers.")
        if st.button("Restart bonus round"):
            st.session_state.bonus_round = None
            st.rerun()
    elif game["status"] == "wagers":
        st.subheader("ENTER WAGERS")
        st.caption("Each team may wager up to its current score. Teams with zero or fewer points may wager 0.")
        with st.form("bonus_wagers"):
            wagers = {}
            for index, team in enumerate(game["teams"]):
                wagers[team] = st.number_input(
                    team,
                    min_value=0,
                    max_value=max(0, game["scores"][team]),
                    value=0,
                    step=1,
                    key=f"bonus_wager_{index}",
                )
            wager_submitted = st.form_submit_button("LOCK WAGERS & REVEAL QUESTION", type="primary")
        if wager_submitted:
            game["wagers"] = wagers
            game["status"] = "answers"
            st.rerun()
    elif game["status"] == "answers":
        show_bonus_question(game["question"])
        if scoring == "closest_rank":
            st.caption(
                "Each team enters a rank from 1 to 366. Closest wins their wager; "
                "all other teams lose theirs. Tied closest teams all win."
            )
        else:
            st.caption("Each team types an answer. Answers stay hidden until everyone submits.")
        with st.form("bonus_answers"):
            answers = {
                team: st.text_input(team, type="password", key=f"bonus_answer_{index}")
                for index, team in enumerate(game["teams"])
            }
            answers_submitted = st.form_submit_button("REVEAL RESULTS", type="primary")
        if answers_submitted:
            if any(not answer.strip() for answer in answers.values()):
                st.warning("Enter an answer for every team.")
            elif scoring == "closest_rank" and any(
                not re.fullmatch(r"[0-9]{1,3}", answer.strip())
                or not 1 <= int(answer.strip()) <= 366
                for answer in answers.values()
            ):
                st.warning("Every answer must be a whole-number rank from 1 to 366.")
            else:
                game["results"] = {}
                closest_teams = set()
                if scoring == "closest_rank":
                    target = int(game["question"]["answer"])
                    distances = {team: abs(int(answer.strip()) - target) for team, answer in answers.items()}
                    closest_distance = min(distances.values())
                    closest_teams = {team for team, distance in distances.items() if distance == closest_distance}
                for team in game["teams"]:
                    correct = (
                        team in closest_teams
                        if scoring == "closest_rank"
                        else is_correct(game["question"], answers[team])
                    )
                    change = game["wagers"][team] * (1 if correct else -1)
                    st.session_state.scores[team] += change
                    game["results"][team] = {"answer": answers[team], "correct": correct, "change": change}
                game["status"] = "done"
                st.rerun()
    else:
        show_bonus_question(game["question"])
        if scoring == "closest_rank":
            st.subheader(f"Correct rank: {game['question']['answer']}", anchor=False)
        else:
            st.subheader(f"Correct answer: {game['question']['answer']}", anchor=False)
        for team in game["teams"]:
            result = game["results"][team]
            if scoring == "closest_rank":
                outcome = "Closest" if result["correct"] else "Not closest"
            else:
                outcome = "Correct" if result["correct"] else "Incorrect"
            result_text = f"{team}: {result['answer']} — {outcome}, {result['change']:+,} points"
            result_text = re.sub(r"([\\`*_{}\[\]()#+.!|>~-])", r"\\\1", result_text)
            color = "green" if result["correct"] else "red"
            st.subheader(f":{color}[{result_text}]", anchor=False)
        if st.button("Return to board", type="primary"):
            return_to_board()

elif st.session_state.page == "question":
    selected = st.session_state.selected_question
    if selected is None:
        st.session_state.page = "board"
        st.rerun()

    question = questions_by_category[selected["category"]][selected["index"]]

    map_spot = None
    mini_game = question.get("mini_game")
    lightning_active = (
        mini_game == "lightning_round"
        and st.session_state.lightning_games.get(selected["id"], {}).get("status") == "running"
    )
    if mini_game in MAP_GAMES:
        if selected["id"] not in st.session_state.map_game_points:
            pick_random_point = MAP_GAMES[mini_game][0]
            st.session_state.map_game_points[selected["id"]] = pick_random_point()
        map_spot = st.session_state.map_game_points[selected["id"]]
        # The answer is wherever the random dot landed (name, abbreviation, or another accepted name).
        question = {
            **question,
            "answer": map_spot["name"],
            "accepted_answers": map_spot["aliases"],
        }

    question_header, question_value = st.columns([4, 1])
    with question_header:
        st.caption(selected["category"])
    with question_value:
        st.markdown(
            f'<div style="text-align:right; color:#FFD84D; font-size:28px; '
            f'font-weight:900;">${selected["value"]}</div>',
            unsafe_allow_html=True,
        )

    # Mystery clues keep the real question (and its picture and rules) hidden until revealed.
    mystery_hidden = (
        question.get("mystery", False)
        and selected["id"] not in st.session_state.challenge_results
    )

    with st.container(border=not lightning_active):
        if not lightning_active:
            if mystery_hidden:
                show_question_title(question.get("teaser", DEFAULT_MYSTERY_TEASER))
            else:
                show_question_title(question["question"])
        if question.get("image") and not mystery_hidden:
            image_path = DATA_DIR / question["image"]
            if image_path.is_file():
                _, image_column, _ = st.columns([1, 2, 1])
                with image_column:
                    st.image(str(image_path))
            else:
                st.warning(f"Picture not found. Save it as data\\{question['image']}")
        if question.get("audio") and not mystery_hidden:
            audio_path = DATA_DIR / question["audio"]
            if audio_path.is_file():
                audio_format = {
                    ".mp3": "audio/mpeg",
                    ".wav": "audio/wav",
                    ".ogg": "audio/ogg",
                }[audio_path.suffix.lower()]
                st.audio(str(audio_path), format=audio_format)
            else:
                st.warning("Audio file is missing. Add the configured file to the data folder.")
        if question.get("youtube_video_id") and not mystery_hidden:
            video_url = f"https://www.youtube.com/watch?v={question['youtube_video_id']}"
            st.video(video_url, width=360)
        if map_spot:
            remaining_steal_teams = [
                team_name
                for team_name in st.session_state.teams
                if team_name != st.session_state.original_answering_team
                and team_name not in st.session_state.steal_attempted_teams
            ]
            # Only show borders once the clue is over, so stealing teams don't get a free hint.
            clue_resolved = st.session_state.question_answered and (
                st.session_state.last_answer_correct
                or st.session_state.steal_correct
                or not remaining_steal_teams
            )
            show_map_game(map_spot, mini_game, reveal=clue_resolved)

    if question.get("rules") and not mystery_hidden and not lightning_active:
        rules_html = re.sub(
            r"\*\*(.+?)\*\*",
            r'<mark style="background:#FFD84D; color:#071B52; padding:2px 4px; border-radius:4px;">\1</mark>',
            escape(question["rules"]),
        )
        if mini_game == "naughty_or_nice":
            rules_html = rules_html.replace("\n", "<br>")
        st.markdown(
            f"""
            <div style="
                background: rgba(255, 216, 77, 0.12);
                border-left: 5px solid #FFD84D;
                border-radius: 6px;
                color: #F7F9FF;
                font-size: 20px;
                font-weight: 700;
                margin: 4px 0 12px;
                padding: 12px 16px;
            ">
                <span style="color:#FFD84D; font-weight:900;">RULES:</span> {rules_html}
            </div>
            """,
            unsafe_allow_html=True,
        )

    if question.get("link") and not mystery_hidden:
        # Opens in a new tab so this tab (and the game state) stays put.
        st.link_button(
            question["link_label"],
            question["link"],
            type="primary",
            use_container_width=True,
        )

    if question.get("mini_game") == "quick_math":
        render_quick_math(selected)

    elif question.get("mini_game") == "lightning_round":
        render_lightning_round(question, selected)

    elif question.get("mini_game") == "naughty_or_nice":
        render_naughty_or_nice(selected)

    elif question.get("mini_game") == "charades":
        render_charades(question, selected)

    elif question.get("mini_game") == "list_answers":
        render_list_game(question, selected)

    elif question.get("mini_game") == "challenge":
        render_challenge_game(question, selected)

    elif question.get("manual_points"):
        if not st.session_state.question_answered:
            st.subheader("AWARD POINTS")
            st.caption("Enter the points each team earned. Use negative numbers to subtract.")
            with st.form(key=f"manual_points_form_{selected['id']}", clear_on_submit=True):
                award_columns = st.columns(len(st.session_state.teams))
                awards = {}
                for column, team in zip(award_columns, st.session_state.teams):
                    with column:
                        awards[team] = int(
                            st.number_input(
                                team,
                                value=0,
                                step=100,
                                key=f"manual_points_{selected['id']}_{team}",
                            )
                        )
                award_submitted = st.form_submit_button("AWARD POINTS", type="primary")

            if award_submitted:
                for team, points in awards.items():
                    st.session_state.scores[team] += points
                st.session_state.used.add(selected["id"])
                # The team awarded the most points gets the clue's outline color.
                top_team = max(awards, key=awards.get)
                if awards[top_team] > 0:
                    st.session_state.winner_by_clue[selected["id"]] = top_team
                st.session_state.manual_awards = {
                    team: points for team, points in awards.items() if points
                }
                st.session_state.question_answered = True
                st.rerun()
        else:
            manual_awards = st.session_state.get("manual_awards", {})
            if manual_awards:
                award_lines = "".join(
                    f'<div style="color:{get_team_color(team)};">'
                    f'{escape(team)}: {"+" if points > 0 else "-"}${abs(points):,}</div>'
                    for team, points in manual_awards.items()
                )
            else:
                award_lines = "<div>No points awarded</div>"
            st.markdown(
                f"""
                <div style="
                    background: rgba(18, 59, 145, 0.85);
                    border: 3px solid #FFD84D;
                    border-radius: 10px;
                    font-size: 26px;
                    font-weight: 900;
                    margin: 18px 0;
                    padding: 22px;
                    text-align: center;
                ">
                    <div style="color:#FFD84D; margin-bottom: 10px;">POINTS AWARDED</div>
                    {award_lines}
                </div>
                """,
                unsafe_allow_html=True,
            )
            if st.button("Return to board", type="primary"):
                return_to_board()

    elif not st.session_state.question_answered:
        with st.form(key=f"question_form_{selected['id']}", clear_on_submit=True):
            team_column, _ = st.columns([1, 4])
            with team_column:
                team = st.selectbox("Answering team", st.session_state.teams)

            answer = answer_input(question, "Choose your answer:")
            submitted = st.form_submit_button("Submit answer", type="primary")

        if submitted:
            if answer is None:
                st.warning("Choose an answer before submitting.")
            else:
                st.session_state.last_answer_correct = is_correct(question, answer)
                st.session_state.original_answering_team = team
                st.session_state.steal_attempted = False
                st.session_state.steal_correct = False
                st.session_state.stealing_team = None
                st.session_state.steal_attempted_teams = []
                st.session_state.used.add(selected["id"])
                if st.session_state.last_answer_correct:
                    st.session_state.winner_by_clue[selected["id"]] = team
                    st.session_state.scores[team] += selected["value"]
                st.session_state.question_answered = True
                st.rerun()
    else:
        if st.session_state.last_answer_correct:
            st.markdown(
                f"""
                <div style="
                    background: linear-gradient(135deg, #0B7A3E 0%, #20C997 100%);
                    border: 3px solid #8FFFC1;
                    border-radius: 10px;
                    box-shadow: 0 10px 24px rgba(32, 201, 151, 0.35);
                    color: white;
                    font-size: 28px;
                    font-weight: 900;
                    letter-spacing: 0;
                    margin: 18px 0;
                    padding: 22px;
                    text-align: center;
                ">
                    CORRECT! +${selected['value']}
                    <div style="font-size: 20px; font-weight: 700; margin-top: 10px;">
                        The correct answer is:
                    </div>
                    <div style="
                        display: inline-block;
                        margin-top: 8px;
                        padding: 10px 18px;
                        background: #E9FFF3;
                        color: #0B5D32;
                        border: 3px solid #8FFFC1;
                        border-radius: 6px;
                        box-shadow: 0 6px 16px rgba(143, 255, 193, 0.35);
                        font-size: 30px;
                        font-weight: 900;
                    ">{escape(question['answer'])}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
        else:
            st.markdown(
                f"""
                <div style="
                    background: linear-gradient(135deg, #8B1E1E 0%, #E44D4D 100%);
                    border: 3px solid #FF9A9A;
                    border-radius: 10px;
                    box-shadow: 0 10px 24px rgba(228, 77, 77, 0.35);
                    color: white;
                    font-size: 28px;
                    font-weight: 900;
                    letter-spacing: 0;
                    margin: 18px 0;
                    padding: 22px;
                    text-align: center;
                ">
                    INCORRECT
                </div>
                """,
                unsafe_allow_html=True,
            )

            eligible_teams = [
                team_name
                for team_name in st.session_state.teams
                if team_name != st.session_state.original_answering_team
                and team_name not in st.session_state.steal_attempted_teams
            ]

            if eligible_teams and not st.session_state.steal_attempted:
                st.subheader("STEAL")
                with st.form(key=f"steal_form_{selected['id']}", clear_on_submit=True):
                    steal_team = st.selectbox("Stealing team", eligible_teams)
                    steal_answer = answer_input(
                        question,
                        "Choose a steal answer:",
                        key=f"steal_answer_{selected['id']}",
                    )
                    steal_submitted = st.form_submit_button(
                        "Submit steal",
                        type="primary",
                    )

                if steal_submitted:
                    if steal_answer is None:
                        st.warning("Choose an answer before submitting the steal.")
                    else:
                        st.session_state.steal_attempted = True
                        st.session_state.stealing_team = steal_team
                        if steal_team not in st.session_state.steal_attempted_teams:
                            st.session_state.steal_attempted_teams.append(steal_team)
                        st.session_state.steal_correct = is_correct(question, steal_answer)
                        if st.session_state.steal_correct:
                            st.session_state.scores[steal_team] += selected["value"]
                            st.session_state.winner_by_clue[selected["id"]] = steal_team
                        else:
                            st.session_state.winner_by_clue.pop(selected["id"], None)
                        st.rerun()

            elif st.session_state.steal_attempted:
                if st.session_state.steal_correct:
                    st.markdown(
                        f"""
                        <div style="
                            background: linear-gradient(135deg, #0B7A3E 0%, #20C997 100%);
                            border: 3px solid #8FFFC1;
                            border-radius: 10px;
                            box-shadow: 0 10px 24px rgba(32, 201, 151, 0.35);
                            color: white;
                            font-size: 28px;
                            font-weight: 900;
                            letter-spacing: 0;
                            margin: 18px 0;
                            padding: 22px;
                            text-align: center;
                        ">
                            Correct! Points are stolen. +${selected['value']}<br>
                            <span style="font-size: 20px; font-weight: 700;">
                                Stolen by {escape(st.session_state.stealing_team)}
                            </span>
                            <div style="font-size: 20px; font-weight: 700; margin-top: 10px;">
                                The correct answer is:
                            </div>
                            <div style="
                                display: inline-block;
                                margin-top: 8px;
                                padding: 10px 18px;
                                background: #E9FFF3;
                                color: #0B5D32;
                                border: 3px solid #8FFFC1;
                                border-radius: 6px;
                                box-shadow: 0 6px 16px rgba(143, 255, 193, 0.35);
                                font-size: 30px;
                                font-weight: 900;
                            ">{escape(question['answer'])}</div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )
                else:
                    retry_teams = [
                        team_name
                        for team_name in eligible_teams
                        if team_name != st.session_state.stealing_team
                        and team_name not in st.session_state.steal_attempted_teams
                    ]
                    if retry_teams:
                        st.markdown(
                            f"""
                            <div style="
                                background: linear-gradient(135deg, #8B1E1E 0%, #E44D4D 100%);
                                border: 3px solid #FF9A9A;
                                border-radius: 10px;
                                box-shadow: 0 10px 24px rgba(228, 77, 77, 0.35);
                                color: white;
                                font-size: 28px;
                                font-weight: 900;
                                letter-spacing: 0;
                                margin: 18px 0;
                                padding: 22px;
                                text-align: center;
                            ">
                                INCORRECT<br>
                                <span style="font-size: 20px; font-weight: 700;">
                                    {escape(st.session_state.stealing_team)} did not steal the points.
                                </span>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        st.subheader("STEAL AGAIN")
                        with st.form(key=f"steal_retry_form_{selected['id']}", clear_on_submit=True):
                            retry_team = st.selectbox("Stealing team", retry_teams)
                            retry_answer = answer_input(
                                question,
                                "Choose a retry steal answer:",
                                key=f"steal_retry_answer_{selected['id']}",
                            )
                            retry_submitted = st.form_submit_button(
                                "Submit steal retry",
                                type="primary",
                            )

                        if retry_submitted:
                            if retry_answer is None:
                                st.warning("Choose an answer before submitting the steal retry.")
                            else:
                                st.session_state.steal_attempted = True
                                st.session_state.stealing_team = retry_team
                                st.session_state.steal_attempted_teams.append(retry_team)
                                st.session_state.steal_correct = is_correct(question, retry_answer)
                                if st.session_state.steal_correct:
                                    st.session_state.scores[retry_team] += selected["value"]
                                    st.session_state.winner_by_clue[selected["id"]] = retry_team
                                st.rerun()

                    elif not st.session_state.steal_correct:
                        st.markdown(
                            f"""
                            <div style="
                                background: linear-gradient(135deg, #8B1E1E 0%, #E44D4D 100%);
                                border: 3px solid #FF9A9A;
                                border-radius: 10px;
                                box-shadow: 0 10px 24px rgba(228, 77, 77, 0.35);
                                color: white;
                                font-size: 24px;
                                font-weight: 900;
                                letter-spacing: 0;
                                margin: 18px 0;
                                padding: 22px;
                                text-align: center;
                            ">
                                INCORRECT
                                <div style="font-size: 20px; font-weight: 700; margin-top: 10px;">
                                    The correct answer is:
                                </div>
                                <div style="
                                    display: inline-block;
                                    margin-top: 8px;
                                    padding: 10px 18px;
                                    background: #FFF1F2;
                                    color: #8B1E1E;
                                    border: 3px solid #FFB4B4;
                                    border-radius: 6px;
                                    box-shadow: 0 6px 16px rgba(255, 180, 180, 0.35);
                                    font-size: 30px;
                                    font-weight: 900;
                                ">{escape(question['answer'])}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )

        if st.button("Return to board", type="primary"):
            return_to_board()

#Scoreboard Section

elif st.session_state.page == "scoreboard":
    st.header("SCOREBOARD")

    ranked_teams = sorted(
        st.session_state.teams,
        key=lambda team: st.session_state.scores[team],
        reverse=True,
    )

    place_names = {1: "1st", 2: "2nd", 3: "3rd"}
    place_colors = {
        1: ("#FFD84D", "#5B4300"),
        2: ("#C9D3E3", "#39465A"),
        3: ("#D9A066", "#603B1F"),
    }

    for place, team in enumerate(ranked_teams, start=1):
        place_label = place_names.get(place, str(place))
        team_color = get_team_color(team)
        badge_background, badge_text = place_colors.get(
            place,
            ("#2457B8", "#FFFFFF"),
        )
        team_name = escape(team)
        score = st.session_state.scores[team]

        st.markdown(
            f"""
            <div style="
                display: grid;
                grid-template-columns: 82px 1fr auto;
                align-items: center;
                gap: 18px;
                background: rgba(18, 59, 145, 0.72);
                border: 2px solid {team_color};
                border-left: 5px solid {team_color};
                border-radius: 8px;
                padding: 14px 18px;
                margin-bottom: 10px;
            ">
                <div style="
                    width: 64px;
                    height: 64px;
                    border-radius: 50%;
                    background: {badge_background};
                    color: {badge_text};
                    display: flex;
                    align-items: center;
                    justify-content: center;
                    font-size: {28 if place <= 3 else 22}px;
                    font-weight: 900;
                ">{place_label}</div>
                <div style="font-size: 26px; font-weight: 800; color: {team_color};">
                    {team_name}
                </div>
                <div style="color: #FFD84D; font-size: 38px; font-weight: 900;">
                    ${score:,}
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.divider()

    st.subheader("UPDATE TEAM POINTS")
    st.caption("Enter positive points to add or negative points to subtract.")

    with st.form("score_update_form", clear_on_submit=True):
        input_columns = st.columns(len(st.session_state.teams))
        point_changes = {}

        for column, team in zip(input_columns, st.session_state.teams):
            with column:
                point_changes[team] = st.number_input(
                    team,
                    value=0,
                    step=100,
                    key=f"points_{team}",
                )

        submitted = st.form_submit_button(
            "UPDATE ALL SCORES",
            type="primary",
            use_container_width=True,
        )

        if submitted:
            for team, points in point_changes.items():
                st.session_state.scores[team] += points

            new_round = len(st.session_state.score_history)
            st.session_state.score_history.append({
                "Round": new_round,
                **st.session_state.scores,
            })
            st.rerun()

    if st.button("CLEAR SCORES", type="secondary", use_container_width=True):
        for team in st.session_state.teams:
            st.session_state.scores[team] = 0

        st.session_state.score_history = [
            {"Round": 0, **st.session_state.scores}
        ]
        st.rerun()

elif st.session_state.page in ("settings", "setup"):
    is_setup = st.session_state.page == "setup"
    st.header("Set up your teams" if is_setup else "Game settings")

    number_of_teams = st.number_input(
        "Number of teams",
        min_value=3,
        max_value=12,
        value=len(st.session_state.teams),
        step=1,
    )

    new_teams = []

    for i in range(int(number_of_teams)):
        current_name = (
            st.session_state.teams[i]
            if i < len(st.session_state.teams)
            else f"Team {i + 1}"
        )

        name = st.text_input(
            f"Team {i + 1}",
            value=current_name,
            key=f"team_setting_{i}",
        )

        new_teams.append(name.strip() or f"Team {i + 1}")

    if st.button("Save teams & start" if is_setup else "Save teams", key="save_teams", type="primary"):
        old_scores = st.session_state.scores.copy()

        st.session_state.teams = new_teams
        st.session_state.scores = {
            team: old_scores.get(team, 0)
            for team in new_teams
        }

        if is_setup:
            st.session_state.page = "board"
        st.rerun()

    st.divider()

    st.write(f"Clues: {len(QUESTIONS)}")
    st.write(f"Categories: {len(categories)}")

    if st.button("Reset game"):
        st.session_state.winner_by_clue = {}
        st.session_state.map_game_points = {}
        st.session_state.list_games = {}
        st.session_state.challenge_results = {}
        st.session_state.math_games = {}
        st.session_state.charades_games = {}
        st.session_state.lightning_games = {}
        st.session_state.naughty_or_nice_games = {}
        st.session_state.bonus_round = None
        st.session_state.scores = {
            team: 0 for team in st.session_state.teams
        }
        st.session_state.used = set()
        st.session_state.selected_question = None
        st.session_state.question_answered = False
        st.session_state.original_answering_team = None
        st.session_state.steal_attempted = False
        st.session_state.steal_correct = False
        st.session_state.stealing_team = None
        st.session_state.steal_attempted_teams = []
        st.session_state.page = "board"
        st.rerun()
