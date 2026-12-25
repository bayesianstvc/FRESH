# The job file, and how to choose

```json
{
  "table": "observations.csv", "grid": "grid.csv",
  "x": "lon", "y": "lat", "coordinates": "lonlat",
  "time": "year",
  "responses": [ {"column": "flood", "type": "occurrence"}, {"column": "events", "type": "count"} ],
  "area": "area_km2", "occurrence_area": 28,
  "factors": ["rain_mm", "slope_deg", "river_km"],
  "deviation": ["rain_mm"],
  "years": [2022],
  "about": { "title": "Urban floods in Guangxi, 2000 to 2022", "place": "county", "unit_name": "county",
             "labels": {"rain_mm": "annual rain", "flood": "urban flood"}, "units": {"rain_mm": "mm", "river_km": "km"},
             "sources": ["Flood records: ...", "Rain: CHIRPS v2.0 (Funk et al., 2015)"] }
}
```

| Entry | Meaning | Needed |
|---|---|---|
| `table`, `grid` | the CSV files, beside the job file or with a full path | `grid` only for the prediction map |
| `x`, `y`, `coordinates` | the two columns; `lonlat` (degrees), `m` or `km` | yes |
| `time` | the column of years. With it the model is GeoSTVC, without it GeoSVC | only for data over years |
| `responses` | one to three; `type` is `occurrence`, `count`, `proportion` or `positive` | yes |
| `area` | the column with the area of the unit in km² | units of unequal size, for `occurrence` and `count` |
| `occurrence_area` | the area, in km², a predicted probability refers to: that of one grid cell | with `area` and `occurrence` (1 if left out) |
| `factors` | the columns that may explain the response | yes |
| `deviation` | factors whose effect may also change from year to year | optional, only with `time` |
| `years` | the year shown in the maps FRESH saves (one is enough, the report recomputes the others) | optional, the last year otherwise |
| `threads` | processors to use, an even number up to those of the computer. FRESH keeps the number of the last run; without this entry it stays as it is | optional |
| `about` | words for the report, in the user's language; FRESH does not see them | recommended |

`about` holds `title`, `place` (the column with names), `unit_name`, `labels`, `units`, `sources`, `crs` (for GeoTIFFs when the coordinates are meters: `"EPSG:32648"`) and `zeros_drawn`: `true` when the rows without an event are places drawn at random. The report then speaks of a susceptibility that ranks places instead of a probability.

Built-in cases of the paper: `{"builtin": "wenchuan" or "yangtze", "mode": "saved", "quick" or "paper"}`.

## The response

- Start from the question. "Where will it happen?" is `occurrence`, "how often?" is `count`, "how bad?" is `proportion` or `positive`. Two or three responses from one table show whether the same factors govern occurrence, number and size.
- Counts that are nearly all 0 or 1 say little more than `occurrence`.
- A rate (events per 1,000 people) is none of these types. Use the count, with the area as exposure.
- `proportion` may hold 0 and 1. `positive` may not hold 0: leave the field empty where nothing happened, and let an `occurrence` response carry that.

## The area

Give it when rows are counties, slope units or other areas of unequal size. Leave it out for points and equal cells. With it, a large county is not called prone merely because it is large, and results refer to km².

## The factors

- Take what drives the process and what it meets: rain and its intensity, slope, soil, rivers, land cover, people and buildings.
- Leave out identifiers, coordinates, the year, the area of the unit, and anything measured **after** or **from** the event (damage, relief spending).
- Prefer rates and shares to totals that grow with the size of the unit.
- Rain and temperature: give the amount itself (mm, °C). An anomaly (the difference from the place's own mean) takes the differences between places away; other factors that differ between places, such as income, then take their part. For both questions, give two columns: the long-term mean of the place and the anomaly of the year.
- `check` lists pairs with a correlation above 0.7. Their effects cannot be told apart; keep the one closer to the question.
- Few places carry few factors: begin with those the question is about, add others in a second run.
- Two classes are coded 0 and 1. More classes: one share or 0/1 column per class, one class left out.

## Years

`deviation` suits one or two factors whose effect may well change over time (rain, temperature anomalies). Without it, the effects are the same in all years and only the factor values change.

## Time

Measured on 8 logical processors and 16 GB: 2,553 rows, 3 factors, 192,556 grid rows: about 45 seconds. The Wenchuan case of the paper (1,807 units, 9 factor columns, 3 responses, 274,992 cells): about 15 minutes. On a computer that is busy with other work the same run can take several times as long. A first run with fewer factors is a good test of the data.
