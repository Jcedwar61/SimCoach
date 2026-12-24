# Real-life laps

What real racing drivers have done at the real circuits. SimCoach downloads these files with its library check and uses
them only to answer questions ("what's the real life lap time here?"), in the Coach Report, in the Starter laps table and
as facts for the AI engineer. They are never a target or a reference lap, because they were driven in real cars.

* `races.json`: the quickest dry lap and the quickest race lap per circuit and class in WEC, IMSA, ELMS and the Asian Le
  Mans Series, 2021 to 2026: `[seconds, session, driver, car, date, series]`. `steady` is the middle value, over many race
  stints, of how much Platinum-rated (professional) and Bronze-rated (amateur) drivers' laps vary, as a percentage of the
  lap, worked out with the formula the app uses for its own drivers. WEC and ELMS GTE laps aren't in the source.
* `f1.json`: `poles`, Formula 1 pole laps since 1994: `[season, driver, seconds]`, with a fourth value when the circuit had
  another layout then. It is the quickest driver of qualifying, whatever the grid was after penalties, with the time from the
  session that decided it. Races whose grid came from two laps added together (early 2005) are left out. `laps`, one real qualifying lap per circuit since 2023: speed (km/h) and brake (on or off) at 500
  equal steps round the lap, with `null` where the telemetry has a hole. **This file is licensed CC BY-NC-SA 4.0**, like
  the sources it comes from.
* `pedals.json`: `moves`, how long two expert drivers in a real race car take from throttle to brake (`swap`), to build 90 % of
  their peak brake pressure (`build`) and from brake to throttle (`wait`): seconds, the middle value over `laps` quick laps,
  one row per driver. `laps`, one real lap of Laguna Seca in the same form as in `f1.json`. Open Data Commons
  Attribution 1.0.

Sources and credits: [THIRD_PARTY_NOTICES.md](../../THIRD_PARTY_NOTICES.md). Rebuild with
`python tools/references/make_real_laps.py <download folder>`.
