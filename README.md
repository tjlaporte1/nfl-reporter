# NFL Reporter

**[Open the Web App](https://molab.marimo.io/notebooks/nb_h4w5uTCM1jZHSfsmWWbwDZ/app)**

NFL Reporter is an interactive NFL dashboard for exploring schedules, team performance, matchups, and weekly power rankings. It combines league data into a season-to-date grade for every team and makes the grades easy to inspect from the overall level down to individual offensive, defensive, and special-teams metrics.

## What the app provides

- **Schedules & matchups:** Browse the selected season's schedule by week or team, view final scores and records, identify top-10 matchups, and compare two teams head to head. Choose the week from the schedule page.
- **My Team:** Select a team and season to see an overview or detailed rank radar, plus the team's overall rank trend over time. The comparison chart can be limited to the team, its division, or its conference.
- **Power Rankings:** View all teams for a selected season and week. Rankings are available for overall performance, offense, defense, special teams, strength of schedule, and key subcategories. Each table shows movement since the prior week.
- **At-a-glance matchup context:** Matchup views use the latest grades available before a game, with both sides' ranks presented at the main-grade and sub-grade level.
- **Team selection across the app:** Choose a team once to highlight it throughout the app and see its division, latest record, and overall rank in a team card. The card adapts to the page layout, including narrow/mobile screens.
- **Interactive filtering:** Filter by team and week, and move through seasons and graded weeks with the app's controls.

Teams on a bye retain their most recent grades. In matchup analysis, rankings are based on the latest graded week before the selected game, never future or same-week information.

## Data source

The app uses [`nflreadpy`](https://github.com/nflverse/nflreadpy), the Python interface to [nflverse](https://nflverse.nflverse.com/) data.

NFL Reporter loads:

- Schedules and game results
- Regular-season team statistics
- Player statistics
- Rosters
- Injuries
- Team names, divisions, colors, and logos

Data is refreshed from nflverse when the app loads. The ranking pipeline uses the latest fully completed regular-season week in the current season and the prior four seasons of team statistics for available data. nflverse and nflreadpy remain the source of record; this project does not scrape or maintain an independent NFL statistics database.

## Ranking methodology

The rankings are an evaluation model rather than a prediction or a market-based system. Every metric is recalculated for each season/week, using regular-season games completed through that week.

### 1. Build season-to-date metrics

The pipeline creates cumulative team totals, then converts them to rate or efficiency metrics:

- Passing yards per attempt
- Rushing yards per carry
- Passing and rushing touchdowns per game
- Passing yards allowed per attempt
- Rushing yards allowed per carry
- Sack-plus-quarterback-hit pressure rate
- Forced turnover rate
- Net punting yards per attempt
- Percentage of punts inside the opponent's 20
- Field-goal value by distance, relative to the league's conversion rate

Teams without a real game in a week keep their previous season-to-date totals. Week 1 of a season begins with no prior strength-of-schedule adjustment.

### 2. Compare teams within the same week

For each metric, the app computes a z-score across teams in the same season and week:

```text
(team metric - league average for that week) / league standard deviation
```

Lower defensive yards allowed receive a positive z-score, while normal higher-is-better metrics are not inverted.

Missing special-teams evidence is treated as league average (zero) instead of penalizing a team with no kicks or punts yet.

### 3. Combine component grades

**Offense**

- Passing yards per attempt: 40%
- Rushing yards per carry: 40%
- Touchdowns per game: 20%

**Defense**

- Passing yards allowed: 40%
- Rushing yards allowed: 40%
- Disruption: 20%

Disruption combines pressure rate and forced-turnover rate, each weighted 50%.

**Special teams**

- Field-goal value: 70%
- Punting value: 30%

Punting value combines net punting average (70%) and inside-20 rate (30%). Field-goal value compares each team's made and missed field goals in every distance bucket against league-average conversion rates, then expresses the cumulative advantage per attempt.

### 4. Calculate overall strength

The preseason-independent overall partial grade is:

```text
35% offense + 35% defense + 5% special teams
```

The remaining 25% comes from strength of schedule.

Strength of schedule is the season-to-date average of each opponent's overall partial grade. Week 1 is locked at zero, and bye weeks are omitted from the opponent average rather than counted as a zero-strength opponent.

```text
Overall score = overall partial grade + 25% * strength-of-schedule score
```

The final ranking sorts teams from highest overall score to lowest within each season and week. Separate descending rankings are also produced for offense, defense, special teams, strength of schedule, and the subcategory grades. Rank 1 is always the best rank.

## Rank movement

Power-ranking change columns compare a team's rank with the previous graded week:

```text
positive change = the team moved up
negative change = the team moved down
0 = no change
```

The first week in a season has no prior rank for comparison.

## Technology

- **Marimo** for the reactive web application
- **Polars** for data transforms and ranking calculations
- **Plotly** for rank trends and radar charts
- **nflreadpy** for nflverse NFL data
- **uv** for Python environments and dependency management

<details>
<summary>Changelog</summary>

### v0.6

- Added a selected-team card with team identity, latest record, and overall rank; the card adapts for the sidebar and page layout.
- Made the team selection global so it can highlight the chosen team across app pages.
- Moved the week selector onto the Schedules & Matchups page and connected it to the matchup picker.

### v0.5

- Added conference and division standings, including team records and standings snapshots by week.

### v0.4

- Added weekly power rankings with overall, offense, defense, special-teams, and strength-of-schedule views.
- Added head-to-head matchup comparisons using each team's most recent pre-game grades.

### v0.3

- Added the My Team report with overview and detailed team-grade radars.
- Added team rank history and comparison with division or conference peers.
- Improved schedule browsing and matchup context.

### v0.2

- Added nflverse data loading and the weekly team-rating methodology.
- Introduced season-to-date offensive, defensive, and special-teams grades.

### v0.1

- Created the initial Marimo dashboard and schedule prototype.

</details>
