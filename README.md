# SimCoach: a live voice coach and race crew for sim racing (Windows 10/11)

**Drive. Hear where the time is. Fix one corner at a time. Come back quicker next session.**

**Free to use, and it works with free AI:** Google Gemini, Groq or OpenRouter. [How to turn it on](#free-ai)

[![SimCoach coaching a lap of Spa: its pedals, radar and tyre overlays on the race, and the coach saying what Turn 1 cost](docs/media/preview.webp)](simcoach_preview.mp4)

**[▶️ Watch the preview with sound (90 seconds)](simcoach_preview.mp4)**: it's a voice coach, so turn it up.

SimCoach listens to your sim's telemetry and coaches you over the radio as you drive: braking tones before the
corners that matter, a diagnosis as you exit them, one thing to work on after each lap, and a written report
when you stop. Then it carries your weakest corner into the next session as a goal and tells you when you've
fixed it.

## Why SimCoach

- **Keep your hands on the wheel:** the coach speaks its calls over the radio, and you talk back by holding a wheel button (F8 works too). Tyre temperatures, fuel and gap callouts arrive while you drive. The crew can play through a VR headset: pick it under Settings → Voice & audio.
- **Free to use, no subscription:** SimCoach is a free, noncommercial project (see [LICENSE](LICENSE)). Its coaching runs on your PC. Its AI answers and written analysis work with a free Google Gemini, Groq or OpenRouter key. OpenAI, DeepSeek and Anthropic (Claude) keys work too, and you pay the provider for what you use.
- **Works offline where it can:** speech recognition runs on your PC. AI answers and the online voice engine need internet access.

## Free AI

Ask your crew anything, and get a written analysis and practice plan after each session, without paying for AI.

1. In SimCoach, open **Settings** and find **Conversation (AI)**.
2. Next to **Gemini**, **Groq** or **OpenRouter**, click **Get a key**. Make the key on their website. One is enough.
3. Paste it into the box, click **Test my keys**, then **Save settings**.

![The Conversation (AI) settings: three free services, Gemini, Groq and OpenRouter, above the optional paid ones](docs/media/free-ai.png)

- **Free first:** SimCoach asks free services before any paid key. With more than one, it moves on when one is busy or has used
  up its free requests for the day.
- **Paid keys are optional:** OpenAI, DeepSeek and Anthropic (Claude) keys work too, and you pay the provider for what you use.
- **Good to know:** free plans limit how much you can ask, and may keep and learn from your questions and session data. A Gemini
  or Groq key is only free while billing is off on that account.
- **No key at all?** Coaching, the spotter and the basic engineer questions still work.
- **Not tested yet with real keys:** it was checked with a stand-in for these services. If a key doesn't work, please open an issue.

## Built for Drivers

* **Coaching from Lap One:** Includes a 1-minute pedal and wheel check, a plain-English Beginner Mode with 5 progressive first-hour lessons, and starter laps across 196 circuits and layouts—so you get real-time feedback right out of the box.
* **Smart Race Etiquette:** Knows the difference between a flying lap and a wet track, safety car, or formation lap. It never holds ruined laps against your goals, ignores cars in the pit lane on the spotter, and cuts banter instantly when a flag or pit call matters.
* **Local & Crash-Safe:** Coaching runs on your PC, and your telemetry stays there unless you add an AI key or share a lap. Your API keys are encrypted with Windows per-user security, updates are SHA-256 verified, and your lap history and button bindings are protected with atomic, crash-safe file writes.
* **No Account or AI Key Required:** Ask core race engineer questions (fuel, laps left, position, weather, penalties) completely offline with zero AI setup—or add a free Gemini, Groq, or OpenRouter key for open questions. Paid OpenAI, Claude, and DeepSeek keys work too.
* **Transparent Development:** The documentation says what each sim does and doesn't share, and releases come with honest "Known limits" notes so you always know what has and hasn't been tested.

## Download

- **[Download SimCoach-Setup.exe (Windows Installer, v6.45)](SimCoach-Setup.exe)**: free, no admin rights needed
- **[Latest release & full ZIP](../../releases/latest)**
- **[▶️ Watch the preview video (90 seconds, with sound)](simcoach_preview.mp4)**

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**

![The five quick-setup steps: your name, how much sim racing you've done, where you hear the coach, the wheel and pedal check, and the talk button](docs/media/quick-setup.png)

## See it in action

The videos have sound. The coach and crew you hear are SimCoach coaching live: its voices, tones and overlays, recorded as
it follows a simulated drive at Spa, with its offline Kokoro voices. The road, cars and engine sound are made to match that
drive, so it isn't footage of a game. The [tour](docs/media/tour.mp4) (two and a half minutes) goes from the first click to
the written report. The app-window pictures are from SimCoach 6.45, the videos from 6.44.

| | |
|---|---|
| ![Race setup sheet open over the Live tab, with four of its changes ticked](docs/media/setup-sheet.png) | ![Radio check: typed questions and the coach's answers](docs/media/radio-check.png) |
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
- **Voices:** Microsoft and Google voices online, or Kokoro, which runs on your PC. The voice you choose
  is the only one you hear. Without internet the online ones are quiet, and Kokoro keeps talking.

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

This is the newest version. Every earlier one is in the [changelog](CHANGELOG.md).

### What's new in 6.45

**Fixed:**

- **The voice you choose is the only one you hear.** When the online voice was slow or away, SimCoach used to switch to the
  Windows voice, in whatever language Windows had (Italian, for example), or to another online voice. It never switches now.
- **Lines Microsoft's service drops:** SimCoach asks again, up to five times, in the same voice. If there's still no answer, the
  line isn't spoken.
- **English-only voices:** William (Australian) is gone, as Microsoft now uses a multilingual voice for him. If you had him,
  you get the default voice for that role: Connor (Irish) for the spotter. Any other voice in the settings that isn't English-only
  is replaced the same way.

**Good to know:** with no internet, the Microsoft and Google voices are quiet until it's back. Kokoro voices run on your PC, so
they keep talking. The first time you pick one, it's quiet until its download finishes.

**Changed:** the strategist's voice on a new install is Christopher, as Andrew often didn't answer when checked. If you have Andrew,
he stays.

**Not tested:** checked against Microsoft's live voice service and with simulated drives, not in the games or on a real Windows PC.

Support the project (for free!): If you find this update useful, please leave a ⭐ Star on GitHub or a quick review on OverTake.gg. Early ratings make a huge difference in helping other drivers discover SimCoach!

**[Support SimCoach on Patreon](https://www.patreon.com/cw/SimCoachAI)** · **[My mods on OverTake.gg](https://www.overtake.gg/downloads/authors/jcedwar61.4479010/)**
