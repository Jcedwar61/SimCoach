# Starter-lap tracks

Track shapes SimCoach downloads automatically (at start-up and every 12 hours) to coach from lap one at circuits
that aren't built into the app. When a driver has no lap of their own at one of these tracks, SimCoach calculates
an approximate *starter lap* for their car's class from the shape, lines it up with the sim during the first
lap, and calls braking points. The driver's first clean lap replaces it.

These are calculated laps, not driven ones: braking points are approximate and there is no live delta against
them. Real laps shared by drivers (the files one folder up) always take priority.

Each file: `id`, `spoken` (how the coach says the name), `phrases` (matched against the sim's track name; the
lap length must also be within 3 %), `length` in metres, and `steps` (the racing line's curvature at 2000 points
around the lap, as differences in 1e-5 / m).

Built with `tools/references/make_library_tracks.py` from
[bacinger/f1-circuits](https://github.com/bacinger/f1-circuits) (MIT), and with
`tools/references/make_osm_tracks.py` from OpenStreetMap raceway outlines (© OpenStreetMap contributors, ODbL:
Donington, Fuji, Indianapolis GP and road course, Jerez, Laguna Seca, Misano, Road America, Road Atlanta, The
Bend, Valencia, Zolder; and a second batch: Anderstorp, Brands Hatch Indy, Daytona road course, Dubai, Knockhill, Mid-Ohio, Mosport, Most, Motegi, Nordschleife, Okayama, Oulton Park, Phillip Island, Portland, Sachsenring, Snetterton, Sydney Motorsport Park, Thruxton). Each track of the first twelve was checked against real GT3 (or class) lap
times: the calculated lap was within 4 % of them before tuning. In the second batch a track was only added when
the map held one loop of the circuit's length (within 1 %; a chicane was picked by its name where there were
two), running with the map's one-way tags. Five of them have a real GT3 lap time in the benchmarks: Oulton Park,
Motegi, the Nordschleife and Daytona are within 2 % of it before tuning, Snetterton is 5.5 % quick. The others
have no lap time here to check against. Checked by `tools/references/check_library.py`.

## Third batch

118 more, all from OpenStreetMap: Adria, Ahvenisto, Albi, Anglesey, Anglesey Coastal, Aragón, Area 27, Ascari,
Assen, Autopolis, Barber, Bathurst, Bilster Berg, Binetto, Brno, Buddh, Bugatti circuit, Buriram, Cadwell Park,
Calabogie, Calafat, Campo Grande, Carolina Motorsports Park, Cascavel, Castle Combe, Charade, Charlotte Roval,
Chuckwalla, Cremona, Curitiba, Dijon, Franciacorta, GingerMan, Goiânia, Grobnik, Hampton Downs, Hidden Valley,
Igora Drive, Inje, Jarama, Karlskoga, Killarney, Kirkistown, Knutstorp, Kuwait Motor Town, KymiRing, Lakeside,
Lausitzring, Le Mans, Levels, Lime Rock, Londrina, Long Beach, Lédenon, Madras, Magione, Mandalika, Mantorp
Park, Mettet, Mine, Mondello Park, Mont-Tremblant, Monteblanco, NOLA, Navarra, Nürburgring 24 hour layout,
Nürburgring endurance layout, Nürburgring sprint layout, Ordos, Pannonia Ring, Pau, Pembrey, Pergusa,
Pittsburgh, Poznań, Pukekohe, Queensland Raceway, Ridge, Rockingham, Roebling Road, Ruapuna, Rudskogen,
Salzburgring, Sandown, Santa Cruz do Sul, Sebring, Sentul, Serres, Silverstone International, Slovakia Ring,
Smolensk, Snetterton 200, Sonoma, Sugo, Summit Point, Symmons Plains, Tarumã, Taupo, Teretonga, Termas de Río
Hondo, Thunderhill, Tokachi, Tsukuba, Utah Motorsports Campus, V I R, Val de Vienne, Vallelunga, Varano, Velo
Città, Vålerbanen, Wakefield Park, Wanneroo, Willow Springs, Winton, Yeongam, Zwartkops.

How each was chosen: one loop on the map had to match the circuit's published length (within 3 %; most are within
1 %), and its shape was looked at by eye. The direction comes from the map's one-way tags or, where it has none,
from published descriptions. Only a few of them have a real lap time to compare with, so treat their braking points as
approximate until you've driven a lap.

## Versions of a circuit

Where a circuit has versions within 3 % of each other in length, SimCoach 6.35 and later pick the nearest in length;
earlier versions pick the first by file name. A file may have a `games` list: it is then only used for those sims,
and before the others.

- **Paul Ricard**: `PaulRicard` is the layout without the Mistral chicane (5.770 km, from OpenStreetMap),
  `PaulRicardGP` the one with it (5.842 km).
- **Watkins Glen**: `WatkinsGlen` has the Inner Loop chicane (5.552 km), `WatkinsGlenClassic` doesn't (5.430 km).
- **Yas Marina**: `YasMarina2021` is the present layout (5.281 km); the one built into the app is the old one.
- **Albert Park** and **Barcelona**: `MelbourneF1` and `CatalunyaF1` are the present F1 layouts, for F1 25 only. They are
  too close in length to the older ones built into the app to tell apart in other sims.

## Start lines

A track file should begin near the real start line. The app looks up to 8 % of a lap either way to line it up;
from 6.35 it also looks round the whole lap when that finds nothing. It drops the starter lap when it doesn't fit.
For tracks from OpenStreetMap the start is placed 42 % along the longest straight beside the pit lane, or on a mapped
start line, or, where the map has no pit lane, on the longest straight (or the straight that descriptions of the
circuit name). On eight built-in circuits with known start lines this was at most 5 % of a lap out, 1.5 % on average.

The first tracks used the middle of the mapped pit lane instead, which was wrong at several circuits. Corrected:
Anderstorp, Brands Hatch Indy, Donington, Dubai, Fuji, Indianapolis GP and road course, Jerez, Laguna Seca, Misano,
Motegi, Okayama, Snetterton, Sydney Motorsport Park, The Bend and Valencia. Kyalami ran in the wrong direction (it is
anticlockwise) and was reversed.

An audit of every track then found and corrected the starts of Monaco (it began at Mirabeau), Sonoma, the Daytona road
course and the Charlotte Roval, and moved the Nürburgring 24 hour and endurance layouts' closer to the line.
