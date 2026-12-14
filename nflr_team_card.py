"""Team card: a small banner for the team picked in the sidebar.

One function is meant to be called from dashboard.py:

    render(graded_df, teams_lf, season, team_abbr, compact=False)
        Returns the banner (logo, name, division, latest record and rank) in
        the team's colors, or an empty block when no team is picked.

        compact=True  -> smaller, stacked text: fits in the narrow sidebar.
        compact=False -> full size: used at the top of the page, which is
                         also what a phone shows (the sidebar is hidden there).

Everything this file needs is passed in as an argument. A separate .py file
cannot see variables defined in dashboard.py (like teams_lf or max_season),
so the dashboard hands them over.
"""

import marimo as mo
from polars import col as c


def _text_color(hex_color):
    """White text on dark backgrounds, near-black on light ones."""
    # "#1a2b3c" -> characters 1-2, 3-4, 5-6 -> three numbers 0-255
    r, g, b = (int(hex_color[i : i + 2], 16) for i in (1, 3, 5))
    brightness = 0.299 * r + 0.587 * g + 0.114 * b  # how light the color looks
    return "#111111" if brightness > 160 else "#ffffff"


def render(graded_df, teams_lf, season, team_abbr, compact=False):
    """Return the team banner, or an empty block if team_abbr is None."""
    if team_abbr is None:
        return mo.md("")

    # Identity (always available): name, colors, logo, division
    team = (
        teams_lf.filter(c.team_abbr == team_abbr)
        .select("team_name", "team_division", "team_color", "team_color2", "team_logo_espn")
        .collect()
        .row(0, named=True)
    )

    # Latest graded record and rank (may not exist yet early in the season)
    latest = graded_df.filter((c.season == season) & (c.team == team_abbr)).sort("week")

    details = [team["team_division"]]
    if not latest.is_empty():
        row = latest.tail(1).row(0, named=True)
        details += [row["record"], f"Overall rank #{row['rank']} (Week {row['week']})"]

    # The only differences between the two sizes live in this one place
    if compact:
        logo_px, name_size, gap, padding, accent_px = 40, "1.05em", 10, "8px 10px", 4
        separator = "<br>"  # one detail per line: the sidebar is narrow
    else:
        logo_px, name_size, gap, padding, accent_px = 56, "1.3em", 14, "12px 16px", 6
        separator = " · "

    bg = team["team_color"] or "#333333"
    accent = team["team_color2"] or bg
    fg = _text_color(bg)
    logo = (
        f'<img src="{team["team_logo_espn"]}" alt="" '
        f'style="height:{logo_px}px;width:{logo_px}px;object-fit:contain;">'
        if team["team_logo_espn"]
        else ""
    )

    return mo.Html(
        f"""
        <div style="display:flex;align-items:center;gap:{gap}px;
                    background:{bg};color:{fg};
                    border-bottom:{accent_px}px solid {accent};
                    border-radius:10px;padding:{padding};">
            {logo}
            <div>
                <div style="font-size:{name_size};font-weight:700;">{team["team_name"]}</div>
                <div style="font-size:0.85em;opacity:0.9;">{separator.join(details)}</div>
            </div>
        </div>
        """
    )