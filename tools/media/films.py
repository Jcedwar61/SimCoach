"""The videos, scene by scene. Drives are given in metres (see story.py), app scenes in seconds of their take."""
import os
import subprocess

import story
from cut import CACHE, Take

L = story.L


def report_page(take="race", width=1500):
    """The Coach Report of a take as one tall picture."""
    out = os.path.join(CACHE, f"report_{take}.png")
    src = os.path.join(CACHE, "takes", take, "report.html")
    js = ("const{chromium}=require('playwright');(async()=>{const b=await chromium.launch(),p=await b.newPage({viewport:{width:%d,height:720},"
          "deviceScaleFactor:2});await p.goto('file://%s');await p.screenshot({path:'%s',fullPage:true});await b.close()})()" % (width // 2 + 210, src, out))
    subprocess.run(["node", "-e", js], check=True)
    return out


def preview():
    return [
        dict(kind="drive", take="race", **{"from": 2 * L + 905, "to": 2 * L + 1215}, cams=[(0, "chase")], overlays=False, sound=False, engine=1.5,
             title=("The coach in your ear\nwhile you race", "SimCoach listens to your driving and tells you where the time is.")),
        dict(kind="drive", take="race", **{"from": 0.3 * L + 1, "to": 0.3 * L + 2}, tail=14.6, cams=[(0, "nose"), (3.2, "cockpit")],
             labels=[(0.3, 99, "BEFORE YOU START", "It remembers your weakest corner")]),
        dict(kind="drive", take="race", **{"from": L + 60, "to": L + 470}, tail=4.9,
             labels=[(0.3, 7.6, "TURN 1", "Three tones. Brake on the last one."), (8.2, 99, "TURN 1", "Too early. It tells you what that cost.")]),
        dict(kind="drive", take="race", **{"from": 2 * L - 40, "to": 2 * L + 470}, tail=3.3,
             labels=[(0.3, 8.6, "NEXT LAP", "One thing to work on"), (9.1, 99, "TURN 1 AGAIN", "On the last tone this time")]),
        dict(kind="drive", take="race", **{"from": 2 * L + 1490, "to": 2 * L + 2010}, cams=[(0, "cockpit"), (1.6, "chase")], labels=[(0.3, 99, "SPOTTER", "Hear and see who's beside you")]),
        dict(kind="drive", take="race", **{"from": 2 * L + 5190, "to": 2 * L + 5250}, tail=7.6, labels=[(0.3, 99, "HOLD A WHEEL BUTTON", "Ask your crew anything")]),
        dict(kind="drive", take="race", **{"from": 4 * L + 130, "to": 4 * L + 555}, cams=[(0, "cockpit"), (5.4, "chase")],
             labels=[(0.3, 99, "TWO LAPS LATER", "Corner fixed")]),
        dict(kind="page", page=report_page(), secs=8.5, scroll=[(0, 0), (2.0, 0), (6.5, 1500)], labels=[(0.3, 99, "WHEN YOU STOP", "A written Coach Report")],
             say=[(0.8, "When you stop, you get it all in writing, with your goal for next time.")]),
        dict(kind="end", secs=5.0, capy=9999, say=[(0.5, "SimCoach. It's free, and it runs on Windows.")]),
    ]


def asked():
    """Three typed questions and the answers, without the waits between them."""
    near = [(0, 800, 640, 1.25)]
    return [dict(kind="app", take="tour", capy=90, at=(286.0, 293.9), zoom=[(0, 960, 540, 1), (0.4, 960, 540, 1), (1.8, 800, 640, 1.25)]),
            dict(kind="app", take="tour", capy=90, at=(298.0, 311.6), zoom=near,
                 labels=[(3.0, 99, "DRIVING?", "Longer answers wait for a straight")]), dict(kind="app", take="tour", capy=90, at=(314.4, 332.4), zoom=near)]


def tour():
    """Every part of the app window, told by a narrator. The crew is heard where it answers."""
    return [
        dict(kind="drive", take="race", **{"from": L + 2260, "to": L + 2560}, cams=[(0, "chase")], overlays=False, sound=False, engine=1.5,
             title=("A tour of SimCoach", "From the first click to the written report.")),
        dict(kind="app", take="tour", at=(1.5, 21.5), sound=False, capw=560, capx=-590, zoom=[(0, 960, 540, 1), (6.2, 960, 540, 1), (7.6, 1480, 480, 1.5), (17.2, 1480, 480, 1.5), (18.4, 960, 540, 1)],
             say=[(0.4, "Start your sim, then press Start coaching. SimCoach finds the car and the track by itself."),
                  (7.4, "Before a race you get a setup sheet. Tick a change, and SimCoach makes it in the sim for you.")]),
        dict(kind="drive", take="race", **{"from": L + 2850, "to": L + 3650}, sound=False,
             labels=[(0.3, 5.4, "TOP LEFT", "Time won or lost, and your pedals"), (5.8, 10.4, "BOTTOM LEFT", "Cars beside you"), (10.8, 99, "BOTTOM RIGHT", "Tyre heat and pressure")],
             say=[(0.4, "These overlays sit on top of the game. The dashed line is your best lap, so you can see where your feet did something different.")]),
        dict(kind="drive", take="race", **{"from": L + 60, "to": L + 470}, tail=4.9),
        dict(kind="app", take="tour", at=(280.2, 293.9), capy=90, zoom=[(0, 960, 540, 1), (5.2, 960, 540, 1), (6.6, 800, 640, 1.25)],
             labels=[(0.3, 5.4, "RADIO CHECK", "Ask anything, typed or spoken")]),
        *asked()[1:],
        dict(kind="app", take="tour", at=(335.0, 346.0), sound=False, say=[(1.4, "Laps and corners keeps every lap, and shows how much time each corner cost you.")]),
        dict(kind="app", take="tour", at=(350.0, 363.0), sound=False,
             say=[(1.4, "In settings you pick the voices, the wheel buttons, and an A.I. key if you want one. A free one will do.")]),
        dict(kind="app", take="tour", at=(396.4, 404.0), sound=False, say=[(1.2, "When you stop, it writes a report.")]),
        dict(kind="page", page=report_page(), secs=9.5, scroll=[(0, 0), (2.6, 0), (8.0, 2600)],
             say=[(0.4, "It has what you did well, what to practise, and your goal for next time.")]),
        dict(kind="end", secs=5.0),
    ]


def setup_sheet():
    return [dict(kind="app", take="tour", at=(1.8, 21.8), sound=False, capw=560, capx=-590, zoom=[(0, 960, 540, 1), (4.4, 960, 540, 1), (5.8, 1480, 480, 1.5), (16.9, 1480, 480, 1.5), (18.1, 960, 540, 1)],
                 say=[(0.3, "Press Start coaching before a race, and the setup sheet opens."), (6.2, "Each line is one change for this car and this track. Tick it, and SimCoach makes it in the sim."),
                      (14.0, "Tick it again to put it back.")])]


def radio_check():
    return asked()


FILMS = {"preview": preview, "tour": tour, "setup-sheet": setup_sheet, "radio-check": radio_check}
