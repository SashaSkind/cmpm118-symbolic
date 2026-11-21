# runs same queries in swipl and in python (janus), checks they match
# run: .venv/bin/python compare.py

import json
import subprocess
from pathlib import Path

import janus_swi as janus

KB = Path(__file__).with_name("temple.pl")

# (what it asks, query, vars to print)
QUERIES = [
    ("Full mission: get the idol with the sandbag, then escape",
     "mission(Path)", ["Path"]),
    ("Shortest way to the idol, ignoring the sandbag",
     "once(route(entrance, idol_chamber, [whip], [], _, Path))", ["Path"]),
    ("Can Indy reach the idol without his whip?",
     "route(entrance, idol_chamber, [], [], _, _)", []),
    ("Where is the sandbag?",
     "item_in(Room, sandbag)", ["Room"]),
    ("Which passages out of the hall are dangerous, and what is needed?",
     "blocked_by(hall_of_echoes, To, Hazard, Item)", ["To", "Hazard", "Item"]),
    ("Which hazards can never be beaten?",
     "unbeatable(Hazard)", ["Hazard"]),
    ("Rooms reachable in one safe step from the hall with only a torch",
     "step(hall_of_echoes-[torch], Room-_)", ["Room"]),
]


def answer_dict(goal, variables):
    # collect all answers as dicts
    pairs = ", ".join(f"'{v}':{v}" for v in variables)
    return f"findall(_{{{pairs}}}, ({goal}), Answers)"


def run_swipl(goal, variables):
    # swipl prints json, easiest to compare
    program = (f"{answer_dict(goal, variables)}, "
               "json_write_dict(current_output, Answers, [width(0)])")
    out = subprocess.run(
        ["swipl", "-q", "-g", "use_module(library(http/json))",
         "-g", program, "-t", "halt", str(KB)],
        capture_output=True, text=True, check=True, timeout=120,
    ).stdout
    return json.loads(out)


def run_janus(goal, variables):
    return [{v: answer[v] for v in variables}
            for answer in janus.query(goal)]


def show(value):
    # route as a -> b -> c
    return " -> ".join(value) if isinstance(value, list) else value


def main():
    janus.consult(str(KB))
    all_match = True
    for description, goal, variables in QUERIES:
        cli = run_swipl(goal, variables)
        py = run_janus(goal, variables)
        match = cli == py
        all_match &= match
        print(f"{'SAME' if match else 'DIFFERENT'}  {description}")
        print(f"      ?- {goal}.")
        if not variables:
            print(f"      {'true' if py else 'false'}")
        for answer in py:
            print("      " + ", ".join(f"{k} = {show(v)}" for k, v in answer.items()))
        if not match:
            print(f"      swipl gave: {cli}")
        print()
    print("All queries match." if all_match else "Some queries differ!")


if __name__ == "__main__":
    main()
