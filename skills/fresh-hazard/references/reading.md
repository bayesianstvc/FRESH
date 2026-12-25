# Explaining the results

`report.py build` has already put the facts into sentences. Your part is meaning: what it says about this hazard, in this region, for the user's question.

## What the numbers are

| Result | Meaning | Say it like this |
|---|---|---|
| **Contribution** (percent) | how strongly a factor's effect varies over the observations, as a share of all factors and the residual together | "Annual rain accounts for 40.2% (95% credible interval 37.5% to 42.8%)." |
| … through space, through time | the part from differences between places, and from changes between years | "Most of it comes through space (31.8 points), the rest through the years (8.5)." |
| **Residual** | what the factors do not explain | "The three factors leave 34.3% unexplained." |
| **Coefficient** at a place (Fine 1) | the change of the linear predictor per standard deviation of the factor, there | "In the west, wetter years go with more floods; around Nanning with fewer." |
| `times_per_sd` | the same as a multiplier of the event rate (or of the size): exp(coefficient) | "At the median place, 364 mm more rain goes with 1.7 times the flood rate." |
| `change_of_the_share_per_sd_pct_points` (response: a share) | what one standard deviation more goes with, in points of the share, averaged over the observations; the coefficient itself is on the logit scale | "One standard deviation more rain (308 mm) goes with a share that is 9.1 points lower." |
| `probability_of_the_sign_shown` | how sure the direction is, from 0.5 (undecided) to 1 | "The direction is clear in most places (mean probability 0.88)." |
| `between_years_of_one_place` | the share of places where years with events differ from the other years in the direction of the coefficient | "Within one county, wetter years are the flood years in 76% of the counties." |
| **Year deviation** | how far the effect in one year lies above or below its long-term level | "The effect of rain was strongest in 2003." |
| **Prediction** (Fine 2), occurrence | the probability of at least one event on the area stated (`occurrence_area`) in one year | "A cell of 30 km² near Guilin has a probability of 8% in a mean year." |
| **Prediction** when the places without an event were drawn at random | a susceptibility from 0 to 1 that ranks places; its level follows from how many were drawn | "The fifth of the area with the highest susceptibility holds 64% of the recorded landslides." |
| **Prediction**, count | the expected number per km² (or per unit, without an area) | "3.5 landslides per km² on average." |
| **AUC on data left out** | the chance that a place with an event gets a higher prediction than one without; 0.5 is guessing | "For counties it had never seen, the AUC is 0.65." |
| **Brier score** | the mean squared error of the probabilities; smaller is better, compare it with one rate for all | "0.21, against 0.25 with one rate everywhere." |

A coefficient surface is read from differences **between places** and, with years, also between the years of one place. The two can disagree: a county may be flooded more because it is a city, not because it rains more there. When fewer than about two thirds of the places agree (`between_years_of_one_place`), describe the pattern as a difference between places and do not turn it into "when it rains more, …". A negative coefficient of rain is no statement that rain protects.

A coefficient map that is positive here and negative there, with a middle near zero (`no_common_direction`), is a pattern of places. A factor that differs between places but not between years (income, slope) can also carry local conditions that are missing among the factors. Say where it goes which way; do not say "the higher …, the more …", and do not call it a main driver because of its percentage.

A contribution is never zero: every factor varies a little. A few percent, with coefficients on both sides of zero, say that the data show no clear effect of this factor, not that it has a small one. In the same way a coefficient map that hardly varies (`differs_between_places_by_less_than_its_uncertainty`) says that the data show no difference between places; with few events a real one can stay hidden.

A coefficient belongs to the factors that are in the model with it. Before you explain a surprising direction, look whether a neighboring factor carries the same information (`correlated_factors` in the output of `check`).

Two rankings answer two questions, and the report has both: **per area** ("where is a square kilometer most exposed?") and **whole units** ("which county will report most events?"). Say which one you mean; large counties lead the second list because they are large.

`events_by_year` sets the observed beside the fitted. If one year stands out, name it: something the factors do not hold was at work, or the records of that year were kept differently.

A probability per cell looks small because a cell is small. Compare places with each other, or give the expected number of events for a region, before you call a hazard low or high.

## What to write

1. **Begin with the answer** to the user's question, in one sentence without statistics.
2. Then the evidence: the factor, its contribution with the interval, where it acts and in which direction.
3. **Name places.** A pattern is "the karst counties in the northwest", not "high values in the upper left".
4. Offer a reason only as a possibility, and only where knowledge of the process supports it ("consistent with …", "may reflect …"). Say what would test it.
5. When a factor works in opposite directions in different places, say so plainly. This is what one coefficient for the whole region hides, and often the finding of the analysis.
6. State what limits the reading: unmatched places, short years, a factor known per county only, extrapolated cells (`cells_beyond_factor_range`), the edge of the region.

## Words

- Associations: "goes with", "is associated with", "is higher where". Not "causes", "leads to", "drives", "proves".
- Bayesian results: "95% credible interval", "posterior mean". Not "significant", "p", "confidence interval".
- No counting of places whose interval leaves out zero; give the range and the mean probability of the sign.
- A contribution is not an importance ranking for policy, and not a share of the events caused.
- A susceptibility or probability map is not a forecast of the next event.
- Chinese: 用“相关、对应、偏高、可信区间”，不用“导致、证明、显著、置信区间”。

`report.py` refuses numbers that do not fit `facts.json` (also a wrong sign) and the strongest of these words. A number that happens to equal another fact of the same section passes: read your text against the facts once. A number you computed yourself from the saved tables may be added to the text only with its computation: write it into `computed.json` in the run folder, as a list of `{"what": "…", "value": 12.3, "how": "…"}`, by a small script kept beside the report. A percentage is written as text with its sign, `"value": "64%"`. The report shows it in a table of its own.

## The text file

`narrative.json` has the shape of `narrative-draft.json`. Leave out what you do not change.

```json
{ "title": "Urban floods in Guangxi, 2000 to 2022",
  "summary": ["…", "…", "…"],
  "responses": { "y1": { "contributions": "…", "factors": { "rain_mm": "…" }, "prediction": "…", "units": "…", "years": "…", "validation": "…" } },
  "more": [ { "heading": "What this means for the city", "text": ["…", "…"] } ],
  "methods": "…" }
```

Three to five points in the summary, each a full sentence that stands alone. Write in the language of the user; keep the names of their columns, or the labels of the job file.

## The files beside the report

`FRESH-results*/README.txt` names every file and column. `tables/<response>/grid.csv` is the prediction map with coordinates, ready for a GIS. The figures are in `figures/`. Everything can be recomputed from these tables.
