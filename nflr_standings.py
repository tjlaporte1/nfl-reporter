"""Standings page: every division and conference, with record, who is on top,
and where MY grading system ranks each team. Built to work on a phone.

Six functions are meant to be called from dashboard.py:

    build_data(graded_df)
        Adds a win-percentage column. Call this ONCE.

    make_season_selector(standings_df)
    make_week_selector(standings_df, season)
    make_conference_selector()
    make_division_selector()
        Create this page's widgets. The week selector is built from the chosen
        season, so put it in its own cell: it is rebuilt when the season changes.

    render(standings_df, season_selector, week_selector,
           conference_selector, division_selector, team_abbr=None)
        Filters to one season and week and returns the finished page.
        team_abbr is the team picked in the sidebar (or None): that team's
        row is highlighted yellow with a star. Cheap, so it can re-run every
        time a widget or the sidebar team changes.
"""

import html

import marimo as mo
import polars as pl
from polars import col as c

# ─────────────────────────────────────────────────────────────────────────────
# Settings
# ─────────────────────────────────────────────────────────────────────────────

CONFERENCES = ["AFC", "NFC"]
CONFERENCE_OPTIONS = ["Both", "AFC", "NFC"]

# "Divisions" = one small table per division; "Conference" = one 16-team table.
DIVISION_OPTIONS = ["Divisions", "Conference"]

# Soft background for the Div cell in the Conference view, so the four
# divisions are easy to tell apart. Same color for East in the AFC and the NFC.
# Written as "r, g, b" so we can add a low opacity below (0.2 = very faint).
DIVISION_RGB = {
    "East": "66, 133, 244",  # blue
    "North": "52, 168, 83",  # green
    "South": "251, 140, 0",  # orange
    "West": "142, 68, 173",  # purple
}
DIVISION_TINT = 0.2

HIGHLIGHT = "rgba(255, 193, 7, 0.4)"  # yellow: reserved for the sidebar team


# ─────────────────────────────────────────────────────────────────────────────
# Function 1: build the data (call once)
# ─────────────────────────────────────────────────────────────────────────────


def build_data(graded_df):
    """Return graded_df plus a "win_pct" column.

    Win % = (wins + half a win for each tie) / games played, which is how the
    NFL counts a tie. Dividing by zero games would be an error, so a team with
    no games yet gets null instead.
    """
    games = c.cumulative_wins + c.cumulative_losses + c.cumulative_ties
    return graded_df.with_columns(
        pl.when(games > 0)
        .then((c.cumulative_wins + 0.5 * c.cumulative_ties) / games)
        .otherwise(None)
        .alias("win_pct")
    )


# ─────────────────────────────────────────────────────────────────────────────
# Function 2: this page's widgets
# ─────────────────────────────────────────────────────────────────────────────


def make_season_selector(standings_df):
    """Season dropdown. Lists every graded season and starts on the latest."""
    seasons = sorted(standings_df["season"].unique().to_list())
    options = {str(s): s for s in seasons} or {"No data": None}
    return mo.ui.dropdown(
        options=options, value=list(options.keys())[-1], label="Season"
    )


def make_week_selector(standings_df, season):
    """Week dropdown for one season. Standings are "as of the end of" that week."""
    weeks = []
    if season is not None:
        weeks = sorted(
            standings_df.filter(c.season == season)["week"].unique().to_list()
        )
    options = {f"Week {w}": w for w in weeks} or {"No data": None}
    return mo.ui.dropdown(
        options=options, value=list(options.keys())[-1], label="Week"
    )


def make_conference_selector():
    """Show both conferences, or just the AFC or NFC."""
    return mo.ui.dropdown(
        options=CONFERENCE_OPTIONS, value="Both", label="Conference"
    )


def make_division_selector():
    """Show four small tables per conference (by division), or one 16-team
    table per conference."""
    return mo.ui.dropdown(options=DIVISION_OPTIONS, value="Divisions", label="View")


# ─────────────────────────────────────────────────────────────────────────────
# Helpers: small pieces of HTML
#
# The tables are plain HTML instead of mo.ui.table. That costs us click-to-sort,
# but gives us control over the layout: compact on a phone, and a whole ROW can
# be highlighted (a table's style_cell can only style one cell at a time).
# ─────────────────────────────────────────────────────────────────────────────

_BORDER = "1px solid rgba(128,128,128,0.25)"


def _pct_text(win_pct):
    """.889 for 0.8889, or 1.000 for a perfect record. Blank if no games yet."""
    if win_pct is None:
        return ""
    text = f"{win_pct:.3f}"  # "0.889" / "1.000"
    return text if win_pct >= 1 else text[1:]  # drop the leading 0


def _record_text(w, l, t):
    """"8-1" or "8-1-1" from three plain numbers."""
    return f"{w}-{l}-{t}" if t else f"{w}-{l}"


def _group_summaries(df, group_col):
    """For each group (division or conference): combined record + average rank.

    Returns a dict like {"NFC East": {"w": 22, "l": 20, "t": 0, "avg_rank": 16.5}}.
    """
    summary = df.group_by(group_col).agg(
        c.cumulative_wins.sum().alias("w"),
        c.cumulative_losses.sum().alias("l"),
        c.cumulative_ties.sum().alias("t"),
        pl.col("rank").mean().alias("avg_rank"),
    )
    return {row[group_col]: row for row in summary.to_dicts()}


def _order_and_position(week_df):
    """Sort one week's teams best-first and number them inside each group.

    Best record first; if two teams have the SAME win %, the better rank
    (smaller number) goes first. nulls_last keeps teams with no games at the bottom.
    """
    return week_df.sort(
        ["win_pct", "rank"], descending=[True, False], nulls_last=True
    ).with_columns(
        # Position inside the division / conference. The frame is already sorted,
        # so counting rows 0,1,2... inside each group gives 1st, 2nd, 3rd...
        (pl.int_range(pl.len()).over("team_division") + 1).alias("div_pos"),
        (pl.int_range(pl.len()).over("team_conf") + 1).alias("conf_pos"),
    )


def _header_row(show_division):
    th = "text-align:right;padding:4px 6px;font-size:0.8em;opacity:0.6;font-weight:600;"
    cells = f'<th style="{th}text-align:left;padding-left:10px;">#</th>'
    cells += f'<th style="{th}text-align:left;">Team</th>'
    if show_division:
        cells += f'<th style="{th}text-align:left;">Div</th>'
    cells += f'<th style="{th}">Record</th><th style="{th}">Win %</th><th style="{th}">Rank</th>'
    return f"<tr>{cells}</tr>"


def _team_row(row, position, selected_abbr, show_division):
    """One table row. Selected team = yellow row + star. Division leader = bold
    name + a bar in the team's color on the left edge of the row."""
    is_selected = row["team"] == selected_abbr
    is_leader = row["div_pos"] == 1

    row_bg = f"background:{HIGHLIGHT};" if is_selected else ""
    bar_color = (row["team_color"] or "#888888") if is_leader else "transparent"
    name = html.escape(row["team_nick"] or row["team"])
    if is_selected:
        name = "★ " + name
    weight = 700 if is_leader or is_selected else 400

    td = f"padding:7px 6px;border-bottom:{_BORDER};white-space:nowrap;"
    num = f"{td}text-align:right;"
    cells = (
        f'<td style="{td}border-left:4px solid {bar_color};padding-left:6px;">{position}</td>'
        f'<td style="{td}font-weight:{weight};">{name}</td>'
    )
    if show_division:
        short = row["team_division"].split(" ")[-1]  # "NFC East" -> "East"
        tint = f"background:rgba({DIVISION_RGB.get(short, '128, 128, 128')}, {DIVISION_TINT});"
        cells += f'<td style="{td}{tint}">{html.escape(short)}</td>'
    cells += (
        f'<td style="{num}">{row["record"]}</td>'
        f'<td style="{num}">{_pct_text(row["win_pct"])}</td>'
        f'<td style="{num}">{row["rank"]}</td>'
    )
    return f'<tr style="{row_bg}">{cells}</tr>'


def _table_html(df, position_col, selected_abbr, show_division=False):
    """One standings table. df must already be sorted best-first."""
    rows = "".join(
        _team_row(row, row[position_col], selected_abbr, show_division)
        for row in df.iter_rows(named=True)
    )
    return (
        '<table style="width:100%;border-collapse:collapse;font-size:0.95em;">'
        f"{_header_row(show_division)}{rows}</table>"
    )


def _title_html(name, info, big):
    """Heading plus a small line: combined record and average rank."""
    record = _record_text(info["w"], info["l"], info["t"])
    size = "1.25em" if big else "1.05em"
    return (
        f'<div style="margin:14px 0 4px 0;">'
        f'<div style="font-size:{size};font-weight:700;">{html.escape(name)}</div>'
        f'<div style="font-size:0.8em;opacity:0.65;">'
        f"Combined {record} · avg rank {info['avg_rank']:.1f}</div></div>"
    )


# ─────────────────────────────────────────────────────────────────────────────
# Function 3: render the page (cheap, re-runs when a widget changes)
# ─────────────────────────────────────────────────────────────────────────────


def render(
    standings_df,
    season_selector,
    week_selector,
    conference_selector,
    division_selector,
    team_abbr=None,
):
    """Return the finished page."""
    season = season_selector.value
    week = week_selector.value

    controls = mo.hstack(
        [season_selector, week_selector, conference_selector, division_selector],
        justify="start",
        wrap=True,  # on a narrow screen the dropdowns drop onto a second line
        gap=1,
    )
    header = mo.md(f"### Standings: {season}, through Week {week}")

    if season is None or week is None:
        return mo.vstack([header, controls, mo.md("_No graded weeks yet._")])

    week_df = standings_df.filter((c.season == season) & (c.week == week))

    if week_df.is_empty():
        return mo.vstack(
            [header, controls, mo.md(f"_No graded teams for {season}, week {week}._")]
        )

    week_df = _order_and_position(week_df)

    conf_info = _group_summaries(week_df, "team_conf")
    div_info = _group_summaries(week_df, "team_division")

    conferences = CONFERENCES if conference_selector.value == "Both" else [
        conference_selector.value
    ]
    mode = division_selector.value

    # One "cell" of HTML per conference. The grid below puts the cells side by
    # side when there is room and stacks them on a phone.
    cells = []
    for conf in conferences:
        conf_df = week_df.filter(c.team_conf == conf)
        if conf_df.is_empty():
            continue

        parts = [_title_html(conf, conf_info[conf], big=True)]

        if mode == "Conference":
            parts.append(_table_html(conf_df, "conf_pos", team_abbr, show_division=True))
        else:
            for division in sorted(conf_df["team_division"].unique().to_list()):
                division_df = conf_df.filter(c.team_division == division)
                parts.append(_title_html(division, div_info[division], big=False))
                parts.append(_table_html(division_df, "div_pos", team_abbr))

        cells.append(f"<div>{''.join(parts)}</div>")

    # auto-fit + minmax: as many columns as fit at 320px or wider, each sharing
    # the space equally. Wide screen -> AFC | NFC. Phone -> one under the other.
    grid = (
        '<div style="display:grid;'
        'grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:8px 28px;">'
        f"{''.join(cells)}</div>"
    )

    legend = "Bold + colored bar = division leader · Rank = your overall grade"
    if team_abbr is not None:
        legend = "★ = sidebar team · " + legend

    return mo.vstack([header, controls, mo.md(f"_{legend}_"), mo.Html(grid)])


# ─────────────────────────────────────────────────────────────────────────────
# Function 4: one team's division table (used by the My Team page)
# ─────────────────────────────────────────────────────────────────────────────


def division_table(graded_df, season, week, team_abbr):
    """Just the division that team_abbr plays in, as of `week`.

    Takes the plain graded_df (no win_pct column needed): build_data() is run
    here on a one-week slice, which is only 32 rows, so it is cheap.
    The team itself gets the yellow row and star, like on the Standings page.
    """
    if team_abbr is None or season is None or week is None:
        return mo.md("")

    week_df = build_data(graded_df.filter((c.season == season) & (c.week == week)))
    mine = week_df.filter(c.team == team_abbr)
    if mine.is_empty():
        return mo.md("")

    division = mine["team_division"][0]  # e.g. "NFC East"

    # Sort the whole league first, then keep one division: the order inside it
    # is the same as sorting just that division.
    division_df = _order_and_position(week_df).filter(c.team_division == division)
    info = _group_summaries(division_df, "team_division")[division]

    return mo.Html(
        '<div style="width:100%;">'
        + _title_html(f"{division} Standings", info, big=False)
        + _table_html(division_df, "div_pos", team_abbr)
        + "</div>"
    )