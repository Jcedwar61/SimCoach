SimCoach - live English voice coach for your sims
==================================================

Free to use, and it works with free AI: Google Gemini, Groq or OpenRouter. See "Free AI" below.

Quick start & installation (Windows 10 / 11)
--------------------------------------------
  - With the installer: run SimCoach-Setup.exe, a standard setup wizard (Next, I Agree, Next, Install,
    Finish).
    * Installs for your Windows account only (no admin rights needed), by default into
      %LOCALAPPDATA%\Programs\SimCoach (you can pick another folder), adds SimCoach to the desktop and Start
      menu (you choose which), and registers an Uninstall entry under Settings > Apps > Installed apps.
    * The progress page downloads uv (the Python runner, from github.com/astral-sh/uv), Python 3.12,
      SimCoach's packages, and offline speech recognition (a large download; how long it takes depends on your
      connection) so the first launch opens straight away. If a download doesn't finish, the last page says so
      and SimCoach finishes it the first time it starts. Silent install: SimCoach-Setup.exe /S.
    * Optional: tick "SimCast: TV commentary for your race" and setup also installs SimCast, a separate
      app (github.com/Jcedwar61/SimCast), from its latest GitHub release, checked against the published
      checksum. It shares SimCoach's Python, packages and Kokoro voice model. A silent install leaves it out.
    * Because the installer isn't code-signed, Windows SmartScreen may show "Windows protected your PC":
      click "More info", then "Run anyway".
    * Updating: run a newer SimCoach-Setup.exe over the top (it closes any running SimCoach first and saves
      your session). Uninstalling keeps your reference laps and settings (%APPDATA%\SimCoach) and your
      reports (Documents\SimCoach Reports).
  - Without the installer: double-click SimCoach.bat in this folder (uses the same app and data folders).
  - Coaching starts automatically and waits for a sim (untick "Start coaching automatically" in Settings if
    you prefer pressing Start manually). The interface uses an always-dark theme with a dark title bar.


Free AI
-------
  - Ask your crew anything, and get a written analysis and practice plan after each session, without paying
    for AI.
  - How to turn it on:
    * Open Settings and find Conversation (AI).
    * Next to Gemini, Groq or OpenRouter, click "Get a key". Make the key on their website. One is enough.
    * Paste it into the box, click "Test my keys", then "Save settings".
  - Free first: SimCoach asks free services before any paid key. With more than one, it moves on when one is
    busy or has used up its free requests for the day.
  - Paid keys are optional: OpenAI, DeepSeek and Anthropic (Claude) keys work too, and you pay the provider
    for what you use.
  - Good to know: free plans limit how much you can ask, and may keep and learn from your questions and
    session data. A Gemini or Groq key is only free while billing is off on that account.
  - No key at all? Coaching, the spotter and the basic engineer questions still work.
  - Not tested yet with real keys: it was checked with a stand-in for these services.
  - Every AI setting is explained under "Tabs & settings", Conversation (AI).


Beginner mode: new to sim racing?
---------------------------------
  - Turn it on: pick "I'm new to this" in Quick setup, tick it in Settings > Coaching, or just say
    "I'm new to this".
  - Plain words, one tip at a time, and praise for clean laps. No tenths, lap times or setup talk.
  - Five short lessons, each unlocked by doing the last: a clean lap, braking in a straight line, finishing
    your braking before you turn, squeezing the throttle on, and three laps within a second of each other.
  - Help with your first three races: what to aim for, how to get through turn one, what each flag means.
    Ask for "first race tips" at any time.
  - Lessons by voice: "what's my lesson", "skip the lesson" or "start the lessons again".
  - Wheel and pedal check: a one-minute guided test in Quick setup and Settings, or say "check
    my pedals". It finds a pedal that never reaches 100 %, doesn't return to zero, jumps about
    or shares its signal with the other one, and a wheel that is off centre or reads the wrong
    way round, and says how to fix each.
  - "What does that mean?": ask after any call and SimCoach explains the racing term in it in
    one sentence. "What does understeer mean?" works at any time. No internet or AI key needed.
  - Why you spun: after a spin or crash the coach tells you the likely cause and what to do next
    time, for example "You lost the rear because you lifted off mid-corner." This is on for
    everyone; untick it in Settings, or ask "why did I spin?".
  - Where to start: ask "where should I start?" for an easy car and track in your sim. In
    new-driver mode it also warns you, once, about a very hard first choice such as a Formula 1
    car at the Nordschleife.
  - When to turn the aids down: ask "can I turn the traction control down?". It says yes after
    five clean laps that are close together, one step at a time, and tells you to go back up if
    you then spin.
  - Force feedback check: ask "is my force feedback OK?" after a minute of driving, and it tells
    you whether the wheel is set too strong and losing detail, too weak, or about right.
  - Known limits: all of this was tested on simulated driving and a simulated wheel, not on real
    hardware or in a game, so if the wheel check says something that doesn't fit, trust the
    wheel maker's own software. The force feedback check works only in Assetto Corsa, ACC,
    rFactor 2 and iRacing. SimCoach can read the traction control and ABS levels only in ACC; in
    other sims it goes by your laps alone. The lessons are for circuits, not rally stages, and
    the cause of a spin is a best guess from your inputs.


Supported sims (detected automatically)
---------------------------------------
  Assetto Corsa, Assetto Corsa Competizione (ACC), AC Rally, AC EVO*, Le Mans Ultimate (LMU),
  rFactor 2, Automobilista 2 (AMS2), RaceRoom, iRacing**, EA SPORTS WRC, F1 25, DiRT Rally 2.0
  (* AC EVO support is newer than the others; report anything that looks wrong. It has the spotter, race
   position, flags, race length and gaps to the cars ahead and behind, but not tyre wear or damage.)
  (Rally games - AC Rally, EA SPORTS WRC, DiRT Rally 2.0 - have no spotter, gaps, flags or pit calls: there
   are no other cars on a stage.)
  (** iRacing: coaching, laps, fuel, gaps, flags, the crew and the spotter work. iRacing doesn't share live
   tyre data, so tyre calls are off there. The setup sheet doesn't write iRacing setup files; ticking a
   fuel or tyre pressure row asks iRacing's pit crew for it at your next stop.)

  Not supported (no public telemetry feed): NASCAR 25, NASCAR Heat 5, Project Motor Racing,
  WRC Generations, KartKraft, BeamNG.drive. If one of these is running, SimCoach tells you
  why it can't read telemetry rather than staying on "Waiting for a sim".


One-time game settings
----------------------
  - Automobilista 2: Options > System > Shared Memory = "Project CARS 2"
  - F1 25: Settings > Telemetry: UDP On, port 20777, format 2025
  - rFactor 2: enable the rFactor2SharedMemoryMapPlugin64 plugin in rFactor 2. SimCoach reads the
    shared memory that plugin provides.
  - EA SPORTS WRC: set the game's UDP telemetry port to 20790. DiRT Rally 2.0: set it to 20777
    (SimCoach also listens on 20779 for DiRT Rally 2.0).
  - Assetto Corsa:
    * Weather & live setup link (CSP / Pure / Sol): SimCoach automatically installs a small CSP Lua app
      ("SimCoach Weather Link") into Assetto Corsa's apps\lua folder via Steam. It runs automatically,
      shares rain, track wetness, puddles, and Pure Planner weather transitions, and applies the setup
      changes you tick on the setup sheet to your car. Restart AC once after installing or updating
      SimCoach so it loads the app.
    * Spotter & gaps: with Custom Shaders Patch there is nothing to set up, the same SimCoach app shares
      every car's position. Without Custom Shaders Patch, SimCoach uses the CrewChiefEx Python app if it is
      ticked in Content Manager > Settings > Assetto Corsa > Python apps.
  - ACC, AC Rally, LMU, RaceRoom: nothing needed. (RaceRoom cars are named from SimCoach's built-in list of
    360 cars; a car added to RaceRoom after this version shows as "car <number>" until SimCoach is updated.)
  - Running SimHub and SimCoach together: no setup needed. SimCoach shares UDP port 20777 with SimHub when
    SimHub listens on all addresses, steps aside if SimHub launches later, and also listens on fallback
    ports 20778 (F1) and 20779 (DiRT Rally 2.0). Untick "Share ... telemetry with SimHub" in Settings to
    disable port sharing.


What's new
----------
  - 6.43:
    * Shared laps: the automatic check that adds them to the library stopped when 6.42 came out. It works
      again.
    * Lap times: when the sim's data drops out just before the line, a lap could count as seconds faster than
      it was. It's now timed to the line.
    * First lap of a race: after a long wait on the grid, a first lap that was cut short could become your
      reference.
    * DiRT Rally 2.0 and EA SPORTS WRC: a run now counts when the last metres before the finish don't arrive.
    * iRacing spins: a stab of throttle that spins the car is called a power spin, not lift-off.
    * Rain: one very slow dry lap no longer makes a wet track look dry, and a damp lap isn't compared with a
      soaked one.
    * Brakes: the throttle lesson works with a brake pedal that never reads zero.
    * Voice: an online voice that hangs no longer keeps the coach quiet on a PC without a Windows voice.
    * SimHub: when SimHub starts after SimCoach, the two share the sim's data sooner.
    * When a sim sends no lap clock, SimCoach says so instead of building a reference it can't use.
    * The race overlays use about a seventh less of the processor.
  - Not tested: checked with simulated drives, not in the games or on a real Windows PC.
  - Every earlier version: https://github.com/Jcedwar61/SimCoach/blob/main/CHANGELOG.md


On track: live coaching & voice commands
----------------------------------------
  - Reference lap: your first clean lap (or stage run) maps every corner automatically and starts live
    coaching on the very next lap. If lap one has an off-track excursion, SimCoach still maps a provisional
    reference so coaching starts immediately, then swaps in your first clean lap.
  - Starter laps (coaching from lap one): at 24 built-in circuits (Spa, Monza, Silverstone, Suzuka, Brands
    Hatch GP, Zandvoort, Nurburgring GP, Barcelona, Red Bull Ring, Hungaroring, Hockenheim, COTA, Interlagos,
    Bahrain, Sepang, Shanghai and more) SimCoach builds an approximate reference from the track's shape for
    your car's class, when you have no lap of your own there yet. It matches the sim's track by name and
    length (other layouts are never used), lines it up over the first part of the lap, then calls braking points.
    The References tab lists them all in a "Starter laps" table: circuit, length, calculated lap time
    per car class and the real target times per sim.
    Benchmarks: the library holds quick lap times by sim and car class (ACC, iRacing, LMU, AMS2, rFactor 2,
    AC, F1). The coach tells you the target for your sim and class (or exact car) at the start of a session,
    also at tracks without a starter lap, and starter laps are tuned to match it.
    More circuits arrive automatically from the library's tracks folder (172 so far, e.g. Imola, Mugello,
    Monaco, Laguna Seca, Road America, Donington, Fuji, the Nordschleife, Le Mans, Bathurst, Sebring, Long
    Beach, Assen, Oulton Park, Brno, Sonoma, VIR, Lime Rock, Barber, Buriram, Cascavel; track shapes from
    bacinger/f1-circuits, MIT, and OpenStreetMap, (c) OpenStreetMap contributors, ODbL).
    No live delta or "time lost" against it; your first lap replaces it, and it's never saved. Settings:
    "Starter laps". Track shapes: TUMFTM racetrack-database (LGPL-3.0), from OpenStreetMap data
    (c) OpenStreetMap contributors. See THIRD_PARTY_NOTICES.md and github.com/TUMFTM/racetrack-database.
  - Best laps tab: your best lap for every sim / track / car, kept ready to share in Documents\SimCoach
    Reports\Best laps, with its library status (Not shared / Sent, waiting for approval / In the library).
    Share selected or Share all new sends them to the library from the app. No account is needed, to share or
    to receive laps. Laps are checked on GitHub, usually within the hour (only a lap faster than the library's
    lap for that car and track gets in) and go into the library straight away. Shared: sim, track, car and the
    lap trace only. Without an account a lap travels through ntfy.sh, a free drop-off service that deletes it
    after 12 hours and, like any website, sees your internet address. A lap that doesn't arrive is sent again
    by itself. Signing in to GitHub is optional: your username then shows on the submission.
  - SimCoach reference library: the first time you drive a sim / track / car with no lap of your own, SimCoach
    checks the shared library (the references folder of SimCoach's GitHub repository) for a lap with exactly
    that sim, track and car, and coaches you against it until you beat it. Share your own laps with
    the Best laps tab. New laps shared to the library are imported automatically (at start-up,
    every 12 hours, or References > Update from library); library laps that get faster are updated, and your
    own laps are never replaced. Settings: "Use and auto-import reference laps from the SimCoach library"
    (SimCoach only reads the library's file list and files from GitHub; nothing is sent).
  - Braking countdown: three tones (beep, beep, BEEP) timed to your reference braking point.
  - Race starts: a short reminder when you're sitting on the grid, then a start review after turn one
    (wheelspin, bogging down or lifting, 0-100 km/h time, and places gained or lost). Standing starts only.
  - Session goals (from one session to the next): when a session ends, the one or two corners that cost
    you the most time per clean lap (at least 0.08 s on average) are saved as the goal for your next
    session with that car and track, with what went wrong there. Next time, the opening radio call names
    the goal ("Today's goal from last session: Turn 5, where you lost 3 tenths a lap"), those corners are
    your first focus corners, the Live tab shows how each is going against last session, and the coach
    says "Goal done" once you're at least 0.05 s a lap quicker there over three clean laps. The Coach
    Report has a "Goal from last session" table and the AI analysis sees it. Ask "what's my goal?". A goal
    is dropped if your reference lap's corners have changed since.
  - Focus cues & corner-exit feedback: pre-loaded voice cues before your two biggest time-loss corners and
    immediate biomechanical diagnosis on corner exit, followed by a concise end-of-lap debrief.
  - F1 flashbacks & invalid laps: rewinding with a flashback wipes telemetry and off-track markers from the
    rewound stretch so the lap stays valid; on invalid laps, clean corners are still coached and can record
    corner personal bests.
  - Instant voice commands (push-to-talk via wheel button, on-screen button, or F8):
    * Session & pace: "radio check", "repeat", "last lap", "best lap", "theoretical best", "what's my
      pace", "after-race debrief", "write report", "reset reference"
    * Strategy & car status: "how much fuel", "how much fuel do I need", "how much energy", "should I pit",
      "how long is a pit stop", "what position am I in", "how many laps left", "what lap am I on",
      "how much time is left", "is it going to rain", "do I have a penalty",
      "how are my tyres", "damage check", "engine temps", "cars around me", "who's ahead", "who's behind"
    * Setup: "suggest a setup", "apply the setup", "show the setup sheet", "close the setup sheet"
    * Briefing: "full briefing", "skip the briefing"
    * Goal: "what's my goal" (last session's goal corners and how they're going today).
    * Target and consistency: "what's the target time" (a quick lap for your sim and class, and how far off
      you are), "how consistent am I" (how much your clean laps vary, and what to work on first).
    * Real life: "what's the real life lap time here", "how does a real driver take turn 4", "how fast was
      Michael Schumacher here", "how consistent are real drivers",
      "compare my pedals with a real driver".
    * Practice drills: "work on turn 3 for five laps" (or "practise turn 7"; default 5 laps). The coach talks
      only about that corner, scores it every lap against your best there, sums up before vs during at the
      end and adds a table to the report. "Stop the drill" ends it early. Practice and qualifying only.
    * Audio & display controls: "be quiet", "normal coaching", "talk more", "braking tones on / off / every
      corner", "split deltas on / off", "start capture", "stop capture"
    * Open questions ("where am I losing time?", "how do I fix understeer in Turn 3?"): answered using your
      live session telemetry when an AI key is in Settings (Google Gemini, Groq and OpenRouter have free ones).
    * Say it your way: with an AI key, a command worded loosely ("mate, give me a bit more chat", "pipe down
      for a while", "let's practise turn four for three laps") is recognised by the AI and run as the
      matching radio command. Only harmless commands can be picked this way; resetting your reference or
      changing the car's setup still needs the exact words.


More coaching features
----------------------
  - You against a friend: add a friend's exported lap on the References tab and say whose it is. The Coach
    Report then shows both lap times, both speed traces and where the gap is, corner by corner. Or say
    "compare me with" and the name.
  - Balance from your own laps: after four clean laps SimCoach reads understeer, oversteer, wheelspin and
    lock-ups from your driving. A problem at several corners becomes an unticked row on the setup sheet; a
    problem at one corner becomes a driving tip. Ask "how's the balance?".
  - Tyre and brake heat by corner: when a tyre or the brakes run hot lap after lap, the Engineer says which
    corners it comes from and what you're doing there. Ask "how are the brakes?".
  - The race plan follows the race: whether to stop under a safety car, and a new plan when fuel use, rain or
    damage changes it. Ask "what's the plan?".
  - Rally stages: from your second run, split calls against your best run, the section that cost you most, and
    warnings from your own earlier runs. The games send no pace notes, so SimCoach can't read those out.
  - Why you spun: the likely cause after a spin or crash, and what to do next time.


Real racing drivers
-------------------
  - What real drivers do here: ask "what's the real life lap time here?" and SimCoach gives the
    quickest real lap it knows for your class at that circuit, with the driver, car and date, the
    quickest race lap, and how your best compares. It has 31 circuits from the World Endurance
    Championship, IMSA, the European and the Asian Le Mans Series (2021 to 2026), and Formula 1
    pole laps at 45 circuit layouts from 1994 to 2026. It never compares your car with another
    class.
  - Drivers past and present: "How fast was Michael Schumacher here?" gives a Formula 1 driver's
    best pole lap at the circuit.
  - Real corner speeds: "How does a real driver take turn 4?" gives the slowest speed and braking
    distance of a real Formula 1 qualifying lap, for 25 circuits, and at Laguna Seca an expert's
    lap in a 1963 Corvette Grand Sport. In a different kind of car it tells you not to copy them.
  - Your pedals against real drivers: "Compare my pedals with a real driver" times three moves on
    your clean laps and sets them against expert drivers in a real race car: throttle to brake,
    building brake pressure, and brake back to throttle. The figures are measured the same way for
    both, from recordings of two expert drivers in a 1963 race car published by Stanford
    University.
  - How steady the professionals are: "How consistent am I?" also tells you how much real
    professionals' laps vary over a stint: about half a percent in GT3. There are figures for GT3,
    GTE, LMP2 and the top prototype class. They come from thousands of real race stints, measured
    the way SimCoach measures yours.
  - Expert reference laps: six laps recorded in Assetto Corsa by quick human drivers are in
    the library: the BMW Z4 GT3 and the Dallara F317 at Barcelona, the Red Bull Ring and Monza.
    They come from a published research dataset whose drivers include a professional esports
    driver and four experts who race online. It doesn't say who drove which lap, so SimCoach
    doesn't either. Drive one of those combinations and you're coached against that lap until you
    beat it. The Mazda MX-5 Miata has a driven lap at the same three circuits, not counted as an
    expert one.
  - Know what it is: real times are from real cars, tyres and weather, so they are a guide and
    never your target or reference lap. There are no real corner speeds for GT cars or prototypes.
    The Formula 1 telemetry is measured about four times a second, so its speeds and braking
    distances are approximate.


The setup sheet
---------------
  - When the Strategist and Coach call a pre-race setup (or when you ask for one), a checklist window
    opens with exact adjustments grouped by area: Fuel, Strategy, Tyres, Brakes, Aero, Suspension,
    Differential, and Electronics.
  - Click any box (the checkbox, setting name, change text, or the Apply badge) to immediately apply that
    setting in the sim.
    Assetto Corsa (needs Custom Shaders Patch): the change goes straight onto your car's current setup
    through the SimCoach Weather Link, and the sheet shows what really changed (e.g. "Rear wing 7 -> 6").
    In races and qualifying the car must be in the pits; in single-player practice it works anywhere. A
    box that couldn't be applied unticks itself and says why (not in the pits, the car has no such
    setting, already set). Unticking puts the car's own value back.
    Other sims: SimCoach writes the sim's garage setup file (SimCoach_Race.json for ACC, SimCoach_Race.svm
    for LMU and rFactor 2, plus a copy in Documents\SimCoach Reports\Setups) to load in the garage.
  - Click a ticked box again to revert that specific change back to baseline in the sim, or click
    "Apply all" / "Revert all" in the footer (or say "apply the setup" on the radio) to apply every
    change at once. "Apply all" first lists every value it will change (before -> after) and asks you
    to confirm; ticking one box shows what it changed; the radio reply says what was applied.
  - Opens by itself at the start of every session (practice, qualifying, race, hotlap or rally stage),
    even on a rolling start, together with the strategist and coach briefing. The full briefing plays the
    first session of the day with a car and track; later sessions get one short line (say "full briefing"
    for the rest, or "skip the briefing" to cut it). Settings > Race engineer, strategist & spotter:
    "Setup briefing" (Full once a day, then short / Full every session / Off) and "Open the setup sheet
    at the start of each session". Open or close it any time
    with the SETUP button on the in-game overlay, the overlay's right-click menu, a wheel button, or by
    saying "show the setup sheet". A sheet asked for later in a session, while driving, waits until you
    stop in the pits. It stays on top without stealing keyboard focus from your sim and remembers its
    screen position.
  - Every setup sheet is also saved as a text file in Documents\SimCoach Reports, listed in the Reports
    tab, and embedded as a table in your HTML Coach Report showing which items were applied in the sim.
  - A level or a change: "Set TC to 4" and "Rear wing | 6" set that level. "TC up two" and "Wing +2" change it
    by clicks. The tick's badge tells the two apart. A row that is only a number is read as a level; one click
    on the line under it switches it to clicks.
  - Check each tick's badge: setup advice is free text and can still be misread. A row marked "Unclear: level
    or clicks?" and a change with a condition ("if needed") are not applied.
  - In iRacing, ticking a fuel or tyre pressure row asks the pit crew for it at your next stop. A pressure row
    also orders new tyres, and unticking clears that whole request, including anything you set in iRacing's
    own pit menu.


Race crew (Engineer, Strategist & Spotter)
------------------------------------------
  - Each crew member has their own voice and can be toggled individually in Settings:
    * Pre-race setup briefing: before a race begins, the Strategist and Coach collaborate on fuel load,
      stop strategy, tyre compound/pressures, brake ducts/bias, aero wing/rake, anti-roll bars, diff
      preload, and TC/ABS, and publish the interactive checklist to the Setup Sheet window where clicking
      any box applies that setting in the sim.
    * Post-lap reports: after every lap or every 2 laps, the Engineer reports fuel, virtual energy, tyre
      temps/pressures/wear, and damage, while the Strategist reports position, laps to go, fuel plan, and
      gaps. With the default Important-only crew lap reports, the Engineer gives no routine lap report, but
      the Strategist still gives the fuel plan each lap.
    * Live race alerts: urgent calls play at once. Other alerts play at the next quiet moment (within 6
      seconds at most): position changes, pit window open/closing, undercut opportunities in traffic,
      low fuel/energy, new or worsening damage, high tyre wear, rain/drying track, flags, and final lap.
    * Multi-class races: when a car of a quicker class (a prototype behind your GT3, say) closes to within
      two seconds, the Strategist says so once and tells you it isn't your race; a slower class ahead is
      called as traffic. The class comes from the car's name, so a car SimCoach can't place is never called.
      Works where the sim tells SimCoach what the cars around you are: LMU, rFactor 2, AMS2, RaceRoom,
      iRacing and AC (with Custom Shaders Patch). Not in ACC or AC EVO.
    * What a pit stop costs: every race pit stop is timed from pit entry to pit exit, the time that stretch
      takes at racing speed is taken off, and the Strategist tells you the result at the pit exit ("Stop
      done. That cost about 28 seconds with the pit lane."). The number is kept for that sim and track.
      From then on, when your pit window opens the Strategist tells you whether the gap behind covers a
      stop ("It's a free stop") or you'll come out behind. Ask "how long is a pit stop?" at any time.
    * Penalties (F1 25): the Engineer calls each new time penalty with the running total, drive-through and
      stop-go penalties, and corner-cutting warnings.
    * Crew chatter: natural reactions to overtakes, contact, personal bests, final lap, and chequered flag,
      plus light banter on quiet straights (configurable as Off / Normal / Lots, and Clean or Salty).
      Chatter never talks over the spotter or urgent alerts, and corner cues that arrive during chatter are
      dropped if they go stale rather than played late.
    * Spotter: cuts in immediately over all other audio for cars alongside. If left/right is reversed in a
      sim, tick that game under "Swap left/right in" on the Settings tab.


Energy, weather, flags and gaps
-------------------------------
  - Virtual energy, engine temperatures & track limits:
    * LMU and RaceRoom virtual energy: tracks energy usage per lap from lap one, warns when virtual energy
      is your stint limit before fuel ("energy's the limit this stint", "energy for three more laps", "two
      laps of energy left", "box this lap"), advises lift-and-coast when slightly short to the flag, and
      factors virtual energy into "should I pit?" and "how much fuel / energy?" calls.
    * Engine temperatures (LMU, rFactor 2, AMS2, RaceRoom, ACC, F1 25): learns your car's normal water
      temperature (and oil, where the sim reports it) over the first three laps that aren't pit laps, then
      warns when temperatures climb or become critical without nagging cars that naturally run warm. Ask
      "engine temps?" anytime.
    * LMU track limits: calls each new track-limits strike in qualifying and races before it becomes a
      penalty.
  - Weather, track wetness & forecasts:
    * AC (with CSP / Pure / Sol), ACC, LMU, rFactor 2, AMS2, and F1 25: pit calls for wet and slick tyres
      use both active rainfall and track surface wetness, keeping you on wets until a dry line forms.
    * Weather radar warnings ("rain within half an hour", "rain expected in the next ten minutes", or "rain
      on the way") work in ACC, F1 25, and Assetto Corsa (timed from Pure Planner's transition rate).
  - Race control flags, spotter & gaps:
    * Yellow and blue flags (blue in races) work across AC, ACC, LMU, rFactor 2, AMS2, RaceRoom, and F1 25.
      Full-course yellows work in LMU and rFactor 2. Safety car and virtual safety car calls work in F1 25,
      and the "Green flag" call (when a caution ends) works in LMU, rFactor 2, and F1 25.
    * Built-in spotter ("Car left / Car right / Three wide / Clear / Still there") and live gaps to cars ahead
      and behind work natively in ACC, LMU, rFactor 2, AMS2, RaceRoom, F1 25, and AC (with Custom Shaders
      Patch); AC EVO and iRacing have them too. All with automatic tyre-radius calibration for lock-up and wheelspin
      detection across all wheel-speed sims.


In-game overlay (Overlay button, top right)
-------------------------------------------
  - Three overlays on the race screen: pedals and telemetry together, the radar, and the tyres. The Overlay
    button puts them all on, or takes them all off. They stay on top of the game. Drag each one anywhere (its
    place is saved).
  - Right-click any of them to hide or show each overlay, reset its position or lock them; on the pedals and
    telemetry one also to show/hide the pedal gauges and the steering trace. A hidden overlay stays hidden until
    you show it again. Each one comes in small, medium or large.
  - The radar and the tyres are see-through: only the rings, cars, tyres and numbers are drawn. Until you lock the
    overlays they have a handle at the top to drag.
  - Lock overlay (the "Lock overlay" button on the main window, or "Lock (clicks go through to the game)"
    in the right-click menu; Windows only): makes all three click-through so mouse clicks pass straight
    to the sim and they never steal focus. The handles disappear.
  - Pedals and telemetry: live delta to your best lap with a bar under it (right and green: gaining, left and
    red: losing), the latest coach/crew message, live BRAKE and THROTTLE pressure gauges with a bracket beside
    each for what your reference lap uses (TOO MUCH / ENOUGH / TOO LITTLE, plus LOCK-UP and
    WHEELSPIN flash alerts), and a scrolling pedal trace of about four seconds against your best lap.
  - ABS and traction control: the brake line turns amber where ABS cuts in, the throttle line turns violet
    where traction control does, and the ABS / TC lamps light up. A dimmed lamp: this sim doesn't say.
  - Which sims share ABS and traction control: both in ACC, AC EVO, Le Mans Ultimate, RaceRoom, and Assetto
    Corsa with Custom Shaders Patch. ABS only in iRacing and Automobilista 2.
  - Steering trace: the wheel's angle over the last few seconds, over your best lap's (dashed) when that lap
    is your own. In degrees in AC EVO, Le Mans Ultimate, rFactor 2, RaceRoom and iRacing, as a percentage in
    the others.
  - Radar: the cars within 20 metres, seen from above with your car pointing up. A car alongside turns red and
    lights a red arc on that side of the ring. In iRacing, which shares no positions, a car that isn't
    alongside is a bar ahead or behind. If left and right are swapped, the spotter's swap setting turns the
    radar too.
  - Tyres: each tyre's temperature (°C) and pressure (psi): blue cold, green in the window, red too hot. Every
    sim except iRacing, EA WRC and DiRT Rally 2.0. The left, middle and right of the tread in Assetto Corsa,
    Le Mans Ultimate, rFactor 2 and RaceRoom.
  - SimCoach's built-in overlay solves your live pedal telemetry needs, so you do not need a separate input
    trace app just to see your braking and throttle curves.


Tabs & settings
---------------
  - Simple view: new installs open with just the coaching essentials: the Live, Laps & corners,
    Settings and Reports tabs, and only the everyday settings. Click "Show everything" (top right) for
    the Radio check, References, Best laps and Log tabs and every setting (mic input and boost, speech
    recognition model, AI model and "Who does what", split deltas, library, F1 port, SimHub sharing,
    phone screen, spotter swap); "Simple view" hides them again. Nothing is switched off while hidden.
    Copies updated from 6.17 or earlier keep showing everything until you click "Simple view".
  - Live: live delta, lap KPIs (last, best and theoretical best lap, your pace against the target as a
    percentage of a quick lap for your sim and class, and your consistency: how much clean laps vary), latest
    coach call, current focus corners, today's goal from last session, Hold to talk, Test voice, Setup sheet
    button, and Quiet mode toggle.
  - Quick setup: on first launch SimCoach takes you through five short steps: your name, whether you're new
    to this, where the coach's voice should play (with a test call), a one-minute wheel and pedal check,
    and which wheel button you hold to talk. Run it again any time from
    Settings > Quick setup.
  - Best laps: your best lap per sim / track / car, ready to share. Tick "Share new best laps
    automatically" to send new and improved laps to the library without being asked each time (off by
    default; no account needed).
  - Radio check: test push-to-talk, microphone level meter, speech recognition, coach reply, voice output,
    and total round-trip time before launching a sim, or send a typed question. The microphone row names the
    host API that opened your mic (WASAPI shared mode is preferred; it never takes the mic exclusively) and
    shows the 0.4 seconds already recorded before you pressed.
  - Laps & corners: live session lap table and turn-by-turn loss, minimum speed, and the latest issue in
    each corner.
  - Settings:
    * Voice & audio: driver name, coach voice, speaking speed, volume, speaker/headset (including VR
      headsets), microphone, mic input (host API), mic boost, and speech recognition (offline recognition runs
      on your PC for free and is tuned for radio: speech-band filtering, a noise gate, radio bias words and a
      second decode when a first one looks thin; "OpenAI online (uses key)" sends only your push-to-talk clips
      to OpenAI and falls back to offline recognition if the connection drops). Supports Microsoft neural
      voices, Google voices, and local neural voices.
    * Wheel buttons: bind Push-to-talk (hold), Repeat last message, Mute/unmute coach, Braking tones
      on/off, Show/hide the overlays, the radar or the tyres, Start/stop a data capture, and Show/hide the setup
      sheet. Works while the game has focus (F8 is the keyboard fallback for push-to-talk). "Check wheel and
      pedals" runs the guided test on its own.
    * Coaching: talk level (Quiet / Normal / Chatty), Coach personality (Apex all-round pro, Rotation,
      Composed, Feel, Exit, or Data; say e.g. "data coach" or "switch to composed style" on the radio),
      braking tones, "I'm new to this", "Tell me why when I spin or crash", split deltas, auto-start, F1 UDP
      port, and SimHub port sharing. At Normal, the lap debrief is short (lap time, gap to your best, one
      coaching point, fuel warnings) and corner callouts cover your focus corners and big losses; Chatty adds
      everything else. Laps spoiled by traffic, a yellow flag, and the first lap after a pit stop, are never
      roasted or blamed. New installs start with the Composed coach and Important-only crew lap reports.
    * Phone / tablet screen: click "Phone screen" at the top of the SimCoach window. It switches the live
      page on and shows a QR code and an address: connect the phone or tablet to the same Wi-Fi as the PC,
      scan the code with its camera (or type the address into its browser) for a big live delta, lap times,
      position, gaps, fuel and the coach's last call. "Test on this PC" opens the same page in your browser.
      The same switch is the "Phone / tablet live screen" tick box in Settings. Read-only: nothing on the
      page can change SimCoach. Crew banter never holds up urgent calls: an urgent call cuts it short.
    * SimHub dashboard: "Send coaching to SimHub dashboards" (Settings, on by default) feeds SimCoach's
      plugin for SimHub. To install it, click "Install SimHub dashboard" in Settings: SimCoach finds SimHub,
      copies the plugin and dashboard in and offers to restart SimHub (say yes if Windows asks for permission,
      and yes if SimHub asks to enable the SimCoach plugin). Then in SimHub: Dash Studio > SimCoach > Play. The
      button also updates the dashboard after a SimCoach update. The dashboard has four screens:
      Waiting (status, today's goal, target lap), Coach (big delta with a gain/loss bar, the coach's last
      call lit up while it's new, focus corners, goal, lap / last / best / theoretical, pace against the
      target, consistency, position, gaps, fuel, and ON AIR / LISTENING / MUTED / TONES OFF lights),
      Corners & laps (where the time went last lap, recent laps, goal progress) and Controls (touch buttons:
      repeat, mute, braking tones, overlay, setup sheet, data capture). In SimHub's Controls and events you
      can map SimCoach.Repeat, .Mute, .BrakeTones, .Overlay, .SetupSheet, .Capture and the SimCoach.PushToTalk
      input to any button SimHub sees; every value is also a SimCoach.* property for your own dashboards,
      and SimCoach.CoachLine, .NewBestLap and .GoalDone are events for LEDs and ShakeIt. Everything stays on
      this PC. Details: simhub\README.md.
    * Updates: "Tell me when an update is out" (on by default) checks GitHub for a newer SimCoach at start-up
      and every 12 hours. A banner offers Install update (downloads the new SimCoach-Setup.exe, checks it
      against the checksum GitHub publishes for the release, and runs it;
      it closes SimCoach and saves your session), What's new, or Not now (skips that
      version). If you run SimCoach from the zip folder instead of the installer, it offers Download.
      "Check now" checks straight away.
    * Conversation (AI): free AI is used first. Click "Get a key" next to Gemini, Groq or OpenRouter, make a
      key on their website, paste it in and click "Test my keys". One is enough; with more, SimCoach moves on
      when one is busy or out of free requests for the day. OpenAI, DeepSeek and Anthropic (Claude) keys are
      optional and paid, and are asked when no free one can answer ("Main provider" says which goes first).
      Untick "Use free AI first" to ask your main provider first. A Gemini or Groq key is only free while
      billing is off on that account. Free plans may keep and learn from what's sent: your questions and
      session data. With a Gemini or OpenRouter key, most crew banter uses the built-in lines unless you pick
      a provider for it. Keys are stored in %APPDATA%\SimCoach\config.json, encrypted so that only your
      Windows account on this PC can read them (or set the OPENAI_API_KEY, GEMINI_API_KEY, GROQ_API_KEY,
      OPENROUTER_API_KEY, DEEPSEEK_API_KEY or ANTHROPIC_API_KEY environment variable). With "try my other
      keys" ticked, if the chosen provider is down or busy SimCoach asks the next one you have a key for.
      Online speech recognition always uses the OpenAI key. "Who does what" sends each job to the provider you
      choose: radio answers, crew banter, setup briefings, the session analysis and understanding commands
      (for example DeepSeek for the frequent, cheap banter and OpenAI for answers). "Automatic" asks free AI
      first, then the main provider; so does a job whose provider has no key. "Write a coach's analysis and
      practice plan into each report" adds an AI-written verdict, what went well, where the time goes and a
      practice plan to each Coach Report and after-race text (written in the background a few seconds after
      the report; after a race the coach also reads out the verdict and the first thing to practise).
      "Understand commands however I word them" turns the loosely worded commands on or off.
  - References: view, delete, export, and import reference laps (%APPDATA%\SimCoach\references). Import a
    faster driver's reference JSON to be coached against their lap.
  - Reports: browse, open, write mid-session snapshots, or delete HTML Coach Reports, text after-race
    debriefs, and text setup sheets (saved in Documents\SimCoach Reports, including OneDrive Documents).
  - Log & data capture: view live logs (%APPDATA%\SimCoach\simcoach.log) or record a 60-second (up to
    5-minute) telemetry capture zip into Documents\SimCoach Reports\Captures via the Log tab button, a
    wheel button, or by saying "start capture" / "stop capture". Captures contain only game telemetry and
    session logs, never your settings or API keys.


Support and links
-----------------
  - Support SimCoach on Patreon: https://www.patreon.com/cw/SimCoachAI
  - My mods on OverTake.gg: https://www.overtake.gg/downloads/authors/jcedwar61.4479010/
