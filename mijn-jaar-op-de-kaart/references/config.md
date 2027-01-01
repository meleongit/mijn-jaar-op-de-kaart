# work/config.json

`analyse.py` writes it, you edit it, `film.py` reads it. After a change the film is made again from the start.

| Key | Meaning |
|---|---|
| `start`, `end` | first and last day, `YYYY-MM-DD`. After changing these, run `analyse.py` again instead of editing |
| `title` | large text at the start, such as `2026` or `Portugal`. Empty gives a standard title |
| `subtitle` | line below it. Empty gives the dates |
| `closing` | line below the total at the end. Empty gives "kilometer" and the dates |
| `duration` | total length in seconds, or `null` for a fitting length. 25 to 60 works well |
| `color_by` | `auto`, `trip`, `day`, `week` or `month` |
| `bars` | up to five of `bike walk ski boat car rail fly other`, shown during the film. The end shows all |
| `trips` | list of `name`, `start`, `end`. Rename, remove, add, or set `"skip": true`. An empty name shows no text |
| `fixes` | corrections, see below |
| `min_view_km` | how far the camera may zoom in. 30 is standard, 10 for a holiday on foot |
| `hide_radius_m` | distance around private addresses in which lines are cut away. Keep 500 unless the user asks |
| `hide_extra` | more places to hide, `[[lat, lon], ...]` |
| `music` | `true` or `false`. The music is made by the script, so there are no rights on it |
| `text` | replaces words on screen, such as `{"walk": "Wandelen"}`. For another language give all keys of `TEXT` in `film.py`, months included |

## fixes

Use the `id` from the report:

    "fixes": [
      {"start": 1700000001, "type": "SAILING"},
      {"start": 1700000002, "type": "WALKING", "km": 4.2},
      {"start": 1700000003, "exclude": true}
    ]

Types: `WALKING CYCLING SKIING SAILING IN_FERRY IN_PASSENGER_VEHICLE IN_TRAIN IN_BUS FLYING UNKNOWN_ACTIVITY_TYPE`.
