# SimCoach: a live voice coach and race crew for sim racing (Windows 10/11)

**Drive. Hear where the time is. Fix one corner at a time. Come back quicker next session.**

[![SimCoach live tab: live delta to best, lap times and the coach's focus for the next lap, with the preview video](docs/screenshots/preview-live.png)](simcoach_preview.mp4)

**[▶️ Watch the preview (simulated session)](simcoach_preview.mp4)**

SimCoach listens to your sim's telemetry and coaches you over the radio as you drive: braking tones before the
corners that matter, a diagnosis as you exit them, one thing to work on after each lap, and a written report
when you stop. Then it carries your weakest corner into the next session as a goal and tells you when you've
fixed it.

## Why SimCoach

- **Keep your hands on the wheel:** the coach speaks its calls over the radio, and you talk back by holding a wheel button (F8 works too). Tyre temperatures, fuel and gap callouts arrive while you drive. The crew can play through a VR headset: pick it under Settings → Voice & audio.
- **Free to use, no subscription:** SimCoach is a free, noncommercial project (see [LICENSE](LICENSE)). Its coaching runs on your PC. Its AI answers and written analysis work with a free Google Gemini, Groq or OpenRouter key. OpenAI, DeepSeek and Anthropic (Claude) keys work too, and you pay the provider for what you use.
- **Works offline where it can:** speech recognition runs on your PC. AI answers and the online voice engine need internet access.

## Built for Drivers

* **Coaching from Lap One:** Includes a 1-minute pedal and wheel check, a plain-English Beginner Mode with 5 progressive first-hour lessons, and starter laps across 196 circuits and layouts—so you get real-time feedback right out of the box.
* **Smart Race Etiquette:** Knows the difference between a flying lap and a wet track, safety car, or formation lap. It never holds ruined laps against your goals, ignores cars in the pit lane on the spotter, and cuts banter instantly when a flag or pit call matters.
* **Local & Crash-Safe:** Coaching runs on your PC, and your telemetry stays there unless you add an AI key or share a lap. Your API keys are encrypted with Windows per-user security, updates are SHA-256 verified, and your lap history and button bindings are protected with atomic, crash-safe file writes.
* **No Account or AI Key Required:** Ask core race engineer questions (fuel, laps left, position, weather, penalties) completely offline with zero AI setup—or add a free Gemini, Groq, or OpenRouter key for open questions. Paid OpenAI, Claude, and DeepSeek keys work too.
* **Transparent Development:** The documentation says what each sim does and doesn't share, and releases come with honest "Known limits" notes so you always know what has and hasn't been tested.

## Download

- **[Download SimCoach-Setup.exe (Windows Installer, v6.43)](SimCoach-Setup.exe)**: free, no admin rights needed
- **[Latest release & full ZIP](../../releases/latest)**
- **[▶️ Watch the preview video (simulated session, MP4)](simcoach_preview.mp4)**

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

![The five quick-setup steps: your name, how much sim racing you've done, where you hear the coach, the wheel and pedal check, and the talk button](docs/media/quick-setup.png)

## See it in action

Screens from SimCoach 6.38, running a simulated session at Spa. The [100-second tour](docs/media/tour.mp4) and the clips
show the same tabs in an earlier version (6.24).

| | |
|---|---|
| ![Race setup sheet open over the Live tab, with a box to tick for each change](docs/media/setup-sheet.png) | ![Radio check: typed questions and the coach's answers](docs/media/radio-check.png) |
| **Race setup sheet**: the pre-race plan, each change ready to apply in the sim. [Clip](docs/media/setup-sheet.mp4) | **Radio check**: ask the coach anything, typed or spoken, and hear the answer. [Clip](docs/media/radio-check.mp4) |
| ![Laps and corners for the session](docs/media/laps.png) | ![Settings: voice, wheel buttons, AI provider and coaching](docs/media/settings.png) |
| **Laps & corners**: every lap, with the time lost and the speed for each corner. | **Settings**: add a free or paid AI key, choose the voice, wheel buttons and more. |
| ![Reference laps](docs/media/references.png) | ![Best laps](docs/media/best-laps.png) |
| **References**: the reference laps the coach measures you against. | **Best laps**: your fastest laps, by track and car. |
| ![Phone screen with live delta, lap, fuel and focus](docs/media/phone-screen.png) | ![The top of a Coach Report: best lap, pace against the target, consistency and the setup sheet](docs/media/reports.png) |
| **Phone screen**: live delta, lap, fuel and focus on a phone or tablet on the same Wi-Fi. | **Reports**: a written report for each session. |

### On the race screen

Three overlays, each placed wherever you like. The radar and the tyres are see-through. (Simulated data on a drawn
background.)

![Three overlays on the race screen: pedals and telemetry, a see-through radar, and see-through tyre temperatures and pressures](docs/media/overlay.png)

**Pedals and telemetry:** your live delta, the coach's tip, and a gauge each for brake and throttle. The bracket beside a gauge
is what your reference lap uses at that point. The bar under the delta grows right in green while you're gaining and left in
red while you're losing. The trace turns amber where ABS cuts in and violet where traction control does. Below that is
your steering.

![Pedals and telemetry overlay while braking: the ABS lamp is lit and the brake trace is amber](docs/media/overlay-pedals.png)

**Radar:** you're the white car in the middle, and the rings are 10 and 20 metres. Cars near you are yellow, and a car
alongside turns red. **The red arc on the ring is the "car alongside" warning:** it lights up on the side the car is
on, so you can see it without looking straight at the radar. The number is the distance to the nearest car.

![Radar overlay twice: a car alongside on the left lights the left side of the ring, and on the right the right side](docs/media/overlay-radar.png)

**Tyres:** the temperature and pressure of each tyre. Blue is cold, green is in the window, yellow and red are too hot. Where the
sim shares it, you see the left, middle and right of the tread.

![Tyre overlay twice: all four tyres in their window, and one cold, one hot](docs/media/overlay-tyres.png)

**Three sizes:** right-click any overlay for small, medium or large.

![The three overlays in small, medium and large](docs/media/overlay-sizes.png)

## SimHub dashboard

![SimCoach's SimHub dashboard: live delta, the coach's last call, focus corners, lap times, gaps and fuel](simhub/screenshots/coach.jpg)

Already use SimHub? Put the coaching on your wheel display, tablet, phone, second monitor or in-game overlay.
It's included with SimCoach.

**Install it, no commands or file copying:**

1. In SimCoach, open **Settings** and click **Install SimHub dashboard**. SimCoach finds SimHub, copies everything in
   and offers to restart SimHub. Say yes if Windows asks for permission.
2. If SimHub asks to enable the **SimCoach** plugin, say yes.
3. In SimHub, open **Dash Studio → SimCoach → Play**. On a phone or tablet on the same Wi-Fi, open
   `http://<your PC's address>:8888`.

**Use it:** start SimCoach and drive. Tap the bottom-left or bottom-right of the dash to change screen.

| ![Corners and laps screen](simhub/screenshots/corners.jpg) | ![Controls screen](simhub/screenshots/controls.jpg) |
|---|---|
| **Corners & laps**: where the time went last lap and why, your last eight laps, and your goal corners. | **Controls**: touch buttons to repeat the last call, mute, and switch braking tones, the overlay, the setup sheet and data capture. |

You can also map those controls and push-to-talk to any button SimHub sees, such as a button box or Stream Deck, and
use every value in your own dashboards. The [SimHub guide](simhub/README.md) has the details.

## Get going in three steps

1. **Install:** run `SimCoach-Setup.exe`. It installs Python, SimCoach's packages and free offline speech
   recognition. If Windows SmartScreen appears: *More info → Run anyway*.
2. **Quick setup** (opens by itself the first time): your name, whether you're new to this, where the coach's
   voice plays, a one-minute wheel and pedal check, and the wheel button you hold to talk (F8 works too).
3. **Drive.** Coaching starts on its own and waits for your sim. At nearly 200 circuits and layouts it
   coaches from lap one; anywhere else, your first clean lap maps the corners and coaching starts on the next.

## Beginner mode: new to sim racing?

Pick **I'm new to this** in Quick setup, tick it in **Settings > Coaching**, or just say *"I'm new to this"*. To turn it
off, untick it or say *"turn off beginner mode"*.

- **Plain words, one tip at a time.** No tenths, lap times or setup talk, and praise for clean laps.
- **Five short lessons**, each unlocked by doing the last: a clean lap, braking in a straight line, finishing your
  braking before you turn, squeezing the throttle on, and three laps within a second of each other.
- **Help with your first three races:** what to aim for, how to get through turn one, and what each flag means.
- **An easy place to start:** a car and a track to begin with in your sim.

These work for everyone, in any mode:

- **Wheel and pedal check:** a one-minute test that finds a pedal or wheel problem and says how to fix it.
- **Ask anything:** *"what does that mean?"*, *"why did I spin?"*, *"is my force feedback OK?"*, *"can I turn the traction
  control down?"*, *"what's my lesson?"*

| | |
|---|---|
| ![Quick setup step 2 with "I'm new to this" chosen and a list of easy cars and tracks](docs/media/beginner-setup.png) | ![Live tab in beginner mode: lesson 1 done, lesson 2 explained in plain words](docs/media/beginner-live.png) |

## How it coaches you

| When | What you get |
|---|---|
| **Before you start** | The target: what a quick lap is for your sim and class (87 benchmark times at 48 tracks), and **today's goal**: the corner that cost you most last session. |
| **On the approach** | Three braking tones timed to your reference lap's braking point at your focus corners. |
| **On the exit** | What went wrong, in plain words: *"Turn 5, 3 tenths lost. You braked 15 metres early."* |
| **After each lap** | Lap time, gap to your best and **one** coaching point for the next lap. Laps spoiled by traffic or a yellow flag aren't held against you. |
| **When you stop** | An HTML Coach Report: speed trace, turn-by-turn losses, pace against the target, consistency, and progress across sessions. Add an AI key and it also gets a written analysis and practice plan. |
| **Next session** | Your worst corners come back as the goal, tracked lap by lap on the Live tab, with a *"Goal done"* call once you've fixed them. |

![Coach Report: the speed trace of the best and last lap, and what each turn cost](docs/media/report.png)

Ask it things over the radio: *"what position am I in?"*, *"what's the target time?"*, *"how consistent am I?"*,
*"work on turn 3 for five laps"*, *"be quiet"*. The full list is in [README.txt](README.txt).

## Simple by default

A new install opens in **Simple view**: the Live, Laps & corners, Settings and Reports tabs and the everyday
settings. **Show everything** (top right) brings in the rest: radio check, reference and best-lap libraries,
the log and data capture, and every advanced setting. Nothing is switched off while it's hidden.

## Supported sims

Assetto Corsa, ACC, AC EVO, AC Rally, Le Mans Ultimate, rFactor 2, Automobilista 2 (*Shared Memory = Project
CARS 2*), RaceRoom, iRacing, F1 25 (*UDP 20777, format 2025*), EA WRC and DiRT Rally 2.0. Shares port 20777
with SimHub. iRacing has no tyre calls, and the rally games have no spotter (see
[README.txt](README.txt)).

## Everything it does

### Coaching

- **From lap one:** starter laps, calculated from the shape of the track, at 196 circuits and layouts, for eight classes of car.
  Your first clean lap replaces them. Anywhere else, that lap maps the corners.
- **Why you're losing time:** early or late braking, too much or too little brake, coasting, a late throttle, lock-ups,
  wheelspin and more, named at the corner exit.
- **Fair about it:** laps in traffic, under a yellow flag, on a wet track or straight after a pit stop aren't held against you.
- **Theoretical best:** your best run through every corner, put together into one lap.
- **Practice drills:** *"work on turn 3 for five laps"* scores that corner every lap and sums up what changed.
- **Race starts:** a reminder on the grid, then a review after turn one: launch, 0-100 km/h and places won or lost.
- **Why you spun:** the likely cause after a spin or crash, and what to do next time.
- **Six coach styles:** Apex, Rotation, Composed, Feel, Exit and Data. Switch by voice, and choose Quiet, Normal or Chatty.
- **Rally stages:** from your second run, split calls against your best run, the section that cost you most, and warnings from
  your own earlier runs. The games send no pace notes, so SimCoach can't read those out.

### Compare yourself

- **With a friend:** add their exported lap and the Coach Report shows both speed traces and where the gap is, corner by
  corner. Or say *"compare me with"* and their name.
- **With other drivers:** the shared library has real laps for some cars and tracks, and downloads one when it matches your
  exact sim, track and car. Share your own best laps in one click, or automatically. No account is needed.
- **With real racing drivers:** real lap times at your circuit by class (WEC, IMSA and the Le Mans Series), Formula 1 pole
  laps since 1994, real Formula 1 corner speeds, and how steady professionals are over a stint. *"Compare my pedals with a
  real driver"* times your footwork against two expert drivers in a real race car.

### Race crew

- **Engineer, Strategist and Spotter,** each with their own voice, and each can be switched off. They call fuel, energy,
  temperatures, wear, damage, track limits, flags, gaps, pit windows and cars alongside, as far as your sim shares them.
  Urgent calls cut in ahead of everything else.
- **A plan that follows the race:** what to do under a safety car, when fuel use changes, or when rain or damage means a stop.
  Ask *"what's the plan?"*.
- **What a pit stop costs:** SimCoach times your race pit stops, pit lane included, remembers the number for each track, and
  tells you when the gap behind makes the next stop free. Ask *"how long is a pit stop?"*.
- **Weather:** rain, a drying track and when to change tyres. ACC, F1 25 and Assetto Corsa also give warning of rain to come.
- **Tyre and brake heat by corner:** which corners overheat them, and what you're doing there.
- **Multi-class races:** a quicker class catching you is called as traffic to let through, not a fight for position, and a
  slower class ahead as traffic to clear.
- **Penalties in F1 25:** time penalties with the running total, drive-throughs, stop-gos and corner-cutting warnings.
- **Banter on quiet straights:** off, normal or lots, and clean unless you choose otherwise.

### Car setup

- **Setup briefing and sheet:** advice at the start of a session on fuel, stops, tyres, brakes, wing, anti-roll bars and more.
- **Tick a box to apply it:** in Assetto Corsa (with Custom Shaders Patch) it changes the car, and unticking puts your value
  back. In iRacing, fuel and tyre pressures are ordered for your next pit stop. *Apply all* lists every change and asks first.
- **Advice from your own laps:** after four clean laps SimCoach reads understeer, oversteer, wheelspin and lock-ups from your
  driving and suggests a change, or a driving tip when it's only one corner. Ask *"how's the balance?"*.

### Talk to it

- **Push-to-talk:** a wheel button, the F8 key or SimHub. Speech recognition runs on your PC, and starts just before you press,
  so the first word isn't lost.
- **No AI key needed for the basics:** position, laps left, fuel, tyres, damage, gaps, rain, penalties, lap times, your goal,
  your consistency and what a racing term means.
- **Optional AI, free first:** ask anything, use commands in your own words, and get a written analysis and practice plan in
  each report. A free Google Gemini, Groq or OpenRouter key is enough, and SimCoach uses free services before paid ones. You can
  also add your own OpenAI, DeepSeek or Anthropic (Claude) key and choose who does each job.
- **Voices:** Microsoft and Google voices online, or Kokoro, which runs on your PC. If the internet drops, the Windows voice takes
  over.

### Screens and reports

- **Three race overlays:** pedals and telemetry, radar, and tyres, each where you want it, with clicks passing through to the
  game; see [On the race screen](#on-the-race-screen). SimCoach's built-in overlay solves your live pedal telemetry needs, so
  you do not need a separate input trace app just to see your braking and throttle curves.
- **Phone or tablet screen:** scan a QR code for a big live delta, lap times, position, gaps, fuel and the last call.
- **SimHub dashboard:** the coaching on any SimHub screen, installed with one click; see
  [SimHub dashboard](#simhub-dashboard).
- **Coach Reports:** after each session, with your progress over time, last session's goals and drills, and an
  after-race debrief.
- **Best laps:** your best lap for every sim, track and car in one list, ready to share.
- **Data capture:** record up to five minutes of telemetry from the app, a wheel button or by voice.

### Your PC and your data

- **Coaching runs on your PC.** What goes out: the words to be spoken, if you pick an online voice; your questions and session
  data, if you add an AI key; and the laps you choose to share.
- **Your API keys** are saved encrypted for your Windows account.
- **Safe files:** your laps, history and settings are written so that a crash or power cut doesn't lose them.
- **Updates from inside the app:** checked against the checksum GitHub publishes before they're installed.
- **Works with [SimCast](https://github.com/Jcedwar61/SimCast):** its TV commentary drops while the coach and crew talk. The
  SimCoach installer can install it too.

The full guide is in [README.txt](README.txt), every release's changes in [CHANGELOG.md](CHANGELOG.md), the
library's rules in [references/](references/), developer tools and the release checklist in [tools/](tools/),
and third-party data credits in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

## What's new

### What's new in 6.43

**Fixed:**

- **Shared laps:** the automatic check that adds them to the library stopped when 6.42 came out. It works again.
- **Lap times:** when the sim's data drops out just before the line, a lap could count as seconds faster than it was. It's now
  timed to the line.
- **First lap of a race:** after a long wait on the grid, a first lap that was cut short could become your reference.
- **DiRT Rally 2.0 and EA SPORTS WRC:** a run now counts when the last metres before the finish don't arrive.
- **iRacing spins:** a stab of throttle that spins the car is called a power spin, not lift-off.
- **Rain:** one very slow dry lap no longer makes a wet track look dry, and a damp lap isn't compared with a soaked one.
- **Brakes:** the throttle lesson works with a brake pedal that never reads zero.
- **Voice:** an online voice that hangs no longer keeps the coach quiet on a PC without a Windows voice.
- **SimHub:** when SimHub starts after SimCoach, the two share the sim's data sooner.
- When a sim sends no lap clock, SimCoach says so instead of building a reference it can't use.

**Faster:**

- The race overlays use about a seventh less of the processor.

**Not tested:** checked with simulated drives, not in the games or on a real Windows PC.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

### What's new in 6.42

**New: free AI first**

- SimCoach now uses AI services with a free plan before any paid key: **Google Gemini**, **Groq** and **OpenRouter**. One
  free key is enough. Make it with the *Get a key* button in *Settings → Conversation (AI)*.
- Add more than one, and SimCoach moves on when one is busy or has used up its free requests for the day.
- **Paid keys still work:** OpenAI, DeepSeek and Claude answer when no free service can. To ask your paid provider first,
  untick *Use free AI first*, or pick a provider for each job under *Who does what*.
- **If you already have a Gemini key next to a paid one,** Gemini is now asked first. A Gemini or Groq key is only free while
  billing is off on that account.
- **Privacy:** free plans may keep and learn from what's sent, which is your questions and session data.
- With a Gemini or OpenRouter key, most crew banter uses SimCoach's built-in lines, so your questions don't run out. For more
  AI banter, pick a provider for *Crew banter* under *Who does what*.

**Better:**

- If a provider stops offering a model, SimCoach switches to another of theirs by itself.
- When a provider hangs, is busy, or sends a report or setup SimCoach can't use, the next one is asked. When the only one
  you have is busy, SimCoach says so at once instead of going quiet.
- *Test my keys* checks every key you've entered at once.

**Fixed:**

- Setup sheet: "Both fronts: -0.1" and "Both rears: +0.2", written without *psi*, changed all four tyres. Now they change
  only the two named.

**Not tested:** checked with a stand-in for these services, not with real keys.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

### What's new in 6.41

**Fixed: AI features with a DeepSeek key**

- DeepSeek set 24 July 2026 as the last day for the model SimCoach used by default, `deepseek-chat`. SimCoach now uses its
  replacement, `deepseek-flash`.
- **You don't need to do anything:** if your settings still have `deepseek-chat` or `deepseek-reasoner`, SimCoach switches
  you to the new model when it starts. OpenAI, Google Gemini and Claude keys aren't affected.
- DeepSeek's new model thinks before it answers unless told not to. SimCoach turns that off, so radio answers stay quick.

**Not tested:** checked with a stand-in for DeepSeek's service, not with a real DeepSeek key.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

### What's new in 6.40

**Faster:**

- **Starting:** the window is ready in about a third of the time it took (measured here: 4.2 seconds before, 1.3 now), and
  it no longer stutters while it loads.
- **Best laps list:** it reloads almost at once, and the starter lap table no longer holds up the window.

**New: race questions answered straight away, with no AI key**

- *"What position am I in?"*, *"how many laps left?"*, *"what lap am I on?"*, *"how much time is left?"*, *"is it going to
  rain?"* and *"do I have a penalty?"* are answered from the sim. If your sim doesn't give SimCoach the answer, it says so.
- *"How much fuel for 10 laps?"* and *"what was my lap time two laps ago?"* work too.

**New: three laps in the Mazda MX-5**

- The library now has a driven lap in Assetto Corsa's Mazda MX-5 Miata at Barcelona, the Red Bull Ring and Monza. Until
  now the MX-5 got a calculated starter lap there, more than 25 seconds quicker than these. The laps are from the
  same published dataset as the expert laps, but not from its quickest drivers, so expect to beat them.

**Bugs fixed after going through the whole app several times:**

- **Joining part way round a lap:** starting SimCoach just after a lap had begun could save a Turn 1 time that no lap can
  beat. That no longer happens, and a lap saved that way is put right when it's next loaded.
- **Formation laps** in sims that don't count them are no longer timed or criticised. A flashback over the line isn't taken
  for a restart, and leaving a race for practice starts a new session.
- **Fuel and pit calls:** no stop is called when the fuel reaches the flag, even with little to spare. On long tracks such as
  the Nürburgring 24h layout, the first fuel guess allows for the length of the lap, and you're told it's a guess.
- **Setup sheet:** rows with an old and a new value ("56 % → 55 %", "from 8 to 6 clicks"), sums ("20 x 2.9 L = 58 L") and
  decimal commas are read correctly. A number in the reason for a change is no longer taken as the change.
- **Orders understood the wrong way round:** "I don't want braking tones" now switches them off, and "don't turn off the
  braking tones" leaves them on.
- **Lap questions:** asking about the leader's lap, or your best time in one corner, no longer gets your own last or best lap.
- **Flags and rain:** no "green flag" while a yellow is still out. After light rain, "time for slicks" is said for certain only
  if you were told to fit wets.
- **Goals from your last session** survive a quick visit too short to judge them, and one isn't ticked off just because you
  imported a lap with different braking points.
- **Tyre heat:** after a pit stop, the old set's laps no longer count against the new one.
- **Why you spun:** someone who catches the slide quickly after too much throttle is no longer told they lifted off.
- **Laps cut short,** by a tow or a gap in the data, no longer count as a quick lap.
- **Car balance:** laps from before a setup change no longer count after it.
- **Library downloads** that arrive damaged are fetched again at the next check.
- **Rain:** laps on a wet track are no longer measured against your best dry lap, so SimCoach doesn't tell you to brake
  later or carry more speed in the rain. The braking beeps, which are timed for the dry, stop until it dries. Wet laps
  are left out of your goals and of the report's time lost by corner, and aren't shared to the library. The report no
  longer holds a wet lap against the dry target.
- **Safety cars and yellow flags:** corners driven under one are no longer used to tell you what to work on next, or for your
  goals. The tips to go faster and the braking beeps wait until it's green again.
- **LMP2 and LMP3 cars** listed by team name aren't treated as Hypercars, and steady rain in Assetto Corsa is no longer
  forecast to ease off.
- **Cars SimCoach can't place in a class** no longer get a GT3 lap time as their target.
- **Updates:** "Install update" works after "Not now" was pressed during the download.
- **AI replies:** symbols, links and emoji are taken out before they're read aloud, and a badly copied API key is named as the
  problem instead of the internet connection.

**Known limits:** tested with simulated data and simulated races, not in the games themselves.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

### What's new in 6.39

**The race overlays, redrawn** (simulated data on a drawn background):

![All three overlays on the race screen](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay.png)

| ![Pedals and telemetry overlay](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-pedals.png) | ![Radar overlay, a car alongside on the left and then on the right](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-radar.png) | ![Tyre overlay](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-tyres.png) |
|---|---|---|
| **Pedals and telemetry** | **Radar** | **Tyres** |

- **Pedals and telemetry:** smooth traces with a soft fill, larger numbers and cleaner panels. A new bar under the delta
  grows to the right in green while you're gaining and to the left in red while you're losing. The bracket beside each
  pedal gauge shows how much your reference lap uses at that point.
- **Three sizes:** right-click the pedals overlay for small, medium or large, as the radar and the tyres already had.

  ![The three overlays in small, medium and large](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-sizes.png)

- **Radar:** smooth rings and cars you can recognise as cars. The warning for a car alongside is now a red arc on the ring,
  on the side the car is on.
- **Tyres:** one tile for each tyre, coloured by temperature, with the pressure underneath in white.

**Bugs fixed after going through the whole app again:**

- **Fuel and pit calls:** laps behind the safety car and the formation lap no longer spoil the fuel and pace figures. No
  "box this lap" on the last lap, or when you're already in the pit lane. When energy runs out before fuel, the pit window
  goes by the energy. With rain on the way, the crew tells you to wait instead of stopping you in the dry.
- **Tyre pressures from the setup sheet:** a change for one tyre now goes to that tyre. "Drop the right front 0.3 psi" used to
  change both fronts, and a list of four pressures could end up as one. SimCoach only changes a pressure when the row is
  clear. A row with a condition ("if it overheats", "after 10 laps"), or one it can't place, is left as a note for you.
- **iRacing:** ticking another row on the sheet no longer sends the pressure or fuel request a second time.
- **Setup fuel:** "62 L (incl. 1.5 laps reserve)" now sets 62 litres.
- **Corners:** a slow first lap could merge several corners into one. SimCoach maps them again from your first proper lap,
  and repairs maps already saved that way.
- **Tyre and brake heat:** warnings now come in a race that follows a long practice.
- **rFactor 2 and Le Mans Ultimate:** your position on the lap is now updated between the game's own updates, so the BRAKE
  tone and your braking points land where you brake.
- **Spotter:** a car in the pit lane is no longer called as alongside.
- **Voice:** when the internet drops, the Windows voice takes over within seconds, and at once after that. One failed line no
  longer switches every line to it.
- **Talking to it:** "don't apply the setup", "I can't load the setup" and "no more coaching" now do what you meant. So do
  "is this the last lap?" and "how much fuel did I use last lap?".
- **AI answers:** when an account is out of credit, or a free limit is used up, SimCoach says which it is, and tries your
  other provider if you have one.
- **Sharing:** automatic sharing without an account waits longer each time the drop-off says it's busy. Laps from flat-out
  ovals are accepted.

**Known limits:** the overlays and fixes were tested with simulated data and simulated races, not in the games themselves.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.38

- **Share best laps without a GitHub account:** *Share selected*, *Share all new* and automatic sharing now work
  without signing in to anything. Getting laps from the library never needed an account. Signing in to GitHub is
  optional: your username then shows on the submission.
- **How it travels:** without an account a lap goes through ntfy.sh, a free drop-off service that deletes it after 12
  hours. Your name isn't sent; like any website, ntfy.sh sees your internet address. The library's check on GitHub picks
  the lap up, usually within the hour. A lap that doesn't arrive is sent again by itself.
- **Made-up laps kept out:** a lap sent without an account also has to have speeds and times that belong together, and
  can't be far quicker than any lap known at that circuit.
- **New pictures and a beginner section in the README:** every screen of the app, a close-up of each overlay with what it
  shows, and [Beginner mode](https://github.com/Jcedwar61/SimCoach#beginner-mode-new-to-sim-racing) in one place.
- **Known limits:** tested against stand-ins for GitHub and the drop-off, not yet with a real driver's lap. ntfy.sh takes 250
  messages a day from one internet address, and a lap needs about five.

**The race overlays** (simulated data on a drawn background):

| ![Pedals and telemetry overlay](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-pedals.png) | ![Radar overlay, a car alongside on the left and then on the right](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-radar.png) | ![Tyre overlay](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/docs/media/overlay-tyres.png) |
|---|---|---|
| **Pedals and telemetry** | **Radar**: the red arc means a car is alongside on that side | **Tyres** |

**The SimHub dashboard** (demo data):

| ![Coach screen](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/simhub/screenshots/coach.jpg) | ![Corners and laps screen](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/simhub/screenshots/corners.jpg) | ![Controls screen](https://raw.githubusercontent.com/Jcedwar61/SimCoach/main/simhub/screenshots/controls.jpg) |
|---|---|---|
| **Coach** | **Corners & laps** | **Controls** |

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.37

- **ABS and traction control on the pedal trace:** where ABS cuts in, the brake line turns amber; where traction
  control cuts in, the throttle line turns violet. ABS and TC lamps above the trace light up at the same moment.
- **Steering trace:** the last few seconds of your steering, with the wheel's angle, over your best lap's (dashed)
  when that lap is your own.
- **Proximity radar:** the cars within 20 metres, seen from above with your car pointing up. A car alongside turns
  red and lights up that side. A see-through overlay of its own.
- **Tyres:** each tyre's temperature and pressure, live, in another see-through overlay. Blue is cold, green is in the
  window, red is too hot, and where the sim shares them you see the left, middle and right of the tread. The colours
  use RaceRoom's own cold and hot marks there, and 60 and 105 °C in every other sim.
- **On the race screen, where you want them:** the Overlay button puts all three on the screen: pedals and telemetry,
  radar, tyres. Drag each one anywhere, right-click it to hide it (or to pick one of three sizes for the radar and the
  tyres), then lock them: clicks pass through to the game. Wheel buttons can show and hide the radar and the tyres too.
  If you had hidden the pedal gauges, the new parts start hidden too.
- **Only what your sim shares:** the overlay says so when a sim doesn't share something.

| Sim | ABS | Traction control | Steering | Radar | Tyres |
|---|---|---|---|---|---|
| Assetto Corsa | With Custom Shaders Patch | With Custom Shaders Patch | % | With Custom Shaders Patch or CrewChiefEx | Yes, with tread |
| ACC | Yes | Yes | % | Yes | Yes |
| AC EVO | Yes | Yes | Degrees | Yes | Yes |
| Le Mans Ultimate | Yes | Yes | Degrees | Yes | Yes, with tread |
| rFactor 2 | No | No | Degrees | Yes | Yes, with tread |
| RaceRoom | Yes | Yes | Degrees | Yes | Yes, with tread |
| Automobilista 2 | Yes | No | % | Yes | Yes |
| iRacing | Yes | No | Degrees | Part: cars alongside on their side, others as a bar ahead or behind | No |
| F1 25 | No | No | % | Yes | Yes |
| AC Rally | No | No | % | Rally stage | Yes |
| EA WRC, DiRT Rally 2.0 | No | No | % | Rally stage | No |

"No" means SimCoach has no confirmed source for it in that sim. Steering falls back to % when a sim doesn't give the
wheel's range. The overlays have been tested with simulated data, not yet in the games themselves.

- **Claude for plan subscribers:** Claude Max, Ultra and Team plans include monthly API credits. Settings now shows how to
  claim them when Claude is the AI provider. Anthropic doesn't let other apps sign in with a Claude plan, so SimCoach
  still needs an API key.
- **Shared laps are added by themselves again:** GitHub had switched off the trigger the library's check used. The check
  now runs twice an hour, so a lap you share is usually in within the hour. A passing GitHub error no longer gets a good
  lap turned down.

**Bugs fixed after going through the whole app:**

- **Fuel:** "Box this lap" now comes on the last lap your fuel or energy covers. It came one lap too late.
- **Track layouts:** iRacing and AC EVO layouts of the same circuit no longer share one saved lap. Laps you already have
  move to the layout they were driven on.
- **Race crew:** gaps are only compared for the same car, slow laps behind a safety car aren't taken for worn tyres, no
  stop is suggested on the last lap, a stop for wets doesn't mention fuel you don't need, and a race restarted on its
  first lap starts afresh. In sims that report the last lap late, such as iRacing, the engineer's best lap is right.
- **Drills:** a drill stays on its corner when the corners are mapped again or a lap is invalid.
- **Voice commands:** "don't work on turn two" no longer starts a drill, and questions about a good lap time, target tyre
  pressures or fuel per lap get the right answer. A one-word command isn't lost any more, and a quick tap of push-to-talk
  is ignored.
- **Settings:** quiet mode, braking tones, split times and the coach's personality are kept after a restart when you
  change them by voice or wheel button.
- **Wheel and microphone:** wheel buttons keep working after a short USB dropout, and if your microphone is
  unplugged or busy, the Windows default stands in until it works again.
- **Targets:** LMP2 and LMP3 cars at Le Mans aren't measured against a Hypercar's lap, nor F2 against Formula 1.
- **Overlays:** one placed against the left or top edge stays there, and a long tip no longer runs under the pedals.
- **Installer:** updating or uninstalling with an overlay open now saves your session first.
- **Also fixed:** a crash when your only saved lap here wasn't clean; the starter lap's time shown as your best in the
  report; F1 25 introducing itself twice when you join a session late; a rally restart just before the finish saved as a
  finished run; and the iRacing setup command saying it had applied changes it can't make.

- **Shared laps are added by themselves again:** GitHub switched off the trigger the library's check used on
  2 December. The check now runs twice an hour instead, so a lap you share is usually in the library within the hour.
- **Fixed:** the line under the buttons on the Reports tab is no longer cut off when the folder's path is long.

### What's new in 6.36

- **Expert reference laps:** six laps recorded in Assetto Corsa by quick human drivers are now in the library:
  the BMW Z4 GT3 and the Dallara F317 at Barcelona, the Red Bull Ring and Monza. They come from a published
  research dataset whose drivers include a professional esports driver and four experts who race online. It
  doesn't say who drove which lap, so SimCoach doesn't either. Drive one of those combinations and you're
  coached against that lap until you beat it.
- **What real drivers do here:** ask "what's the real life lap time here?" and SimCoach gives the quickest real
  lap it knows for your class at that circuit, with the driver, car and date, the quickest race lap, and how
  your best compares. It has 31 circuits from the World Endurance Championship, IMSA, the European and the Asian
  Le Mans Series (2021 to 2026), and Formula 1 pole laps at 45 circuit layouts from 1994 to 2026. It never
  compares your car with another class.
- **Drivers past and present:** "How fast was Michael Schumacher here?" gives a Formula 1 driver's best pole lap
  at the circuit.
- **Real corner speeds:** "How does a real driver take turn 4?" gives the slowest speed and braking distance of
  a real Formula 1 qualifying lap, for 25 circuits, and at Laguna Seca an expert's lap in a 1963 Corvette Grand
  Sport. In a different kind of car it tells you not to copy them.
- **Your pedals against real drivers:** "Compare my pedals with a real driver" times three moves on your clean
  laps and sets them against expert drivers in a real race car: throttle to brake, building brake pressure, and
  brake back to throttle. The figures are measured the same way for both, from recordings of two expert
  drivers in a 1963 race car published by Stanford University.
- **How steady the professionals are:** "How consistent am I?" now also tells you how much real professionals'
  laps vary over a stint: about half a percent in GT3. There are figures for GT3, GTE, LMP2 and the top
  prototype class. They come from thousands of real race stints, measured the way SimCoach measures yours.
- **In the report too:** the Coach Report has a "Real life at this track" table, the Starter laps table lists
  the real times, and the AI engineer is given them so it doesn't have to guess.
- **Your best is your best:** with somebody else's library lap loaded, SimCoach used to call its time "your
  best". It now says "the reference lap", and your best is only ever a clean lap you drove. Importing a lap file
  asks whether it's yours.
- **Know what it is:** real times are from real cars, tyres and weather, so they are a guide and never your
  target or reference lap. There are no real corner speeds for GT cars or prototypes. The Formula 1 telemetry is
  measured about four times a second, so its speeds and braking distances are approximate.
- **I'm new to this:** one question in Quick setup (or a tick in Settings > Coaching, or say "I'm new to this")
  switches the coach to everyday words, one tip at a time and praise for clean laps. No tenths, lap times or
  setup talk.
- **First-hour lessons:** in that mode, five short steps, each unlocked by doing the last: a clean lap, braking
  in a straight line, finishing your braking before you turn, squeezing the throttle on, and three laps within a
  second of each other. Say "what's my lesson", "skip the lesson" or "start the lessons again".
- **Wheel and pedal check:** a one-minute guided test in Quick setup and Settings, or say "check my pedals". It
  finds a pedal that never reaches 100 %, doesn't return to zero, jumps about or shares its signal with the
  other one, and a wheel that is off centre or reads the wrong way round, and says how to fix each.
- **"What does that mean?":** ask after any call and SimCoach explains the racing term in it in one sentence.
  "What does understeer mean?" works at any time. No internet or AI key needed.
- **Why you spun:** after a spin or crash the coach tells you the likely cause and what to do next time, for
  example "You lost the rear because you lifted off mid-corner." This is on for everyone; untick it in Settings,
  or ask "why did I spin?".
- **Where to start:** ask "where should I start?" for an easy car and track in your sim. In new-driver mode it
  also warns you, once, about a very hard first choice such as a Formula 1 car at the Nordschleife.
- **When to turn the aids down:** ask "can I turn the traction control down?". It says yes after five clean laps
  that are close together, one step at a time, and tells you to go back up if you then spin.
- **Force feedback check:** ask "is my force feedback OK?" after a minute of driving, and it tells you whether
  the wheel is set too strong and losing detail, too weak, or about right.
- **First race helper:** for your first three races in new-driver mode: what to aim for, how to get through turn
  one, and what each flag means the first time you see it. Ask for "first race tips" at any time.
- **Known limits:** all of this was tested on simulated driving and a simulated wheel, not on real hardware or
  in a game, so if the wheel check says something that doesn't fit, trust the wheel maker's own software. The
  force feedback check works only in Assetto Corsa, ACC, rFactor 2 and iRacing. SimCoach can read the traction
  control and ABS levels only in ACC; in other sims it goes by your laps alone. The lessons are for circuits,
  not rally stages, and the cause of a spin is a best guess from your inputs.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.35

- **Starter laps at more circuits:** the library now has track shapes for 172 circuits and layouts, on top of
  the 24 built in, so SimCoach can call braking points from your first lap at far more places. They download by
  themselves, in earlier versions too.
- **Every starter lap audited:** the start lines of Monaco, Sonoma, the Daytona road course and the Charlotte
  Roval were wrong and are fixed. Paul Ricard without the Mistral chicane, Watkins Glen with the Inner Loop and
  the present Yas Marina were missing and are added; F1 25 gets the present Albert Park and Barcelona.
- **The right version of a circuit:** where a circuit has several layouts of nearly the same length, SimCoach
  now uses the one made for your sim, or else the nearest in length. Tracks named as ovals no longer get a road
  course's starter lap.
- **Finds the start line anywhere:** if a sim starts its lap somewhere other than expected, SimCoach now looks
  round the whole lap for the place that fits, and drops the starter lap if none clearly does.
- **Known limits:** starter laps are calculated, not driven. Against 70 real lap times they are 1.9 % out on
  average, but most of the smaller circuits have no real time to check against, so treat their braking points as
  approximate until your first clean lap replaces them. The line-up was tested on simulated drivers, not in a
  game. Outside F1 25, the old and new Barcelona and Albert Park are too close in length to tell apart, so the
  older layout is used.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.34

- **iRacing spotter and pit requests:** "Car left", "Car right" and "Clear" now work in iRacing. Ticking a fuel or
  tyre pressure row on the setup sheet asks iRacing's pit crew for it at your next stop; nothing changes on the car
  until you pit. A pressure row also orders new tyres, and unticking clears that whole request, including anything
  you set in iRacing's own pit menu.
- **AC EVO gaps:** gaps to the cars ahead and behind in a race, so the crew's gap calls work there. Tyre wear and
  damage are still not available.
- **Tyre and brake heat by corner:** when a tyre or the brakes run hot lap after lap, the engineer says which
  corners it comes from and what you are doing there: "Front left is overheating. Most of it comes from turn 3:
  you're carrying a lot of steering on the throttle there." Brake temperatures are now read in Assetto Corsa, ACC,
  AC Rally, AC EVO, LMU, rFactor 2, AMS2, RaceRoom, F1 25 and DiRT Rally 2.0. Ask "how are the brakes?".
- **The race plan follows the race:** under a safety car or full-course yellow the Strategist tells you whether to
  stop, with what the stop costs when it is known ("a stop now costs about 12 seconds instead of 31"), and waits for
  the pit lane to open in iRacing, rFactor 2 and LMU. It says the new plan once when fuel use changes it, ties the
  stop you still owe to rain or damage, and plans on virtual energy when that runs out before fuel. Ask "what's the
  plan?".
- **Setup advice from your own laps:** after four clean laps SimCoach reads understeer, oversteer, wheelspin and
  lock-ups from your driving. A problem at several corners becomes one or two unticked rows on the setup sheet under
  "From your laps"; a problem at one corner becomes a driving tip instead. It speaks when you stop in the pits in
  practice or qualifying. Ask "how's the balance?".
- **You against a friend:** add a friend's exported lap on the References tab, say whose it is, and the Coach Report
  gets a "You vs" section: both times, both speed traces, and corner by corner where the gap is. Or say "compare me
  with" and the name. The name stays on your PC.
- **Rally stages:** from your second run of a stage, split calls against your best run ("Split 3, 4 tenths up"), the
  section that cost you most at the finish, and warnings learned from your own earlier runs ("Heavy braking in 150",
  "Care here, you came to a stop last time"). The games send no pace notes, so SimCoach cannot read those out.
- **Known limits:** none of this release has been run in a real game; it was tested on simulated data. The marks for
  hot tyres and brakes and for car balance are first settings and may speak too often or too rarely. Rally coaching
  in AC Rally is unconfirmed. Balance reading is weaker in iRacing and AC EVO, which send no wheel speeds.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.33

- **TC, ABS and rear wing levels:** "Set TC to 4", "Put the ABS on 3" and "Rear wing | 6" now set that level instead
  of being kept as a note; in Assetto Corsa the level goes onto the car. Changes in clicks ("TC up two", "Wing +2")
  work as before, and the tick's badge tells the two apart ("Wing set to 3", "Wing +3").
- **A bare number is your call:** a row that is only a number under a wing, TC or ABS heading ("Rear wing | 3") is
  read as a level; a line under the row says so, and one click on it switches the row to that many clicks.
- **More than one change in a row:** a setup sheet row can carry two changes: both ends ("Fronts +0.3 psi, rears
  -0.2 psi", "Front +1, rear -1"), both aids ("TC 4, ABS 3"), a second part named with its own amount ("Bias +0.5 %
  and ducts open one"), and the stops, start fuel and start tyre of a plan ("One stop, 62 litres, start on
  mediums"). A reason is still not a change.
- **Spoken setup calls:** a spoken medium or hard choice is applied; a plan corrected as it is said keeps the
  correction ("We planned two stops but I've changed my mind, we're doing one"); a rival's fuel, stops and tyres,
  tyres for a later stint, and TC or ABS advice for later in the race are no longer applied; "Lose two litres" takes
  fuel off instead of setting a two-litre tank. Many more ways of saying pressure, fuel, anti-roll bar and stop
  changes are understood, including "sway bar" and pounds.
- **Stops and tyres:** "Single stop on lap 18" and "that's our only stop" are one stop; rows that name two tyres
  ("Soft / Medium", "Softs. Mediums are the backup") pick the one you start on in far more cases.
- **Changes from the current value:** "Current - 1" and "Baseline - 1 click" take one off; several of these used to
  go the wrong way, and "Current - 3 litres" set the tank to 3 litres.
- **Known limits:** setup advice is free text, and wordings SimCoach has not met can still be misread, so check each
  tick's badge. A row marked "Unclear: level or clicks?" is not applied. A second change given as a condition ("then
  soften the rear bar if needed") is not applied. Setting a TC, ABS or wing level in Assetto Corsa is new and has
  not been tried on a real car yet.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.32

- **AC EVO race end:** a timed race now ends on the chequered flag and gets its finish call; a lap count the game
  fills in for a timed race can no longer end it early, and a race you left on lap one no longer decides the next one.
- **Setup sheet rows are read the way they are written:** a row changes the setting it names; the reason after an
  instruction ("... to reduce oversteer") never changes the direction, the amount, the setting or which end of the
  car; "No change" rows change nothing. Fuel rows cope with ranges, margins and fuel for a stop; pressure rows with
  hot targets, windows and readings; plus more ways of writing brake duct, pit-stop, differential, anti-roll bar and
  rake changes.
- **Tyre choice:** a row that describes the weather, keeps a second tyre ready, rules one out ("Softs won't last,
  mediums") or lists stints picks the tyre you start on; "Slicks (medium)" picks the medium.
- **Spoken setup calls:** a radio line with two instructions becomes two steps; reasons, predictions and remarks
  ("good traction out of the chicane") are no longer applied as changes.
- **Unticking a setup item:** puts back exactly what was there before, keeps what the other ticked items ask for, and
  in Assetto Corsa takes off only that item's change.
- **Smaller fixes:** the Assetto Corsa cars link no longer resets the spotter on a half-written read; no microphone
  logs one line instead of one a second; quiet mode survives saving settings; lap numbers in the analysis after 60
  laps.
- **Known limits:** the tyre row is free text, and rare wordings that name two tyres without a clear choice ("Soft /
  Medium", "Softs. Mediums are the backup") can pick the wrong one; check the tick's badge. Spoken soft/medium/hard
  choices are not applied. "Single stop on lap 18" without a stop count reads as no stop.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.31

- **Multi-class races:** when a quicker class closes in behind (a prototype behind your GT3, say), the Strategist says
  so once and tells you it isn't your race; a slower class ahead is called as traffic. Works in LMU, rFactor 2, AMS2,
  RaceRoom, iRacing and Assetto Corsa (with Custom Shaders Patch).
- **What a pit stop costs:** SimCoach times each race pit stop, pit lane included, tells you the result at the pit exit
  and remembers it for the track. When your pit window opens it tells you whether the gap behind makes the stop free.
  Ask "how long is a pit stop?" at any time.
- **AC EVO:** now has the spotter, race position, race length, flags, fuel tank size and engine temperatures. If "Car left"
  and "Car right" come out reversed, tick AC EVO under the spotter's swap setting. Gaps, tyre wear and damage are not
  available there yet.
- **Penalties in F1 25:** the Engineer calls each new time penalty with the running total, drive-through and stop-go
  penalties, and corner-cutting warnings.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.30

- **Assetto Corsa spotter and gaps without CrewChiefEx:** with Custom Shaders Patch, the app SimCoach already installs into
  Assetto Corsa now shares every car's position, so "Car left / Car right" and the gaps to the cars ahead and behind
  work with nothing else to set up. Restart Assetto Corsa once after updating so it loads the new version.
- **CrewChiefEx is still a fallback:** without Custom Shaders Patch, or if SimCoach's own app isn't running or can't be
  read, SimCoach uses CrewChiefEx when it is switched on, exactly as before.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.29

A bug-fix release: a review of the whole app found and fixed about 70 problems.

- **Setup sheet reads rows correctly:** brake-bias direction, pressure ranges such as "26.5-27.5 psi", hot-pressure targets, one-stop and
  no-refuel plans, "1-2 clicks" and "fuel for 22 laps" were being applied wrongly. In Assetto Corsa, a revert the game
  refuses now stays ticked.
- **Voice commands only fire when meant:** ordinary sentences and questions ("am I back on pace", "I keep missing the brake
  markers", "don't apply the setup yet") no longer unmute the coach, change the tones, switch coach or apply a setup.
- **Lap times and sessions:** a sim that updates its last-lap time late no longer has laps recorded one behind. A practice
  drill ends when the race starts. The AI session analysis reaches the report when you press Stop before it arrives.
- **Crew calls:** no "Box this lap" from an out-of-date fuel plan, no practice-style fuel warnings in a race the fuel finishes,
  tyre wear no longer reads fully worn on fresh tyres (LMU, rFactor 2, RaceRoom), RaceRoom rivals are named by car, and
  the 27 psi pressure advice is given for ACC only.
- **Sims:** iRacing counts the field correctly and ends the race when you take the flag, not the leader. AMS2 time left
  survives a pause and its tyre pressures are read in psi. LMU and rFactor 2 call a local yellow in your sector.
- **Your files are kept:** a settings, reference-lap or history file that is locked for a moment is no longer overwritten.
  Two tracks or cars whose names come out as the same file name each keep their own lap. A damaged history file no
  longer stops a session from starting, and failed library downloads are tried again.
- **App window:** "Not now" during an update download no longer starts the installer. The tones button keeps "every corner".
  Unmuting restores your talk level. Export and report-delete problems show a message.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.28

- **One-click SimHub dashboard:** Settings has an **Install SimHub dashboard** button. It finds SimHub, copies the
  plugin and dashboard in and offers to restart SimHub, so there's no PowerShell to run. It also offers newer versions
  after a SimCoach update, and keeps a backup of a dashboard you edited.
- **Scrolling Settings is safe:** the mouse wheel over a dropdown no longer changes its value.
- **Small windows:** the Show everything / Simple view button stays in view, and long help texts wrap instead of
  being cut off.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

### What's new in 6.27

- **Readable dropdown menus:** every dropdown in Settings is now wide enough for its longest option, including long
  headset and microphone names, and an open list is never narrower than its text.
- **Settings fits small windows:** the two columns stack when they don't fit side by side, instead of cutting off the
  left one. Hints sit under their fields, and each crew dropdown has its own row.

### What's new in 6.26

- **ElevenLabs voices removed:** the ElevenLabs voice option added in 6.25 is gone. If the coach or a crew member was
  set to an ElevenLabs voice, that role goes back to its default voice, and the saved ElevenLabs key is dropped the
  next time settings are saved.

### What's new in 6.24

- **Claude as an AI provider:** Settings now lists Anthropic (Claude) next to OpenAI, Google Gemini and DeepSeek.
  Paste an Anthropic API key and pick a model (Opus 5.5 by default; Sonnet and Haiku 5.5 are cheaper). It works with
  the same jobs, fallback and key encryption as the others.

### What's new in 6.23

- **Safer updates and downloads:** Install update now checks the new SimCoach-Setup.exe against the checksum
  GitHub publishes for the release before running it. The setup wizard installs a fixed, checksum-checked uv
  and SimCoach's Python packages from a lock file with checksums (`sim_coach.py.lock`), and the Kokoro voice
  model is checked against its published checksum too.
- **Your keys are encrypted:** AI keys and the GitHub sign-in are saved encrypted with Windows' own per-user
  encryption, so a copy of `config.json` is no use on another PC or account. Existing keys are encrypted the
  next time settings are saved.
- **Nothing lost to a crash or power cut:** settings, session history and reference laps are flushed to disk
  before they replace the old file. A file that can't be read is kept as `.corrupt-<time>` instead of being
  overwritten, so your keys, button bindings, history and best laps can always be recovered.
- **Shared library:** laps from drivers the repository doesn't know wait for the owner's approval before every
  SimCoach downloads them, and only lap data is ever written into the library.
- **Fixes:** push-to-talk no longer repeats the end of what you said at the start of the clip; one bad update can
  no longer freeze the window or the overlay; Stop and Start in quick succession can no longer run two telemetry
  readers at once (a possible crash); settings saved while a session starts no longer risk an error; today's
  goal stays on the right corner when the corners are re-mapped; a read error clears the delta and finishes a
  capture like a closed sim; F1 25 gets shift-point, rev-limiter, lock-up and wheelspin coaching (max RPM and
  wheel speeds are now read) and no longer starts a stray "F1 circuit" session before the track is known.

### What's new in 6.22

- **SimCoach on your SimHub screens:** a SimHub plugin and a four-screen **SimCoach dashboard** put the coaching
  on a wheel display, tablet, phone or overlay: delta with a gain/loss bar, the coach's last call, focus corners,
  today's goal, pace against the target, consistency, where the time went last lap, recent laps, goal progress
  and ON AIR / MUTED / TONES OFF lights. Touch buttons, or any button SimHub reads, repeat the last call, mute,
  switch braking tones, the overlay, the setup sheet or a capture, and hold-to-talk works too. Every value is a
  `SimCoach.*` property for your own dashboards and LED effects. Install with `simhub\install.ps1`; see
  [simhub/](simhub/). Nothing leaves your PC.

### What's new in 6.21

- **Closes cleanly:** quitting SimCoach no longer trips a wheel-button error ("video system not initialized")
  and briefly restarts the controller scan while it shuts down; the button reader now stops first.
- **One radio check at a time:** clicking *Test voice* repeatedly no longer queues the same radio check (and
  its tones) several times over.

### What's new in 6.20

- **Fixes the slow window in 6.19:** switching tabs, scrolling and resizing had become very slow (seconds per
  tab on some PCs) because of how 6.19 drew its new rounded controls. They're prepared once at start-up now, so
  the window responds at normal speed again, with the same new look.

### What's new in 6.19

- **A refined look:** the SimCoach window has been redesigned. Buttons, text boxes, drop-downs, cards,
  check boxes, sliders and scroll bars are now smooth and rounded; the tabs are clean labels with an
  underline on the one you're in; the top bar is calmer, with *Start coaching* standing out as the one main
  action; tables are roomier; and the Live tab lists your lap stats in a tidy column.
- **Welcome box:** the first-run quick setup opens in the middle of the window and takes the keyboard, so you
  can type your name straight away.
