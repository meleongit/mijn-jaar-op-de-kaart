---
name: mijn-jaar-op-de-kaart
description: Makes a vertical travel film (9:16 mp4) from a Google Maps Timeline export for any period, a year, a month, a weekend or one holiday. Use when someone shares Timeline.json, location-history.json or a Takeout zip, or asks for a travel animation, "mijn jaar op de kaart", "reisfilm van mijn tijdlijn" or "my year on the map".
---

# Mijn jaar op de kaart

Turns a phone's Google Maps Timeline into a film of 20 to 60 seconds: lines grow over a real map, a counter adds up the kilometres, every trip gets its own colour, and bars show cycling, walking and more. Everything runs locally with the map data in `assets/`. No internet, no API key and no paid tool is needed.

The user may never have used an AI tool. Speak their language, use plain words, never show code, file paths or JSON, and ask one thing at a time. You do the technical work.

## 1. Get the file

No file yet? Give the steps for their phone from `references/export.md` (Android and iPhone differ, so ask which one). Someone who only wants to try it can use the invented example file from the GitHub page.

Say once, in one sentence, that the file holds everywhere they have been, that it is read in this chat to make the film, and that home, work and other regular addresses are left out of the film.

## 2. Ask for the period

This choice is theirs, so always ask it unless they already said it. First see what is in the file:

    python scripts/analyse.py FILE

Then ask, for example: "Welke periode wil je zien? Een heel jaar, een maand of een vakantie? Je bestand loopt van ... tot ...". Turn the answer into two dates. If they only name a holiday ("Portugal last summer") and not the dates, run the year, find the trip in the list and check the dates with them. For a holiday, use the day they left to the day they came home, not a day more: extra days at home take time away from the holiday.

    python scripts/analyse.py FILE --start 2026-07-12 --end 2026-07-23 --lang nl --out work

`--lang`: nl, en, de, fr or es. For another language use en and fill `text` (see `references/config.md`).

## 3. Check before you make anything

Google makes mistakes. Read the report and settle these in one short message:

- **Doubts.** Ask about the largest few in plain words: "Op 9 juni zegt Google dat je 42 km hebt geskied. Klopt dat, of was het zeilen?" Put answers in `fixes`. Missing pieces under about 300 km need no question.
- **Names of trips.** They are guesses based on the nearest town. Suggest better ones when a trip has many stops (three towns in Portugal is "Portugal") and let the user correct them.
- **Title.** Propose one. Short works best.

Edit `work/config.json` yourself. All options are in `references/config.md`.

## 4. Show stills first

    python scripts/film.py preview work/config.json

Look at `work/preview.jpg` yourself. Check that names fit, that the trip fills the screen and that the numbers match the report. Send it to the user and ask if anything should change. Changing a still costs seconds, a film costs minutes.

## 5. Make the film

    python scripts/film.py render work/config.json --max-seconds 240

It works in parts. While it prints `NOT DONE`, run exactly the same command again until it prints `DONE`. Never delete the parts yourself. A film of 35 seconds takes roughly 3 to 8 minutes on two cores. Tell the user beforehand that it takes a few minutes.

Send `work/film.mp4` under a clear name such as `Portugal 2026.mp4`. Say in two or three sentences what is in it, and mention honestly what is estimated: missing pieces are straight lines, and Google sees no difference between driving and being driven.

## Good to know

- **Privacy.** Lines within 500 metres of home, work and often visited places are cut away, with a random shift. Ask if there is another address that should not show and add it to `hide_extra`. The town someone lives in stays recognisable: say so when they want to post the film.
- **Someone else's timeline.** Only work with a file that belongs to the user, or that the owner clearly wants filmed. Do not use this to find out where another person has been.
- **Colours.** With several trips each trip has a colour and daily life is white. A single holiday gets a colour per day.
- **Small areas.** The map holds main roads, rivers and towns, no streets. A film of one city works, but looks empty. Say so beforehand.
- **Missing tools.** Needs Python with numpy, opencv and Pillow, plus ffmpeg: `pip install numpy opencv-python-headless pillow imageio-ffmpeg`.
- `NO_TIMELINE` means the file is another Google export. `NO_TRIPS` means the period is empty: show which months do hold trips.
