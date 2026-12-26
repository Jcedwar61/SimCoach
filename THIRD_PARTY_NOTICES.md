# Third-party notices

## Starter-lap track data

SimCoach's starter laps (`STARTER_TRACKS_B64` in `sim_coach.py`) are derived from the
**TUMFTM racetrack-database** — https://github.com/TUMFTM/racetrack-database —
Copyright (c) Institute of Automotive Technology, Technical University of Munich, licensed under the
**GNU Lesser General Public License v3.0** (`licenses/LGPL-3.0.txt`, which builds on `licenses/GPL-3.0.txt`).

The race lines in that database were computed from centre lines fetched from **OpenStreetMap**,
© OpenStreetMap contributors (https://www.openstreetmap.org/copyright).

Changes made by SimCoach: each race line's curvature is resampled to 2000 points per lap, rounded and stored as
compressed differences. The tool that does this, `tools/references/make_starter_laps.py`, rebuilds the embedded
block from the original files, so the data can be inspected, modified and replaced.

## RaceRoom car names

The RaceRoom car list (`RACEROOM_CARS_B64` in `sim_coach.py`: model id, car name, class name) is taken from
`r3e-data.json` in **sector3studios/r3e-spectator-overlay** — https://github.com/sector3studios/r3e-spectator-overlay —
by Sector3 Studios / KW Studios, the makers of RaceRoom Racing Experience. Only the ids and names are used.
`tools/references/make_raceroom_cars.py` rebuilds the list from that file.

## Starter-lap tracks in the library

150 starter-lap tracks in the library (`references/tracks/`: Adria, Ahvenisto, Albi, Anderstorp,
AngleseyCoastal, AngleseyInternational, Aragon, Area27, Ascari, Assen, Autopolis, Barber, Bathurst, BilsterBerg,
Binetto, BrandsHatchIndy, Brno, Buddh, Buriram, CadwellPark, Calabogie, Calafat, CampoGrande, CarolinaMP,
Cascavel, CastleCombe, Charade, CharlotteRoval, Chuckwalla, Cremona, Curitiba, DaytonaRoad, Dijon, Donington,
Dubai, Franciacorta, Fuji, Gingerman, Goiania, Grobnik, HamptonDownsInternational, HiddenValley, Igora,
IndianapolisGP, IndianapolisRoad, Inje, Jarama, Jerez, Karlskoga, Killarney, Kirkistown, Knockhill, Knutstorp,
Kuwait, KymiRing, LagunaSeca, Lakeside, Lausitzring, LeMans, LeMansBugatti, Ledenon, Levels, LimeRock, Londrina,
LongBeach, Madras, Magione, Mandalika, Mantorp, Mettet, MidOhio, Mine, Misano, Mondello, Monteblanco, Mosport,
Most, Motegi, NOLA, Navarra, Nordschleife, Nurburgring24h, NurburgringEndurance, NurburgringSprint, Okayama,
Ordos, OultonPark, Pannonia, Pau, PaulRicard, Pembrey, Pergusa, PhillipIsland, Pittsburgh, Portland, Poznan,
Pukekohe, QueenslandRaceway, RoadAmerica, RoadAtlanta, Rockingham, RoeblingRoad, Ruapuna, Rudskogen,
Sachsenring, Salzburgring, Sandown, SantaCruz, Sebring, Sentul, Serres, SilverstoneInternational, Slovakiaring,
Smolensk, Snetterton, Snetterton200, Sonoma, SonomaIndy, Sugo, SummitPoint, SydneyMotorsportPark, SymmonsPlains,
Taruma, Taupo, Teretonga, Termas, TheBend, TheRidge, Thruxton, Thunderhill, Tokachi, Tremblant, Tsukuba,
UtahFull, UtahOuter, VIR, ValDeVienne, Valencia, Valerbanen, Vallelunga, Varano, VeloCitta, WakefieldPark,
Wanneroo, WatkinsGlen, WillowSprings, Winton, Yeongam, Zolder, Zwartkops) are derived from **OpenStreetMap**
data, © OpenStreetMap contributors, available under the **Open Database License (ODbL 1.0)**
(https://www.openstreetmap.org/copyright, https://opendatacommons.org/licenses/odbl/1-0/). WatkinsGlen is the
f1-circuits outline below with OpenStreetMap's Inner Loop.
Those files are a derived database and are themselves available
under the ODbL. Changes: each circuit's raceway outline was taken in race direction, smoothed, a racing line
fitted inside a 10 m corridor, and its curvature stored at 2000 points per lap
(`tools/references/make_osm_tracks.py`).

The other starter-lap tracks in the library (`references/tracks/*.json`, downloaded by the app) are derived from
**bacinger/f1-circuits** — https://github.com/bacinger/f1-circuits — Copyright (c) 2019-2025 Tomislav Bacinger,
**MIT License**:

> Permission is hereby granted, free of charge, to any person obtaining a copy of this software and associated
> documentation files (the "Software"), to deal in the Software without restriction, including without limitation
> the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell copies of the Software, and
> to permit persons to whom the Software is furnished to do so, subject to the following conditions: The above
> copyright notice and this permission notice shall be included in all copies or substantial portions of the
> Software. THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND.

Changes made by SimCoach (`tools/references/make_library_tracks.py`): each centre line is smoothed, a racing line
is fitted inside a 10 m corridor, and its curvature is stored at 2000 points per lap. Kyalami's direction was reversed
(the circuit runs anticlockwise).

## Expert reference laps

Nine laps in the library (`references/AC__ks_barcelona_*`, `AC__ks_red_bull_ring_*`, `AC__monza__bmw_z4_gt3.json`,
`AC__monza__dallara_f317.json` and `AC__monza__ks_mazda_miata.json`, as first published) are derived from the **Assetto Corsa Gym dataset**
(https://huggingface.co/datasets/dasgringuen/assettoCorsaGym) by Adrian Remonda, Nicklas Hansen, Ayoub Raji, Nicola
Musiu, Marko Bertogna, Eduardo Veas and Xiaolong Wang, "A Simulation Benchmark for Autonomous Racing with Large-Scale
Human Data" (NeurIPS 2024, https://arxiv.org/abs/2407.16680), licensed under **Creative Commons Attribution 4.0**
(https://creativecommons.org/licenses/by/4.0/). Changes: one lap per car and track was cut out, resampled to 2000 points and
stored in SimCoach's own format, without the driver's name (`tools/references/make_expert_laps.py`).

The dataset lists these recordings as driven by people. A later study of it (https://arxiv.org/abs/2610.10061) couldn't
confirm that from the data for three recording sessions with an unusual naming pattern. The Dallara F317 laps and the BMW Z4
lap at the Red Bull Ring appear to come from them. Their brake pedal readings match those of another driver in the dataset
and not those of its recordings labelled as computer-driven.

## Real-life laps

`references/real/races.json`: lap times from the official timing sheets of the FIA World Endurance Championship, IMSA, the
European Le Mans Series and the Asian Le Mans Series, as collected in **tobil/imsa**
(https://huggingface.co/datasets/tobil/imsa), published under the **MIT License**. Only the quickest laps per circuit and
class are kept, and how much drivers' laps vary over a stint.

`references/real/f1.json`: Formula 1 pole laps from **Jolpica F1** (https://github.com/jolpica/jolpica-f1, the successor of
the Ergast API), and speed and braking from **OpenF1** (https://openf1.org). Both are licensed under **Creative Commons
Attribution-NonCommercial-ShareAlike 4.0** (https://creativecommons.org/licenses/by-nc-sa/4.0/), and **that file is under
the same licence**, not under SimCoach's. Changes: one lap per circuit was cut out and resampled to 500 points by distance.
SimCoach downloads the file; it is not part of the program.

`references/real/pedals.json`: how expert drivers work the pedals, and one lap of Laguna Seca, from the **Revs Vehicle
Dynamics Database**, Stanford Digital Repository: John C. Kegelman, Lene K. Harbott and J. Christian Gerdes, "2013 Monterey
Motorsports Reunion" (https://purl.stanford.edu/tt103jr6546), 2016, under the **Open Data Commons Attribution License
1.0** (https://opendatacommons.org/licenses/by/1-0/). Changes: laps were cut out and resampled by distance, and the time each
pedal move takes was measured. The drivers are only numbered there, and SimCoach doesn't identify them.

The three files are built by `tools/references/make_real_laps.py`. SimCoach isn't connected with or endorsed by Formula 1, the FIA,
the ACO, IMSA, or any driver, team or timing company named in them.

## Preview videos

The cars in `simcoach_preview.mp4` and `docs/media/tour.mp4` are **Car Concept** by Eric Chadwick and DGG
(https://github.com/KhronosGroup/glTF-Sample-Assets/tree/main/Models/CarConcept), licensed under **Creative Commons
Attribution 4.0** (https://creativecommons.org/licenses/by/4.0/). Changes: repainted, and the number plate and steering
wheel badge are hidden. The circuit is drawn with **three.js** and its example textures, and the trees with
**ez-tree** by Daniel Greenheck (both MIT License), along Spa's lines from the TUMFTM racetrack-database (see above). The
narrator and crew voices are **Kokoro** (Apache License 2.0). None of this is part of the program.
