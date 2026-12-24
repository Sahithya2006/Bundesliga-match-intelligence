
import streamlit as st
import pandas as pd
import plotly.express as px
import os

st.set_page_config(
    page_title="Bundesliga Match Intelligence",
    page_icon="⚽",
    layout="wide"
)

from pathlib import Path

BASE = Path(__file__).resolve().parents[1] / "data" / "processed"

@st.cache_data
def load_data():
    matches = pd.read_csv(BASE + "/bundesliga_cleaned.csv")
    elo = pd.read_csv(BASE + "/final_elo_ratings.csv")
    simulations = pd.read_csv(BASE + "/sim_results.csv")

    matches["matchDateTime"] = pd.to_datetime(
        matches["matchDateTime"], errors="coerce"
    )

    return matches, elo, simulations

matches, elo, simulations = load_data()

# Team ID to team name mapping
team_map = {}

for _, row in matches.iterrows():
    team_map[str(row["team1.teamId"])] = row["home_team"]
    team_map[str(row["team2.teamId"])] = row["away_team"]

simulations["team_name"] = simulations["team_id"].astype(str).map(team_map)
simulations["team_name"] = simulations["team_name"].fillna(
    simulations["team_id"].astype(str)
)

# Sidebar
st.sidebar.title("⚽ Bundesliga Intelligence")

page = st.sidebar.selectbox(
    "Choose Dashboard",
    [
        "Overview",
        "League Table",
        "Elo Ratings",
        "Match Analysis",
        "Goal Analysis",
        "Season Simulation",
        "Relegation Analysis"
    ]
)

st.title("⚽ Bundesliga Match Intelligence")
st.caption(
    "Data Analytics | Elo Ratings | Match Predictions | Season Simulation"
)

# Filters
leagues = sorted(matches["leagueShortcut"].dropna().unique())
selected_league = st.sidebar.selectbox("Select League", leagues)

league_data = matches[
    matches["leagueShortcut"] == selected_league
].copy()

seasons = sorted(
    league_data["season"].dropna().unique(),
    reverse=True
)

selected_season = st.sidebar.selectbox(
    "Select Season", seasons
)

season_data = league_data[
    league_data["season"] == selected_season
].copy()

# Calculate league table
def create_table(data):
    teams = {}

    for _, row in data.iterrows():
        home = row["home_team"]
        away = row["away_team"]
        hs = row["home_score"]
        aws = row["away_score"]

        if pd.isna(hs) or pd.isna(aws):
            continue

        hs, aws = int(hs), int(aws)

        for team in [home, away]:
            if team not in teams:
                teams[team] = {
                    "Team": team,
                    "Played": 0,
                    "Won": 0,
                    "Drawn": 0,
                    "Lost": 0,
                    "GF": 0,
                    "GA": 0,
                    "Points": 0
                }

        teams[home]["Played"] += 1
        teams[away]["Played"] += 1

        teams[home]["GF"] += hs
        teams[home]["GA"] += aws
        teams[away]["GF"] += aws
        teams[away]["GA"] += hs

        if hs > aws:
            teams[home]["Won"] += 1
            teams[away]["Lost"] += 1
            teams[home]["Points"] += 3

        elif hs < aws:
            teams[away]["Won"] += 1
            teams[home]["Lost"] += 1
            teams[away]["Points"] += 3

        else:
            teams[home]["Drawn"] += 1
            teams[away]["Drawn"] += 1
            teams[home]["Points"] += 1
            teams[away]["Points"] += 1

    table = pd.DataFrame(list(teams.values()))

    if not table.empty:
        table["GD"] = table["GF"] - table["GA"]
        table = table.sort_values(
            ["Points", "GD", "GF"],
            ascending=False
        ).reset_index(drop=True)
        table.index += 1

    return table


# 1. OVERVIEW
if page == "Overview":

    st.header("League Overview")

    total_matches = len(season_data)
    total_teams = pd.concat([
        season_data["home_team"],
        season_data["away_team"]
    ]).nunique()

    home_wins = (season_data["match_outcome"] == "Home Win").sum()
    away_wins = (season_data["match_outcome"] == "Away Win").sum()
    draws = (season_data["match_outcome"] == "Draw").sum()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Matches", f"{total_matches:,}")
    c2.metric("Total Teams", total_teams)
    c3.metric("Home Wins", int(home_wins))
    c4.metric("Draws", int(draws))

    st.subheader("Match Outcomes")

    outcome_data = pd.DataFrame({
        "Outcome": ["Home Wins", "Away Wins", "Draws"],
        "Matches": [home_wins, away_wins, draws]
    })

    fig = px.pie(
        outcome_data,
        names="Outcome",
        values="Matches",
        hole=0.45,
        title="Distribution of Match Outcomes"
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Recent Matches")
    st.dataframe(
        season_data.sort_values(
            "matchDateTime", ascending=False
        ).head(10),
        use_container_width=True
    )


# 2. LEAGUE TABLE
elif page == "League Table":

    st.header("League Standings")

    table = create_table(season_data)

    st.dataframe(table, use_container_width=True)

    if not table.empty:
        fig = px.bar(
            table,
            x="Team",
            y="Points",
            color="Points",
            title="Points by Team",
            text="Points"
        )
        st.plotly_chart(fig, use_container_width=True)


# 3. ELO RATINGS
elif page == "Elo Ratings":

    st.header("Team Elo Ratings")

    elo_league = elo[
        elo["league"] == selected_league
    ].sort_values("elo_rating", ascending=False)

    st.dataframe(elo_league, use_container_width=True)

    fig = px.bar(
        elo_league.sort_values("elo_rating"),
        x="elo_rating",
        y="team",
        orientation="h",
        color="elo_rating",
        title="Team Strength Based on Elo Ratings"
    )

    st.plotly_chart(fig, use_container_width=True)


# 4. MATCH ANALYSIS
elif page == "Match Analysis":

    st.header("Match Analysis")

    outcome_counts = season_data["match_outcome"].value_counts()

    fig = px.bar(
        x=outcome_counts.index,
        y=outcome_counts.values,
        labels={"x": "Match Outcome", "y": "Number of Matches"},
        title="Home Wins, Away Wins and Draws",
        text=outcome_counts.values
    )

    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Match Results Over Time")

    monthly = season_data.copy()
    monthly["Month"] = monthly["matchDateTime"].dt.to_period("M").astype(str)

    monthly_counts = monthly.groupby(
        ["Month", "match_outcome"]
    ).size().reset_index(name="Matches")

    fig = px.line(
        monthly_counts,
        x="Month",
        y="Matches",
        color="match_outcome",
        markers=True,
        title="Monthly Match Outcome Trends"
    )

    st.plotly_chart(fig, use_container_width=True)


# 5. GOAL ANALYSIS
elif page == "Goal Analysis":

    st.header("Goal Analysis")

    goals_data = season_data.dropna(
        subset=["home_score", "away_score"]
    ).copy()

    goals_data["Total Goals"] = (
        goals_data["home_score"] + goals_data["away_score"]
    )

    c1, c2, c3 = st.columns(3)

    c1.metric("Total Goals", int(goals_data["Total Goals"].sum()))
    c2.metric("Average Goals", round(goals_data["Total Goals"].mean(), 2))
    c3.metric("Highest Match Goals", int(goals_data["Total Goals"].max()))

    fig = px.histogram(
        goals_data,
        x="Total Goals",
        nbins=10,
        title="Distribution of Goals per Match"
    )

    st.plotly_chart(fig, use_container_width=True)

    team_goals = pd.concat([
        goals_data[["home_team", "home_score"]].rename(
            columns={"home_team": "Team", "home_score": "Goals"}
        ),
        goals_data[["away_team", "away_score"]].rename(
            columns={"away_team": "Team", "away_score": "Goals"}
        )
    ])

    team_goals = team_goals.groupby(
        "Team"
    )["Goals"].sum().reset_index()

    team_goals = team_goals.sort_values(
        "Goals", ascending=False
    )

    fig = px.bar(
        team_goals,
        x="Team",
        y="Goals",
        color="Goals",
        title="Total Goals Scored by Each Team"
    )

    st.plotly_chart(fig, use_container_width=True)


# 6. SEASON SIMULATION
elif page == "Season Simulation":

    st.header("Monte Carlo Season Simulation")

    sim_data = simulations[
        (simulations["league_shortcut"] == "bl1") &
        (simulations["season_start_year"] == 2025)
    ].copy()

    if not sim_data.empty:

        st.info(
            "Simulation snapshot: Bundesliga 2025/26, "
            "after Matchday 24. Based on 10,000 simulations."
        )

        sim_data["Title Probability (%)"] = sim_data["p_title"] * 100
        sim_data["Top 4 Probability (%)"] = sim_data["p_top4"] * 100

        sim_data = sim_data.sort_values(
            "expected_points", ascending=False
        )

        st.dataframe(
            sim_data[[
                "team_name",
                "expected_points",
                "Title Probability (%)",
                "Top 4 Probability (%)"
            ]].rename(columns={
                "team_name": "Team",
                "expected_points": "Expected Points"
            }),
            use_container_width=True
        )

        fig = px.bar(
            sim_data,
            x="team_name",
            y="expected_points",
            color="expected_points",
            title="Expected Final Points"
        )

        st.plotly_chart(fig, use_container_width=True)

        fig = px.bar(
            sim_data.sort_values("p_title", ascending=False),
            x="team_name",
            y="Title Probability (%)",
            title="Probability of Winning the Title"
        )

        st.plotly_chart(fig, use_container_width=True)

    else:
        st.warning("Simulation data is not available.")


# 7. RELEGATION ANALYSIS
elif page == "Relegation Analysis":

    st.header("Relegation Probability Analysis")

    sim_data = simulations[
        (simulations["league_shortcut"] == "bl1") &
        (simulations["season_start_year"] == 2025)
    ].copy()

    if not sim_data.empty:

        sim_data["Relegation Probability (%)"] = (
            sim_data["p_relegation"] * 100
        )

        sim_data = sim_data.sort_values(
            "p_relegation", ascending=False
        )

        st.info(
            "Shows each team's estimated probability of finishing "
            "in the bottom three, based on 10,000 simulations."
        )

        st.dataframe(
            sim_data[[
                "team_name",
                "Relegation Probability (%)"
            ]].rename(columns={
                "team_name": "Team"
            }),
            use_container_width=True
        )

        fig = px.bar(
            sim_data,
            x="team_name",
            y="Relegation Probability (%)",
            color="Relegation Probability (%)",
            title="Team Relegation Probabilities"
        )

        st.plotly_chart(fig, use_container_width=True)

    else:
        st.warning("Simulation data is not available.")

st.sidebar.markdown("---")
st.sidebar.caption("Bundesliga Match Intelligence Project")
st.sidebar.caption("Powered by Python, Streamlit and Plotly")
