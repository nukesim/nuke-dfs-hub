# NFL Playoff Bestball — The Mitten

Open **NFL Playoff Bestball** in the sidebar. This page has its own ADP,
bracket and draft state; other simulators and bestball tools are unchanged.

- Ten picks; five starters: QB, RB, two W/T, one RB-or-W/T flex.
- Original supplied Underdog CSV, including its 2026 team assignments.
- Kalshi projected seeds and conference odds captured December 28, 2026,
  09:36 ET: <https://kalshi.com/nfl/playoff-bracket>.
- All 49 AFC–NFC final matchups, exact legal slot counting, actual possible
  starters and available-player completions. A second QB never fills flex.
- Editable seeds, teams and conference prices. Separate conference prices
  normalize to 100%; probabilities condition on the selected field. No
  automatic odds refresh or probabilistic qualification/seed forecast.
- Early-round legal coverage uses exhaustive NFL reseeding and pairwise
  strengths fitted to conference-winner prices. These are derived model
  probabilities, not Kalshi quotes for individual rounds.
- Fit ranks marginal expected final slots, full-final-lineup gains, supplied
  relative positional projection strength, QB/receiver stacks and ADP timing. It is a
  heuristic, with no contest-win or advancement-probability claim.
- Configurable draft size/seat. Six-person snake is the default and must be
  changed if the actual room differs. One Draft action advances one own pick;
  X marks a player unavailable without changing the own-pick counter.
- Zero-projection players are hidden by default and excluded from recommendations
  and available-player repairs. Their eligibility alone does not imply playing time.
- Undo, remove a pick, restore X exclusions, complete-draft portfolio,
  browser autosave, CSV exports, and complete JSON backup/restore.
- Portfolio is browser-local, with no cloud synchronization. No user drafts
  ship in the repository. Storage failures are visible and backups still work.

The CSV projection's time horizon and the full scoring/advancement rules were
not supplied. Projections remain labeled as supplied, never converted into
per-game fantasy estimates. Matchup-completion probabilities do not estimate
first place: scoring, opponents, duplication and entry survival are unmodeled.
"Reachable" is an upper bound assuming available players can still be drafted.

## Verification

```sh
node --test tests/test_nfl_playoff_engine.js
python -m unittest discover -s tests -p test_nfl_playoff_data.py
```

Engine tests enumerate all tested position mixes, NFL reseeding paths, byes,
market normalization, zero odds, legal flex behavior, snake picks, CSV parsing,
repair feasibility and recommendation gains. The loader checks source columns,
numeric values, script-safe JSON and required injection markers.
