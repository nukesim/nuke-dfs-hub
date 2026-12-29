# PGA Bestball participation audit — December 29, 2026

The December 27 market contains 127 golfers with numeric ADP. The research snapshot matches 124 of them to official 2026 PGA Tour result pages, and 125 to at least one comparable historical season. Ross Steelman and Sandy Scott have no validated 2026 PGA Tour result page in this audit; Spike McRoy has no validated 2026 results either. Missing evidence is retained as a gap rather than a fabricated history. The original December 7 ADP baseline contains a different pool; it must not define the audit scope.

The snapshot also matches 403 players across the entire stored list to the official 2027 priority list and 168 to the published restricted-event qualifier table. Explicit name aliases handle Ben/Benjamin James, John/Johnny Keefer, Kris/Kristoffer Ventura, Zach/Zachary Bauchou and Eugenio Chacarra. Ambiguous identities are not fuzzy-matched.

## Findings and changes

| Finding | Change |
| --- | --- |
| The live archive could fail, leaving only seven fallback histories. | Save the historical snapshot with the app. Official 2026 player results take precedence over the secondary archive. Rendering no longer depends on a release download. |
| Previous restricted-event appearances could inflate a probability despite no 2027 exemption. | Separate documented eligibility from an estimate of future qualification. History and old forecasts cannot bypass that distinction. |
| Five older individual forecast tables bypassed the ordinary eligibility model. | Remove those forecast overrides from the live calculation. Keep dated schedule evidence, subject to current qualification. |
| Regular-event forecasts treated restricted access or injury absences like schedule preferences. | Account for Kohles's transition from conditional access, Crowe's wrist injury, Im's early-2026 wrist absence, and the potential shift from Signature to regular events when access is lost. |
| Full membership was partly inferred from a rank or an incomplete winner flag. | Prefer official priority categories. This restores ordinary-event access for exempt winners such as Austin Eckroat while preserving conditional categories for other players. |
| Estimated starts did not show how much depended on future qualification. | Add the `Qual?` subtotal and event-level eligibility, commitment, history and source notes. |

John Parry is fully exempt for ordinary Tour events and qualified for The Players. He is not currently documented as exempt for the eight Signature Events or the four majors. His ordinary-event history remains useful. His previous default restricted-event estimates (28% for each Signature, 35% for the Masters and 48% for the other majors in the prior-only model) lacked an adequate qualification constraint. The revised default snapshot projects approximately 12.5 starts across the 25 Scramble events, including approximately 2.3 in the championship stage. Those are expectations, not commitments or a guaranteed schedule.

The adjustment is not a player blacklist. Adjusted rank is a dynamic rank among available players and depends on the current roster, draft mode, market and manual overrides. Parry can still rank highly against weak remaining alternatives. This audit does not establish whether a particular completed draft was good or bad.

## Sources and interpretation

| Input | Source | Interpretation |
| --- | --- | --- |
| 2027 status | https://www.pgatour.com/players/priority-rankings | Highest matched eligibility category; source says through week ending December 21, 2026. |
| Signature, Players and major exemptions | https://www.pgatour.com/article/news/golfbet/major-qualifiers | Documented eligibility, not an announcement that the golfer will attend. |
| Individual 2026 attendance and current displayed OWGR | Official player results pages; exact URLs stored per player | Recorded starts, not a 2027 schedule. WD/DQ requires recorded play. |
| 2025/2026 secondary attendance | https://github.com/array-carpenter/golfastr/releases/tag/leaderboards | Recorded event attendance; incomplete fields do not establish nonparticipation. Official 2026 records override the secondary record. |
| Kohles status change | https://www.pgatour.com/article/news/latest/2026/11/23/fedexcup-fall-top-100-pga-tour-cards-aon-next-10-finalized-for-2027-season-whos-in-whos-out | Prior restricted access is discounted as a predictor of future skips. |
| Im injury context | https://www.pgatour.com/article/news/betting-dfs/2026/12/22/2027-full-membership-fantasy-rankings/2027-pga-tour-full-membership-fantasy-rankings-nos-1-50 | Early 2026 absences are not treated as a repeat scheduling preference. |
| Crowe injury context | https://www.pgatour.com/article/news/betting-dfs/2026/12/22/2027-full-membership-fantasy-rankings/2027-pga-tour-full-membership-fantasy-rankings-nos-101-150 | Full healthy schedule remains a forecast after his fall return. |
| Zalatoris and S.H. Kim availability | https://www.pgatour.com/article/news/betting-dfs/2026/12/22/2027-full-membership-fantasy-rankings/2027-pga-tour-full-membership-fantasy-rankings-nos-201-217 | Zero default 2027 starts following the reported season absence/military service; deliberate manual overrides still win. |

Future qualification chances are conservative heuristic assumptions, using event type and displayed OWGR. They have not been statistically fitted or backtested. They must not be described as calibrated probabilities. The Scottish Open is co-sanctioned and has distinct entry routes; its attendance remains a forecast, not an automatic consequence of a regular Tour card. The Sentry uses Farmers/Torrey Pines history as a venue proxy, and Sompo uses a reduced-weight Napa proxy. Start events are modeled independently within each tournament. Injury changes, invitations, withdrawals and future ranking checkpoints require subsequent updates.

## Refresh and validation

Run `python tools/refresh_pga_bestball_research.py --cache-dir /path/to/fresh-cache --as-of YYYY-MM-DD`. A fresh cache is required to refresh source bytes; a previous cache is useful only for reproducing a prior snapshot. The script writes the JSON snapshot and its identical embedded asset copy together. It refuses the wrong priority-list season, incomplete qualifier/history tables, and excessive missing player results. It never edits portfolios or manual event overrides.

Run `node --test tests/test_pga_bestball_model.cjs` and compile the refresh script and Streamlit wrapper. Regression coverage includes offline data, published-market scope, qualification constraints, existing overrides, initial Signature access, membership categories, injury/access context, same-week exclusivity and starts-dialog output. A rendered-browser visual check is not included in these tests.
