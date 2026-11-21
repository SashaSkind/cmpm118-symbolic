# Task 4: Temple of the Jaguar

Indiana Jones style maze in prolog. Indy starts with his whip, picks up stuff in rooms and can only get past a hazard if he has the right item. the mission is to get to the idol with a sandbag to swap for it and then escape

<img src="temple_map.png" alt="temple map" width="420">

(made with [mermaid.live](https://mermaid.live), source in [temple_map.mmd](temple_map.mmd))

| hazard | what gets you past |
|---|---|
| snakes, spiders, darkness | torch |
| chasm | whip |
| sealed door | sun amulet |
| poison darts | shield (theres none) |

## KB
- 21 facts: passages, the slide, items, starting item, hazard counters
- 9 rules, main one is `route` which finds the shortest route first and can go back for items

## run it
```bash
brew install swi-prolog
swipl temple.pl
?- mission(Path).
?- once(route(entrance, idol_chamber, [whip], [], _, Path)).
?- blocked_by(hall_of_echoes, To, Hazard, Item).
?- unbeatable(Hazard).
```

same queries from python, checks they match swipl:
```bash
python3 -m venv .venv && .venv/bin/pip install janus-swi
.venv/bin/python compare.py
```
