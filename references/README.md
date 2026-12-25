# SimCoach reference library

Reference laps shared by SimCoach drivers. The first time you drive a sim / track / car combination with no lap of
your own, SimCoach looks here for a lap with **exactly** that sim, track and car, downloads it and coaches you
against it, until you beat it and your own lap takes over. Turn it off in Settings ("Use reference laps from the
SimCoach library").

SimCoach also imports new laps from here automatically: at start-up, every 12 hours, and with **References →
Update from library**. A lap that's replaced here with a faster one is updated on every driver's PC. A driver's
own lap for a combination is never replaced.

## Adding a lap

1. Drive a clean, quick lap. SimCoach saves it as your reference, and a ready-to-share copy in
   `Documents\SimCoach Reports\Best laps`.
2. In SimCoach: **Best laps** tab, select the lap, **Share selected** (or **Share all new**). No account is needed.
   Signing in to GitHub is optional; your username then shows on the submission.
3. The lap is checked on GitHub, usually within the hour (the check runs twice an hour), and every SimCoach picks it up at its next library check
   once it's in. The owner's and collaborators' laps are committed straight in. Everyone else's are sent as a
   pull request that `.github/workflows/library-auto-add.yml` checks. A lap that passes every check goes in by
   itself (`LIBRARY_AUTO_APPROVE`, on by default). A lap that fails is refused with the reason. If the owner sets
   `LIBRARY_AUTO_APPROVE` to `false`, a passing lap instead waits (labelled `library-review`) until the owner adds
   the `library-approved` label. Regular contributors can always skip the wait by adding their GitHub login to the
   `LIBRARY_TRUSTED` repository variable (comma-separated).

## What gets in (checked by the app and again on GitHub)

* A complete, clean lap (no off-track moments) for the sim, track and car in the file name.
* Believable numbers: lap time 15 s to 30 min, speeds 0-500 km/h, a lap trace that matches the lap time.
* **Faster than the library's lap** for that sim, track and car, if it has one. So the library always holds the
  fastest shared lap.

Laps are written into the library as SimCoach's own lap data only: any other fields a file carries are dropped.
Pull requests that change anything outside the lap files are left for the owner.

Only share laps you drove yourself. A file holds the sim, track and car names and the lap trace (speed, pedals,
corner data): no driver name, settings or keys.

## Laps shared without an account

GitHub takes nothing from somebody who isn't signed in, so these laps travel through [ntfy.sh](https://ntfy.sh), a free
service that passes on short messages without an account and deletes them after 12 hours. The same twice-hourly check
collects them. On top of the checks above:

* The speeds and times have to describe one lap, and the lap can't be far quicker than any known at that circuit.
* At most 30 laps go in per run, and a lap that was taken out of the library isn't put back.
* Nobody is there to answer, so a lap that fails is left out without a note. SimCoach makes the same checks before
  sending and says why. If a lap hasn't arrived after 13 hours, SimCoach sends it again, up to three times in all.

ntfy.sh is run by somebody else, on a best-effort basis. If it's down, share again later or signed in to GitHub. The
owner can stop taking laps this way by setting the repository variable `LIBRARY_ANONYMOUS` to `false`.

## File rules (checked by `tools/references/check_library.py`)

- The file name is the reference's own name: `<sim>__<track>__<car>.json`, as SimCoach saves it.
- It must be a complete, clean lap (not provisional) for the sim / track / car in its name.
- Under 3 MB.

One file per combination: a quicker lap for the same combination replaces the file.

## Expert laps and real-life laps

The Assetto Corsa laps with a `credit` in them are from the published Assetto Corsa Gym dataset, not from a SimCoach
driver. "Expert lap" means one of its quickest drivers; the Mazda MX-5 laps are credited as "Driven lap", because none of
those drove that car. A quicker shared lap replaces them like any other. [real/](real/) holds what real racing drivers have done at the
real circuits. Sources and licences: [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md).
