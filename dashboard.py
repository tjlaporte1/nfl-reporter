# /// script
# requires-python = ">=3.12"
# dependencies = [
#   "marimo",
#   "polars",
#   "pyarrow",
#   "plotly",
#    "nflreadpy",
# ]
# ///

# ─────────────────────────────────────────────────────────────────────────────
# HOW MARIMO WORKS — read this before looking at the code
#
# Marimo is a "reactive" notebook. Instead of running cells top-to-bottom
# like Jupyter, marimo watches which variables each cell uses and defines.
# When a variable changes, every cell that depends on it re-runs automatically.
#
# Think of it like a spreadsheet: change one cell, and everything that
# references it updates instantly.
#
# Each cell in this file is separated by the `@app.cell` decorator.
# The function name inside doesn't matter — marimo uses the return value
# and the function's arguments to figure out the dependency graph.
#
# Example:
#   @app.cell
#   def __(mo):           ← this cell USES `mo` (declared in another cell)
#       x = mo.md("hi")  ← defines `x`
#       return (x,)       ← makes `x` available to other cells
# ─────────────────────────────────────────────────────────────────────────────

import marimo

__generated_with = "0.25.2"
app = marimo.App(width="medium", app_title="NFL Reporter")

with app.setup:
    # Initialization code that runs before all other cells

    from concurrent.futures import ThreadPoolExecutor

    import marimo as mo
    import nflreadpy as nfl
    import polars as pl
    from polars import col as c

    import nflr_matchups
    import nflr_my_team
    import nflr_power_rankings
    import nflr_schedule
    import nflr_standings
    import nflr_team_card
    import rank_functions as rk_fn

    # Which seasons of team stats to load: the current one plus the 3 before it
    stats_max_season = nfl.get_current_season()
    stats_seasons = list(range(stats_max_season - 3, stats_max_season + 1))

    # Start every download at once, then collect the results below
    with ThreadPoolExecutor() as pool:
        schedules_job = pool.submit(nfl.load_schedules)
        teams_job = pool.submit(nfl.load_teams)
        stats_jobs = [
            pool.submit(nfl.load_team_stats, seasons=season)
            for season in stats_seasons
        ]

    all_schedules = schedules_job.result()
    max_season = all_schedules["season"].max()

    # LazyFrames
    schedules_lf = all_schedules.filter(c.season.is_in(stats_seasons)).lazy()
    teams_lf = teams_job.result().lazy()
    team_stats_lf = pl.concat(
        [job.result() for job in stats_jobs], how="diagonal_relaxed"
    ).lazy()

    # Old abbreviation -> current abbreviation (relocated franchises)
    ABBR_FIX = {"OAK": "LV", "SD": "LAC", "STL": "LAR", "LA": "LAR"}
    DEFUNCT = ["OAK", "SD", "STL"]  # old franchise rows to drop from the teams table

    # Fix the frames we already loaded: take each one, change it, assign it back
    teams_lf = (
        teams_lf.filter(~c.team_abbr.is_in(DEFUNCT))
        .with_columns(c.team_abbr.replace(ABBR_FIX))
        .unique(subset="team_abbr", maintain_order=True)
    )

    schedules_lf = schedules_lf.with_columns(
        c.home_team.replace(ABBR_FIX), c.away_team.replace(ABBR_FIX)
    )

    team_stats_lf = team_stats_lf.with_columns(
        c.team.replace(ABBR_FIX), c.opponent_team.replace(ABBR_FIX)
    )

    max_week = (
        schedules_lf.filter((c.season == max_season) & c.home_score.is_null())
        .select(c.week.min())
        .collect()
        .item()
    )

    if max_week is None:
        max_week = (
            schedules_lf.filter(c.season == max_season)
            .select(c.week.max())
            .collect()
            .item()
        )

    max_week = int(max_week) if max_week is not None else 0


@app.cell
def _():
    rank_lf = rk_fn.build_ranked_grades(schedules_lf, team_stats_lf)
    records_lf = rk_fn.get_weekly_records(schedules_lf)

    full_lf = (
        records_lf.join(
            rank_lf, on=("season", "week", "team"), how="full", coalesce=True
        )
        .sort("season", "team", "week")
        .with_columns(
            # bye rows have no record: copy the previous week's down
            pl.col(
                "cumulative_wins", "cumulative_losses", "cumulative_ties", "record"
            )
            .fill_null(strategy="forward")
            .over("season", "team")
        )
        .join(teams_lf, left_on="team", right_on="team_abbr", how="left")
    )

    team_weekly_lf = full_lf.select(
        # who/when
        "season",
        "week",
        "team",
        "opponent_team",
        "team_score",
        "opp_score",
        "win",
        "loss",
        "tie",
        "cumulative_wins",
        "cumulative_losses",
        "cumulative_ties",
        "record",
        # team info (names, conference, colors, logos)
        "team_name",
        "team_nick",
        "team_conf",
        "team_division",
        "team_color",
        "team_color2",
        "team_color3",
        "team_color4",
        "team_logo_wikipedia",
        "team_logo_espn",
        "team_wordmark",
        "team_conference_logo",
        "team_league_logo",
        "team_logo_squared",
        # final ranking
        "played",
        "rank",
        # every sub-ranking
        pl.selectors.ends_with("_rank"),
    ).collect().lazy()
    return (team_weekly_lf,)


@app.cell
def _(team_weekly_lf):
    # Heavy work lives in pages/schedule.py. Called once; does not depend on filters.
    schedules_display = nflr_schedule.build_data(schedules_lf, team_weekly_lf, max_season)
    return (schedules_display,)


@app.cell
def _(team_weekly_lf):
    # My Team page data: every graded team-week, collected once.
    graded_df = nflr_my_team.build_data(team_weekly_lf)
    return (graded_df,)


@app.cell
def _(graded_df):
    # My Team page widgets. Each gets its own cell so it is created once and
    # keeps its state when other things change.
    team_view = nflr_my_team.make_view_selector()
    team_season = nflr_my_team.make_season_selector(graded_df)
    team_compare = nflr_my_team.make_compare_selector()
    return team_compare, team_season, team_view


@app.cell
def _(graded_df, team_season):
    # Built from the chosen season, so it is rebuilt (and jumps to that
    # season's latest week) whenever the season changes.
    team_week_slider = nflr_my_team.make_week_slider(graded_df, team_season.value)
    return (team_week_slider,)


@app.cell
def _():
    league_logo_src = teams_lf.select(c.team_league_logo).unique().collect().head(1).item()
    leage_logo = mo.image(src=league_logo_src, width=50, alt="")

    mo.hstack(
        [
            mo.hstack(
                [
                    mo.image(src=league_logo_src, width=50, alt=""),
                    mo.md(f"**NFL Reporter - {max_season}**"),
                    mo.md("_v0.6.1_"),
                ],
                justify="start",
                align="center",
                gap=1,
            ),
            mo.md(f"_Week {max_week}_"),
        ],
        justify="space-between",
        align="center",
    )
    return


@app.cell
def _(graded_df, selected_team_abbr):
    # Full-size team banner at the top of the page. This is what a phone shows,
    # because the sidebar is hidden there. The sidebar has its own compact card.
    nflr_team_card.render(graded_df, teams_lf, max_season, selected_team_abbr)
    return


@app.cell
def _():
    team_map = {
        row[1]: row[0]
        for row in teams_lf.select(["team_abbr", "team_name"])
        .sort("team_name")
        .collect()
        .rows()
    }
    return (team_map,)


@app.cell
def _(schedules_display, team_map):
    # Widgets only. They are created here and DISPLAYED in other cells, so they
    # keep their state when the team changes.
    page_nav = mo.ui.radio(
        options=[
            "Schedules & Matchups",
            "My Team",
            "Power Rankings",
            "Standings",
        ],
        value="Schedules & Matchups",
    )

    team_dropdown = mo.ui.dropdown(
        options=["All Teams"] + sorted(team_map.keys()),
        value="All Teams",
        label="My Team",
    )

    # The week filter now lives on the Schedules & Matchups page itself
    schedule_week = nflr_schedule.make_week_selector(schedules_display, max_week)
    return page_nav, schedule_week, team_dropdown


@app.cell
def _(team_dropdown, team_map):
    selected_team_abbr = (
        None if team_dropdown.value == "All Teams" else team_map[team_dropdown.value]
    )  # "Philadelphia Eagles" -> "PHI"
    return (selected_team_abbr,)


@app.cell
def _(graded_df, page_nav, selected_team_abbr, team_dropdown):
    # The sidebar. It reads team_dropdown.value (through selected_team_abbr), so it
    # must be a DIFFERENT cell from the one that created team_dropdown.
    if selected_team_abbr is None:
        _indicator = mo.md("_No team selected. Pick one to highlight it on every page._")
    else:
        _indicator = nflr_team_card.render(
            graded_df, teams_lf, max_season, selected_team_abbr, compact=True
        )

    mo.sidebar(
        [
            mo.md("## Navigation"),
            page_nav,
            mo.md("---"),
            mo.md("### My Team"),
            team_dropdown,
            _indicator,
        ]
    )
    return


@app.cell
def _(schedule_week, schedules_display, selected_team_abbr):
    # Re-runs whenever a filter changes. Cheap: it only filters and draws.
    schedule_content = nflr_schedule.render(
        schedules_display, max_season, schedule_week, selected_team_abbr
    )
    return (schedule_content,)


@app.cell
def _():
    # Its own cell, so the Overview/Detailed choice survives week/team changes
    matchup_view = nflr_my_team.make_view_selector()
    return (matchup_view,)


@app.cell
def _(schedule_week, schedules_display, selected_team_abbr):
    # Rebuilt (back to the first game) whenever the week or team changes
    matchup_game = nflr_matchups.make_game_selector(
        schedules_display, schedule_week.value, selected_team_abbr
    )
    return (matchup_game,)


@app.cell
def _(graded_df, matchup_game, matchup_view):
    matchup_content = nflr_matchups.render(
        graded_df, max_season, matchup_game, matchup_view
    )
    return (matchup_content,)


@app.cell
def _(
    graded_df,
    selected_team_abbr,
    team_compare,
    team_season,
    team_view,
    team_week_slider,
):
    # Re-runs when the team (sidebar), season, week slider or view toggle changes.
    my_team_content = nflr_my_team.render(
        graded_df,
        selected_team_abbr,
        team_season,
        team_week_slider,
        team_view,
        team_compare,
    )
    return (my_team_content,)


@app.cell
def _(graded_df):
    power_df = nflr_power_rankings.build_data(graded_df)
    power_season = nflr_power_rankings.make_season_selector(power_df)
    power_group = nflr_power_rankings.make_group_selector()
    return power_df, power_group, power_season


@app.cell
def _(power_df, power_season):
    power_week = nflr_power_rankings.make_week_selector(power_df, power_season.value)
    return (power_week,)


@app.cell
def _(power_df, power_group, power_season, power_week, selected_team_abbr):
    power_content = nflr_power_rankings.render(
            power_df, power_season, power_week, power_group, selected_team_abbr
        )
    return (power_content,)


@app.cell
def _(graded_df):
    standings_df = nflr_standings.build_data(graded_df)
    standings_season = nflr_standings.make_season_selector(standings_df)
    standings_conference = nflr_standings.make_conference_selector()
    standings_division = nflr_standings.make_division_selector()
    return (
        standings_conference,
        standings_df,
        standings_division,
        standings_season,
    )


@app.cell
def _(standings_df, standings_season):
    standings_week = nflr_standings.make_week_selector(
            standings_df, standings_season.value
        )
    return (standings_week,)


@app.cell
def _(
    selected_team_abbr,
    standings_conference,
    standings_df,
    standings_division,
    standings_season,
    standings_week,
):
    standings_content = nflr_standings.render(
        standings_df,
        standings_season,
        standings_week,
        standings_conference,
        standings_division,
        selected_team_abbr,
    )
    return (standings_content,)


@app.cell
def _(
    matchup_content,
    my_team_content,
    page_nav,
    power_content,
    schedule_content,
    standings_content,
):
    if page_nav.value == "Schedules & Matchups":
        out = mo.vstack([schedule_content, mo.md("---"), matchup_content])
    elif page_nav.value == "My Team":
        out = my_team_content
    elif page_nav.value == "Standings":
        out = standings_content
    else:  # the only option left is "Power Rankings"
        out = power_content

    out
    return


if __name__ == "__main__":
    app.run()
