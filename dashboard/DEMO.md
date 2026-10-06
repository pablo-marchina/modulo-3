# Dashboard demo path

A two-minute walk through the live dashboard for the pitch. Every number below was read from the live site for July 2025, the period it opens on. Say the lines in quotes; the rest is what to click and where to point.

**Address:** https://g03-dashboard.vercel.app

## Before the pitch

- Open the address in Chrome on the presenting laptop, at 100% zoom and at least 1280 px wide, and press Ctrl+F5 once so the latest version loads.
- Click through every step once, so each view's data is already cached and appears at once.
- Keep `assets/dashboard/screenshots/` open in another window. If the network fails, present from the screenshots in the same order.

## The path

| Time | View | Click | Point at |
|---|---|---|---|
| 0:00 to 0:25 | Overview | Nothing; it opens here | The two first tiles, then the two bar charts |
| 0:25 to 0:45 | Rankings | Rankings in the menu | The top two bars, then the Pareto view below |
| 0:45 to 1:10 | Municipalities | Municipalities; it opens on Manaus (AM) | The Breast imaging bars: 7.71 green, 11.14 blue |
| 1:10 to 1:30 | Plans by city | Plans by city; Manaus stays selected. Tick Breast imaging | The PASS message and the two totals |
| 1:30 to 1:50 | Model and method | Model and method; scroll to "How the final model was chosen" | The first table: 0.6652 against 0.6688 |
| 1:50 to 2:00 | Add new data | Add new data | The notice above the form |

### 1. Overview (0:00 to 0:25)

"This is the North region in July 2025: 2,016,477 private-plan beneficiaries and 25,436.2 expected breast cancer care events. Green values were counted in the ANS data; blue values are the model's estimates. Breast imaging is 25,093.6 of those events, and Pará and Amazonas lead the states."

### 2. Rankings (0:25 to 0:45)

"Ranked by expected events, Manaus, with 7,586.2, and Belém, with 6,123.5, hold 53.9% of the region's potential. Below, 12 of the 450 municipalities form the Pareto set: no other place has both a higher observed rate and more beneficiaries."

### 3. Municipalities (0:45 to 1:10)

"In Manaus, beneficiaries used 7.71 breast imaging services per 1,000, while the model expects 11.14. The model gives each city its state's rate for its age and sex mix, learned without that city. Manaus uses less than the Amazonas pattern predicts, and that gap is unrealized potential."

### 4. Plans by city (1:10 to 1:30)

"The same potential splits across health plan operators and plans, by each plan's share of beneficiaries. The census support check passes. Choosing only breast imaging, Manaus keeps its 673,574 beneficiaries and its expected events become 7,502.1."

### 5. Model and method (1:30 to 1:50)

"We chose the model with a test whose rule was registered in advance, on August to December 2025, five months no model had seen. The transparent rate table scored 0.6652; the best challenger, AutoML, scored 0.6688, so nothing beat it."

### 6. Add new data (1:50 to 2:00)

"New months go through this screen. On the public site uploads are turned off, so every figure here is one we loaded and checked."

## Leave out

- **Segments.** Two minutes do not fit every view, and Rankings and Municipalities already show where the potential sits. Segments group places that behave alike, which is context rather than the main result. Open it during the rehearsal: if it lists no segments, the server has not loaded them for the period and the view says so, so do not open it live.
- **The plan table below the totals.** The two totals already make the point, and single plan rows are too small to read on a projector. Scrolling into the table costs time the two minutes do not have; offer it in the questions if someone asks about a specific operator.

## Prepared answers

- **Why does the model expect more than Manaus used?** The estimate is the Amazonas rate for each age and sex, learned from the other municipalities. A city below that pattern shows a negative gap, which is the room for growth the ranking is meant to find. It is a benchmark, not a forecast of Manaus alone.
- **Are these patients?** No. They are service events in claims. One person can account for several, so totals are labeled service-event equivalents and never called patients.
- **Why is December's error higher?** November and December 2025 look partly incomplete in the ANS source, so their claims are low. They stayed in the test as registered, and the rate table still won.
- **Was the out-of-time test really run only once?** Its rule was fixed before any score was seen, and the official result is the first run. A second run on a reviewer's machine is reported in `assets/final_model/out_of_time_run_report_2025.md`; it gave the same decision and the same numbers for the rate table and AutoML.
- **Why can the public site not upload?** The public deployment only serves data. Uploading a month needs the server's key and runs on a deployment the team controls, with the same validation.
- **What about people without a private plan?** They are outside the data: the ANS source covers private health plans only, as the Model and method limitations say.
