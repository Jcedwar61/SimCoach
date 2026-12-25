SimCoach - live English voice coach for your sims
==================================================

Quick start & installation (Windows 10 / 11)
--------------------------------------------
  - With the installer: run SimCoach-Setup.exe, a standard setup wizard (Next, I Agree, Next, Install,
    Finish).
    * Installs for your Windows account only (no admin rights needed), by default into
      %LOCALAPPDATA%\Programs\SimCoach (you can pick another folder), adds SimCoach to the desktop and Start
      menu (you choose which), and registers an Uninstall entry under Settings > Apps > Installed apps.
    * The progress page downloads uv (the Python runner, from github.com/astral-sh/uv), Python 3.12,
      SimCoach's packages, and offline speech recognition (a large download; how long it takes depends on your
      connection) so the first launch opens straight away. If a download doesn't finish, the last page says so and SimCoach finishes it the
      first time it starts. Silent install: SimCoach-Setup.exe /S.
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


Beginner mode: new to sim racing?
---------------------------------
  - Turn it on: pick "I'm new to this" in Quick setup, tick it in Settings > Coaching, or just say
    "I'm new to this".
  - Plain words, one tip at a time, and praise for clean laps. No tenths, lap times or setup talk.
  - Five short lessons, each unlocked by doing the last: a clean lap, braking in a straight line, finishing
    your braking before you turn, squeezing the throttle on, and three laps within a second of each other.
  - Help with your first three races: what to aim for, how to get through turn one, what each flag means.
  - For everyone: a one-minute wheel and pedal check, "what does that mean?", "why did I spin?", "where should
    I start?" and "is my force feedback OK?". The details are under 6.36 below.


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


What's new (latest updates)
---------------------------
  - Free AI first (6.42):
    * SimCoach uses AI services with a free plan (Google Gemini, Groq, OpenRouter) before any paid key. Paid
      keys still work. If a provider stops offering a model, SimCoach switches to another of theirs.
  - Fixed: AI features with a DeepSeek key (6.41):
    * DeepSeek set 24 July 2026 as the last day for the model SimCoach used by default (deepseek-chat).
      SimCoach now uses its replacement, deepseek-flash, and moves saved settings over by itself. OpenAI,
      Google Gemini and Claude keys aren't affected. Not tested with a real DeepSeek key.
  - Faster start, race questions answered without an AI key, and bugs fixed (6.40):
    * New in the library: a driven lap in Assetto Corsa's Mazda MX-5 Miata at Barcelona, the Red
      Bull Ring and Monza. The calculated starter laps there were over 25 seconds quicker.
    * The window is ready in about a third of the time (measured here: 4.2 seconds before, 1.3 now), and the
      Best laps list reloads almost at once.
    * "What position am I in", "how many laps left", "is it going to rain" and "do I have a penalty" are
      answered from the sim straight away. If the sim doesn't give SimCoach the answer, it says so.
    * Fixed: starting SimCoach just after a lap had begun could save a Turn 1 time that no lap can beat. A lap
      saved that way is put right when it's next loaded.
    * Fixed: formation laps timed in sims that don't count them; a flashback over the line taken for a restart.
    * Fixed: a pit stop called when the fuel reaches the flag.
    * Fixed: setup rows with an old and a new value ("56 % -> 55 %") and fuel sums read wrongly.
    * Fixed: a short session wiped the goals carried over from the last one, and the old tyres' heat counted
      against a new set after a stop.
    * Fixed: a spin from too much throttle blamed on lifting off; a tow counted as a quick lap; a damaged
      library download not fetched again.
    * Fixed: in the rain, SimCoach compared you with your best dry lap and told you to brake later. Now wet laps
      aren't compared with dry ones, and the braking beeps stop until it dries.
    * Fixed: after a lap behind a safety car, the slow lap was used to tell you what to work on next.
    * Fixed: "I don't want braking tones" turned them on.
    * Fixed: "Install update" did nothing after "Not now" was pressed during the download.
  - Race overlays redrawn, and bugs fixed after going through the whole app again (6.39):
    * Pedals and telemetry: smooth traces, larger numbers, three sizes (right-click it). A new bar under the
      delta grows right in green while you're gaining and left in red while you're losing. The bracket beside
      each pedal gauge shows how much your reference lap uses at that point.
    * Radar: smooth rings and car shapes. A car alongside lights a red arc on the ring, on its side.
    * Tyres: one tile for each tyre, coloured by temperature, with the pressure underneath.
    * Fixed: laps behind the safety car and the formation lap spoiled the fuel and pace figures; "box this
      lap" on the last lap or in the pit lane; a stop in the dry with rain on the way.
    * Fixed: a tyre pressure for one tyre on the setup sheet changed both. SimCoach only changes a pressure when
      the row is clear; one with a condition ("if it overheats"), or one it can't place, is left as a note.
    * Fixed: in iRacing, ticking another row sent the pressure or fuel request again.
    * Fixed: a fuel load with "incl. reserve" behind it wasn't set.
    * Fixed: a slow first lap merged corners into one. Maps saved that way are repaired.
    * Fixed: tyre and brake heat weren't called in a race after a long practice.
    * Fixed: in rFactor 2 and Le Mans Ultimate the BRAKE tone and braking points were off.
    * Fixed: a car in the pit lane was called as alongside.
    * Fixed: with the internet gone, calls came late. The Windows voice now takes over.
    * Fixed: "don't apply the setup", "no more coaching" and similar did the opposite.
    * Fixed: AI errors now say when an account is out of credit or a free limit is used up.
    * Known limits: tested with simulated data and simulated races, not in the games themselves.
  - Share best laps without a GitHub account (6.38):
    * Share selected, Share all new and automatic sharing work without signing in to anything. Getting laps
      from the library never needed an account. Signing in to GitHub is optional.
    * Without an account a lap goes through ntfy.sh, a free drop-off service that deletes it after 12 hours.
      Your name isn't sent. The library's check picks the lap up, usually within the hour.
    * Known limits: tested against stand-ins for GitHub and the drop-off, not yet with a real driver's lap.
      ntfy.sh takes 250 messages a day from one internet address, and a lap needs about five.
  - Overlay: ABS and traction control, steering, radar, tyres (6.37):
    * ABS and traction control on the pedal trace: ACC, AC EVO, Le Mans Ultimate, RaceRoom, and Assetto
      Corsa with Custom Shaders Patch. ABS only: iRacing and Automobilista 2.
    * Steering trace: every sim. In degrees in AC EVO, Le Mans Ultimate, rFactor 2, RaceRoom and iRacing, as a
      percentage in the others.
    * Radar, a see-through overlay of its own that you place anywhere on the race screen: every circuit sim.
      Assetto Corsa needs Custom Shaders Patch or CrewChiefEx.
    * Tyre temperatures and pressures, another see-through overlay of its own: every sim except iRacing,
      EA WRC and DiRT Rally 2.0. The left, middle and right of the tread in Assetto Corsa, Le Mans Ultimate,
      rFactor 2 and RaceRoom.
    * The overlay says so when a sim doesn't share something. All of this has been tested with simulated data,
      not yet in the games themselves.
    * Shared laps are added by themselves again: GitHub switched off the trigger the library's check used on
      2 December. The check now runs twice an hour, so a lap you share is usually in within the hour.
    * Fixed: the line under the buttons on the Reports tab is no longer cut off when the folder's path is long.
    * Claude Max, Ultra and Team plans include monthly API credits: Settings shows how to claim them when Claude is
      the AI provider. Anthropic doesn't let other apps sign in with a Claude plan, so an API key is still needed.
    * Fixed: "Box this lap" for fuel or energy came one lap too late.
    * Fixed: iRacing and AC EVO layouts of one circuit shared a saved lap. Your laps move to the right layout.
    * Fixed: the crew compared gaps to different cars, took safety car laps for worn tyres, suggested stops on
      the last lap and got the best lap wrong in sims that report it late, such as iRacing.
    * Fixed: a drill lost its corner after a new map or an invalid lap.
    * Fixed: "don't work on turn two" started a drill; questions about target pressures, a good lap time or fuel
      per lap got the wrong answer; one-word commands could be lost.
    * Fixed: quiet mode, tones, splits and personality changed by voice or wheel button were lost on restart.
    * Fixed: wheel buttons stopped after a short USB dropout; with your microphone unplugged or busy, the
      Windows default now stands in until it works again.
    * Fixed: LMP2 and LMP3 at Le Mans were measured against a Hypercar, and F2 against Formula 1.
    * Fixed: overlays placed against the left or top edge jumped away.
    * Fixed: updating with an overlay open didn't save the session.
    * Fixed: a crash when your only saved lap at a track wasn't clean, and several smaller things.
  - Real racing drivers' laps, expert reference laps (6.36):
    * Expert reference laps: six laps recorded in Assetto Corsa by quick human drivers are now in
      the library: the BMW Z4 GT3 and the Dallara F317 at Barcelona, the Red Bull Ring and Monza.
      They come from a published research dataset whose drivers include a professional esports
      driver and four experts who race online. It doesn't say who drove which lap, so SimCoach
      doesn't either. Drive one of those combinations and you're coached against that lap until you
      beat it.
    * What real drivers do here: ask "what's the real life lap time here?" and SimCoach gives the
      quickest real lap it knows for your class at that circuit, with the driver, car and date, the
      quickest race lap, and how your best compares. It has 31 circuits from the World Endurance
      Championship, IMSA, the European and the Asian Le Mans Series (2021 to 2026), and Formula 1
      pole laps at 45 circuit layouts from 1994 to 2026. It never compares your car with another
      class.
    * Drivers past and present: "How fast was Michael Schumacher here?" gives a Formula 1 driver's
      best pole lap at the circuit.
    * Real corner speeds: "How does a real driver take turn 4?" gives the slowest speed and braking
      distance of a real Formula 1 qualifying lap, for 25 circuits, and at Laguna Seca an expert's
      lap in a 1963 Corvette Grand Sport. In a different kind of car it tells you not to copy them.
    * Your pedals against real drivers: "Compare my pedals with a real driver" times three moves on
      your clean laps and sets them against expert drivers in a real race car: throttle to brake,
      building brake pressure, and brake back to throttle. The figures are measured the same way for
      both, from recordings of two expert drivers in a 1963 race car published by Stanford
      University.
    * How steady the professionals are: "How consistent am I?" now also tells you how much real
      professionals' laps vary over a stint: about half a percent in GT3. There are figures for GT3,
      GTE, LMP2 and the top prototype class. They come from thousands of real race stints, measured
      the way SimCoach measures yours.
    * In the report too: the Coach Report has a "Real life at this track" table, the Starter laps
      table lists the real times, and the AI engineer is given them so it doesn't have to guess.
    * Your best is your best: with somebody else's library lap loaded, SimCoach used to call its
      time "your best". It now says "the reference lap", and your best is only ever a clean lap you
      drove. Importing a lap file asks whether it's yours.
    * Know what it is: real times are from real cars, tyres and weather, so they are a guide and
      never your target or reference lap. There are no real corner speeds for GT cars or prototypes.
      The Formula 1 telemetry is measured about four times a second, so its speeds and braking
      distances are approximate.
  - New drivers: lessons, wheel and pedal check, plain words, why you spun, first race help (6.36):
    * I'm new to this: one question in Quick setup (or a tick in Settings > Coaching, or say "I'm
      new to this") switches the coach to everyday words, one tip at a time and praise for clean
      laps. No tenths, lap times or setup talk.
    * First-hour lessons: in that mode, five short steps, each unlocked by doing the last: a clean
      lap, braking in a straight line, finishing your braking before you turn, squeezing the
      throttle on, and three laps within a second of each other. Say "what's my lesson", "skip the
      lesson" or "start the lessons again".
    * Wheel and pedal check: a one-minute guided test in Quick setup and Settings, or say "check
      my pedals". It finds a pedal that never reaches 100 %, doesn't return to zero, jumps about
      or shares its signal with the other one, and a wheel that is off centre or reads the wrong
      way round, and says how to fix each.
    * "What does that mean?": ask after any call and SimCoach explains the racing term in it in
      one sentence. "What does understeer mean?" works at any time. No internet or AI key needed.
    * Why you spun: after a spin or crash the coach tells you the likely cause and what to do next
      time, for example "You lost the rear because you lifted off mid-corner." This is on for
      everyone; untick it in Settings, or ask "why did I spin?".
    * Where to start: ask "where should I start?" for an easy car and track in your sim. In
      new-driver mode it also warns you, once, about a very hard first choice such as a Formula 1
      car at the Nordschleife.
    * When to turn the aids down: ask "can I turn the traction control down?". It says yes after
      five clean laps that are close together, one step at a time, and tells you to go back up if
      you then spin.
    * Force feedback check: ask "is my force feedback OK?" after a minute of driving, and it tells
      you whether the wheel is set too strong and losing detail, too weak, or about right.
    * First race helper: for your first three races in new-driver mode: what to aim for, how to
      get through turn one, and what each flag means the first time you see it. Ask for "first
      race tips" at any time.
    * Known limits: all of this was tested on simulated driving and a simulated wheel, not on real
      hardware or in a game, so if the wheel check says something that doesn't fit, trust the
      wheel maker's own software. The force feedback check works only in Assetto Corsa, ACC,
      rFactor 2 and iRacing. SimCoach can read the traction control and ABS levels only in ACC; in
      other sims it goes by your laps alone. The lessons are for circuits, not rally stages, and
      the cause of a spin is a best guess from your inputs.
  - More starter laps, every one audited, right layout and start line (6.35):
    * Starter laps at more circuits: the library now has track shapes for 172 circuits and
      layouts, on top of the 24 built in, so SimCoach can call braking points from your first lap
      at far more places. They download by themselves, in earlier versions too.
    * Every starter lap audited: the start lines of Monaco, Sonoma, the Daytona road course and
      the Charlotte Roval were wrong and are fixed. Paul Ricard without the Mistral chicane,
      Watkins Glen with the Inner Loop and the present Yas Marina were missing and are added; F1
      25 gets the present Albert Park and Barcelona.
    * The right version of a circuit: where a circuit has several layouts of nearly the same
      length, SimCoach now uses the one made for your sim, or else the nearest in length. Tracks
      named as ovals no longer get a road course's starter lap.
    * Finds the start line anywhere: if a sim starts its lap somewhere other than expected,
      SimCoach now looks round the whole lap for the place that fits, and drops the starter lap if
      none clearly does.
    * Known limits: starter laps are calculated, not driven. Against 70 real lap times they are
      1.9 % out on average, but most of the smaller circuits have no real time to check against,
      so treat their braking points as approximate until your first clean lap replaces them. The
      line-up was tested on simulated drivers, not in a game. Outside F1 25, the old and new
      Barcelona and Albert Park are too close in length to tell apart, so the older layout is
      used.
  - iRacing spotter, heat by corner, race re-planning, setup advice from your laps, rally splits (6.34):
    * iRacing spotter and pit requests: "Car left", "Car right" and "Clear" now work in iRacing.
      Ticking a fuel or tyre pressure row on the setup sheet asks iRacing's pit crew for it at your
      next stop; nothing changes on the car until you pit. A pressure row also orders new tyres, and
      unticking clears that whole request, including anything you set in iRacing's own pit menu.
    * AC EVO gaps: gaps to the cars ahead and behind in a race, so the crew's gap calls work there.
      Tyre wear and damage are still not available.
    * Tyre and brake heat by corner: when a tyre or the brakes run hot lap after lap, the engineer
      says which corners it comes from and what you are doing there: "Front left is overheating.
      Most of it comes from turn 3: you're carrying a lot of steering on the throttle there." Brake
      temperatures are now read in Assetto Corsa, ACC, AC Rally, AC EVO, LMU, rFactor 2, AMS2,
      RaceRoom, F1 25 and DiRT Rally 2.0. Ask "how are the brakes?".
    * The race plan follows the race: under a safety car or full-course yellow the Strategist tells
      you whether to stop, with what the stop costs when it is known ("a stop now costs about 12
      seconds instead of 31"), and waits for the pit lane to open in iRacing, rFactor 2 and LMU. It
      says the new plan once when fuel use changes it, ties the stop you still owe to rain or
      damage, and plans on virtual energy when that runs out before fuel. Ask "what's the plan?".
    * Setup advice from your own laps: after four clean laps SimCoach reads understeer, oversteer,
      wheelspin and lock-ups from your driving. A problem at several corners becomes one or two
      unticked rows on the setup sheet under "From your laps"; a problem at one corner becomes a
      driving tip instead. It speaks when you stop in the pits in practice or qualifying. Ask "how's
      the balance?".
    * You against a friend: add a friend's exported lap on the References tab, say whose it is, and
      the Coach Report gets a "You vs" section: both times, both speed traces, and corner by corner
      where the gap is. Or say "compare me with" and the name. The name stays on your PC.
    * Rally stages: from your second run of a stage, split calls against your best run ("Split 3, 4
      tenths up"), the section that cost you most at the finish, and warnings learned from your own
      earlier runs ("Heavy braking in 150", "Care here, you came to a stop last time"). The games
      send no pace notes, so SimCoach cannot read those out.
    * Known limits: none of this release has been run in a real game; it was tested on simulated
      data. The marks for hot tyres and brakes and for car balance are first settings and may speak
      too often or too rarely. Rally coaching in AC Rally is unconfirmed. Balance reading is weaker
      in iRacing and AC EVO, which send no wheel speeds.
  - TC / ABS / wing levels, two changes in a row, corrected plans (6.33):
    * TC, ABS and rear wing levels: "Set TC to 4", "Put the ABS on 3" and "Rear wing | 6" now set
      that level instead of being kept as a note; in Assetto Corsa the level goes onto the car.
      Changes in clicks ("TC up two", "Wing +2") work as before, and the tick's badge tells the two
      apart ("Wing set to 3", "Wing +3").
    * A bare number is your call: a row that is only a number under a wing, TC or ABS heading ("Rear
      wing | 3") is read as a level; a line under the row says so, and one click on it switches the
      row to that many clicks.
    * More than one change in a row: a setup sheet row can carry two changes: both ends ("Fronts
      +0.3 psi, rears -0.2 psi", "Front +1, rear -1"), both aids ("TC 4, ABS 3"), a second part
      named with its own amount ("Bias +0.5 % and ducts open one"), and the stops, start fuel and
      start tyre of a plan ("One stop, 62 litres, start on mediums"). A reason is still not a
      change.
    * Spoken setup calls: a spoken medium or hard choice is applied; a plan corrected as it is said
      keeps the correction ("We planned two stops but I've changed my mind, we're doing one"); a
      rival's fuel, stops and tyres, tyres for a later stint, and TC or ABS advice for later in the
      race are no longer applied; "Lose two litres" takes fuel off instead of setting a two-litre
      tank. Many more ways of saying pressure, fuel, anti-roll bar and stop changes are understood,
      including "sway bar" and pounds.
    * Stops and tyres: "Single stop on lap 18" and "that's our only stop" are one stop; rows that
      name two tyres ("Soft / Medium", "Softs. Mediums are the backup") pick the one you start on in
      far more cases.
    * Changes from the current value: "Current - 1" and "Baseline - 1 click" take one off; several
      of these used to go the wrong way, and "Current - 3 litres" set the tank to 3 litres.
    * Known limits: setup advice is free text, and wordings SimCoach has not met can still be
      misread, so check each tick's badge. A row marked "Unclear: level or clicks?" is not applied.
      A second change given as a condition ("then soften the rear bar if needed") is not applied.
      Setting a TC, ABS or wing level in Assetto Corsa is new and has not been tried on a real car
      yet.
  - AC EVO race end, setup sheet and spoken setup calls read as written (6.32):
    * AC EVO race end: a timed race now ends on the chequered flag and gets its finish call; a lap
      count the game fills in for a timed race can no longer end it early, and a race you left on
      lap one no longer decides the next one.
    * Setup sheet rows are read the way they are written: a row changes the setting it names; the
      reason after an instruction ("... to reduce oversteer") never changes the direction, the
      amount, the setting or which end of the car; "No change" rows change nothing. Fuel rows cope
      with ranges, margins and fuel for a stop; pressure rows with hot targets, windows and
      readings; plus more ways of writing brake duct, pit-stop, differential, anti-roll bar and rake
      changes.
    * Tyre choice: a row that describes the weather, keeps a second tyre ready, rules one out
      ("Softs won't last, mediums") or lists stints picks the tyre you start on; "Slicks (medium)"
      picks the medium.
    * Spoken setup calls: a radio line with two instructions becomes two steps; reasons, predictions
      and remarks ("good traction out of the chicane") are no longer applied as changes.
    * Unticking a setup item: puts back exactly what was there before, keeps what the other ticked
      items ask for, and in Assetto Corsa takes off only that item's change.
    * Smaller fixes: the Assetto Corsa cars link no longer resets the spotter on a half-written
      read; no microphone logs one line instead of one a second; quiet mode survives saving
      settings; lap numbers in the analysis after 60 laps.
    * Known limits: the tyre row is free text, and rare wordings that name two tyres without a clear
      choice ("Soft / Medium", "Softs. Mediums are the backup") can pick the wrong one; check the
      tick's badge. Spoken soft/medium/hard choices are not applied. "Single stop on lap 18" without
      a stop count reads as no stop.
  - Multi-class calls, pit stop cost, AC EVO race data, F1 25 penalties (6.31):
    * Multi-class races: a quicker class closing in behind and slower-class traffic ahead are called.
    * Pit stops are timed (pit lane included) and remembered per track; the Strategist says when the gap
      behind makes your next stop free. Ask "how long is a pit stop?".
    * AC EVO: spotter, race position, race length, flags, fuel tank size and engine temperatures.
    * F1 25: time penalties, drive-through and stop-go penalties, corner-cutting warnings.
  - Assetto Corsa spotter and gaps without CrewChiefEx (6.30):
    * With Custom Shaders Patch, SimCoach's own in-game app shares every car's position: nothing to set up.
      Restart Assetto Corsa once after updating.
    * CrewChiefEx is still used as a fallback when Custom Shaders Patch or SimCoach's app isn't available.
  - Bug-fix release (6.29): a review of the whole app found and fixed about 70 problems.
    * Setup sheet: brake-bias direction, pressure ranges, hot-pressure targets, one-stop and no-refuel plans and
      "1-2 clicks" are applied correctly.
    * Voice commands: ordinary sentences and questions no longer unmute the coach, change tones or apply a setup.
    * Laps and crew: late last-lap times, drills carried into a race, out-of-date "Box this lap" calls, tyre wear
      on fresh tyres and RaceRoom rival car names are fixed.
    * Sims: iRacing field size and race finish, AMS2 time left and tyre pressures, LMU / rFactor 2 local yellows.
    * Your files: a locked settings, lap or history file is no longer overwritten, and two tracks or cars whose
      names come out as the same file name each keep their own lap.
    * App window: "Not now" during an update download, the tones button, unmuting and export errors.
  - One-click SimHub dashboard (6.28):
    * Settings > "Install SimHub dashboard" puts SimCoach's plugin and dashboard into SimHub: no PowerShell.
    * The mouse wheel over a dropdown no longer changes it, and small windows no longer cut off buttons or text.
  - Readable dropdown menus (6.27):
    * Every dropdown in Settings is wide enough for its longest option, long headset names included. In a small
      window the two Settings columns stack, so nothing is cut off.
  - ElevenLabs voices removed (6.26):
    * The voice option added in 6.25 is gone. Any role set to an ElevenLabs voice goes back to its default voice.
  - Claude as an AI provider (6.24):
    * Settings now lists Anthropic (Claude) next to OpenAI, Google Gemini and DeepSeek. Paste an Anthropic API key
      (get one at console.anthropic.com) and pick a model: Opus 5.5 is the default; Sonnet and Haiku 5.5 are
      cheaper. It works with the same jobs, fallback and key encryption as the others.
  - Click-to-apply pre-race setup sheet pop-up:
    * When the Strategist and Coach call a pre-race setup (or when you ask for one), a checklist window
      opens with exact adjustments grouped by area: Fuel, Strategy, Tyres, Brakes, Aero, Suspension,
      Differential, and Electronics.
    * Click any box (the checkbox, setting name, change text, or the Apply badge) to immediately apply that
      setting in the sim.
      Assetto Corsa (needs Custom Shaders Patch): the change goes straight onto your car's current setup
      through the SimCoach Weather Link, and the sheet shows what really changed (e.g. "Rear wing 7 -> 6").
      In races and qualifying the car must be in the pits; in single-player practice it works anywhere. A
      box that couldn't be applied unticks itself and says why (not in the pits, the car has no such
      setting, already set). Unticking puts the car's own value back.
      Other sims: SimCoach writes the sim's garage setup file (SimCoach_Race.json for ACC, SimCoach_Race.svm
      for LMU and rFactor 2, plus a copy in Documents\SimCoach Reports\Setups) to load in the garage.
    * Click a ticked box again to revert that specific change back to baseline in the sim, or click
      "Apply all" / "Revert all" in the footer (or say "apply the setup" on the radio) to apply every
      change at once. "Apply all" first lists every value it will change (before -> after) and asks you
      to confirm; ticking one box shows what it changed; the radio reply says what was applied.
    * Opens by itself at the start of every session (practice, qualifying, race, hotlap or rally stage),
      even on a rolling start, together with the strategist and coach briefing. The full briefing plays the
      first session of the day with a car and track; later sessions get one short line (say "full briefing"
      for the rest, or "skip the briefing" to cut it). Settings > Race engineer, strategist & spotter:
      "Setup briefing" (Full once a day, then short / Full every session / Off) and "Open the setup sheet
      at the start of each session". Open or close it any time
      with the SETUP button on the in-game overlay, the overlay's right-click menu, a wheel button, or by
      saying "show the setup sheet". A sheet asked for later in a session, while driving, waits until you
      stop in the pits. It stays on top without stealing keyboard focus from your sim and remembers its
      screen position.
    * Every setup sheet is also saved as a text file in Documents\SimCoach Reports, listed in the Reports
      tab, and embedded as a table in your HTML Coach Report showing which items were applied in the sim.
  - Virtual energy, engine temperatures & track limits:
    * LMU and RaceRoom virtual energy: tracks energy usage per lap from lap one, warns when virtual energy
      is your stint limit before fuel ("energy's the limit this stint", "energy for three more laps", "two
      laps of energy left", "box this lap"), advises lift-and-coast when slightly short to the flag, and
      factors virtual energy into "should I pit?" and "how much fuel / energy?" calls.
    * Engine temperatures (LMU, rFactor 2, AMS2, RaceRoom, ACC, F1 25): learns your car's normal water
      temperature (and oil, where the sim reports it) over the first three laps that aren't pit laps, then warns when temperatures climb or become
      critical without nagging cars that naturally run warm. Ask "engine temps?" anytime.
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
    * Built-in spotter ("Car left / Car right / Three wide / Clear / Still there") and live gaps to cars
      ahead and behind work natively in ACC, LMU, rFactor 2, AMS2, RaceRoom, F1 25, and AC (with
      Custom Shaders Patch); AC EVO has them too. All with automatic tyre-radius calibration for lock-up and wheelspin detection across all
      wheel-speed sims.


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
  - Steering trace: the wheel's angle over the last few seconds, over your best lap's (dashed) when that lap is
    your own.
  - Radar: the cars within 20 metres, seen from above with your car pointing up. A car alongside turns red and
    lights a red arc on that side of the ring. In iRacing, which shares no positions, a car that isn't alongside is a bar ahead or
    behind. If left and right are swapped, the spotter's swap setting turns the radar too.
  - Tyres: each tyre's temperature (°C) and pressure (psi): blue cold, green in the window, red too hot.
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
    percentage of a quick lap for your sim and class, and your consistency: how much clean laps vary),
    latest coach call, current focus corners, today's goal from last session, Hold to talk, Test voice, Setup sheet button, and Quiet mode
    toggle.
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
      port, and SimHub port sharing. At Normal, the lap
      debrief is short (lap time, gap to your best, one coaching point, fuel warnings) and corner callouts
      cover your focus corners and big losses; Chatty adds everything else. Laps spoiled by traffic, a
      yellow flag, and the first lap after a pit stop, are never roasted or blamed. New installs start with the Composed coach and
      Important-only crew lap reports.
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
    * Conversation (AI): free AI is used first. Click "Get a key" next to Gemini, Groq or OpenRouter, make a key on
      their website, paste it in and click "Test my keys". One is enough; with more, SimCoach moves on when one
      is busy or out of free requests for the day. OpenAI, DeepSeek and Anthropic (Claude) keys are optional and
      paid, and are asked when no free one can answer ("Main provider" says which goes first). Untick "Use free
      AI first" to ask your main provider first. A Gemini or Groq key is only free while billing is off on that
      account. Free plans may keep and learn from what's sent: your questions and session data. With a
      Gemini or OpenRouter key, most crew banter uses the built-in lines unless you pick a provider for it. Keys are stored in %APPDATA%\SimCoach\config.json, encrypted so that only your
      Windows account on this PC can read them (or set the
      OPENAI_API_KEY, GEMINI_API_KEY, GROQ_API_KEY, OPENROUTER_API_KEY, DEEPSEEK_API_KEY or ANTHROPIC_API_KEY environment variable). With "try my other keys"
      ticked, if the chosen provider is down or busy SimCoach asks the next one you have a key for.
      Online speech recognition always uses the OpenAI key.
      "Who does what" sends each job to the provider you choose: radio answers, crew banter, setup
      briefings, the session analysis and understanding commands (for example DeepSeek for the frequent,
      cheap banter and OpenAI for answers). "Automatic" asks free AI first, then the main provider; so does
      a job whose provider has no key. "Write a coach's analysis and practice plan into each report" adds an
      AI-written verdict, what went well, where the time goes and a practice plan to each Coach Report and
      after-race text (written in the background a few seconds after the report; after a race the coach
      also reads out the verdict and the first thing to practise). "Understand commands however I word
      them" turns the loosely worded commands on or off.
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
