# NFL Playoff Bestball — The Mitten

Open **NFL Playoff Bestball** in the sidebar. This page has its own ADP,
bracket and draft state; other simulators and bestball tools are unchanged.

- Ten picks; five starters: QB, RB, two W/T, one RB-or-W/T flex.
- Confirmed advancement: Wild Card 2 of 6; Divisional 1 of 10; Conference
  1 of 10; a 375-entry Super Bowl final.
- Original supplied Underdog CSV, including its 2026 team assignments.
- Kalshi projected seeds and conference odds captured December 30, 2026,
  10:53 ET: <https://kalshi.com/nfl/playoff-bracket>.
- Dec. 29 NFL Next Gen Stats playoff and No. 1 seed odds (3 PM ET); these inform
  Wild Card risk. Kalshi championship prices are displayed separately. The
  projected field remains the basis of the normalized bracket simulation.
- All 49 AFC–NFC final matchups, exact legal slot counting, actual possible
  starters and available-player completions. A second QB never fills flex.
- Editable seeds, teams and conference prices. Separate conference prices
  normalize to 100%; probabilities condition on the selected field. No
  automatic odds refresh or probabilistic qualification/seed forecast.
- Early-round legal coverage uses exhaustive NFL reseeding and pairwise
  strengths fitted to conference-winner prices. These are derived model
  probabilities, not Kalshi quotes for individual rounds.
- Default **Final upside** mode rewards five-slot Super Bowl paths and
  correlated progress toward them, while retaining a hard R1 feasibility
  guardrail. Balanced and R1 survival modes alter those priorities, without
  imposing a fixed bye-player maximum or seven-scorer requirement.
- Each candidate is evaluated for jointly reachable R1 and final lineups with
  the same remaining picks. Overlapping starters count once; both legal flex
  configurations are checked. Reachable probability mass is an upper bound
  conditional on the projected field and existing available pool, not an
  advancement or actual future draft-availability forecast.
- NFL Next Gen Stats R1 participation risk (qualification minus bye) discounts
  opening-round contributions for teams with uncertain status. It does not
  replace the projected seeds or simulate the rest of the regular season.
- Reseeded outcome paths also report joint five-slot coverage across all four
  playoff rounds. Scores, ownership, uniqueness and opponent placements are
  not simulated. Five Wild Card starters and six or seven positive-projection
  players are build/depth targets. The supplied projection's time horizon
  remains unverified, so relative player strength is a proxy rather than a
  fabricated per-game fantasy forecast.
- Unedited cached brackets automatically adopt newly bundled snapshots; custom
  brackets and all roster, exclusion, ADP and portfolio data are preserved.
- Configurable draft size/seat. Six-person snake is the default and must be
  changed if the actual room differs. One Draft action advances one own pick;
  X marks a player unavailable without changing the own-pick counter.
- Zero-projection players are hidden by default and excluded from recommendations
  and available-player repairs. Their eligibility alone does not imply playing time.
- Undo, remove a pick, restore X exclusions, complete-draft portfolio,
  browser autosave, CSV exports, and complete JSON backup/restore.
- Portfolio is browser-local, with no cloud synchronization. No user drafts
  ship in the repository. Storage failures are visible and backups still work.

The CSV projection's time horizon and the full scoring rules were
not supplied. Projections remain labeled as supplied, never converted into
per-game fantasy estimates. Matchup-completion probabilities do not estimate
first place: scoring, opponents, duplication and entry survival are unmodeled.
"Reachable" is an upper bound assuming available players can still be drafted.

## Verification

```sh
node --test tests/test_nfl_playoff_engine.js
python -m unittest discover -s tests -p test_nfl_playoff_data.py
```

Engine tests enumerate all tested position mixes, joint R1 + final feasibility, NFL reseeding paths, byes,
market normalization, zero odds, legal flex behavior, snake picks, CSV parsing,
repair feasibility and recommendation gains. The loader checks source columns,
numeric values, script-safe JSON and required injection markers.
Regression tests cover SF-heavy drafts, insufficient picks after another bye,
the missing Wild Card QB on the last pick, excluded/zero-projection repairs,
edited bye seeds, and retaining bye-team upside once R1 coverage exists.
