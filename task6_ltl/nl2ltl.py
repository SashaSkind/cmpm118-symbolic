# can a small llm translate english rules into LTL?
# llm writes a formula -> spot checks it parses + is equivalent to my answer key
# parse error -> send it back to fix (same self-refine idea as logic-lm in task5)
#
# run: python3 nl2ltl.py --models gemma4:e4b llama3.1:8b
# needs: brew install spot, ollama running

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "task5_logic_lm"))
from logic_lm import ask  # same ollama call as task5

PROMPT = """Translate the English rule about Indiana Jones' route into one LTL formula.

Atomic propositions (true while Indy is there / holds it):
hall, snakes, crypt, idol, boulder, exit   - Indy is in the hall of echoes, snake pit, crypt, idol chamber, boulder run, waterfall exit
sandbag, whip                              - Indy is holding the sandbag / the whip

Operators: ! (not), & (and), | (or), -> (implies), X (next), F (eventually), G (always), U (until)

Example: "Indy is never in the crypt without his whip." -> Formula: G(crypt -> whip)

Now translate THIS rule (dont make up a different one):
"{rule}"

Reply with one line:  Formula: <your formula>"""

FIX = """Spot could not parse that formula:
{error}
Answer with only the corrected formula on one line after "Formula:"."""

# english rule -> acceptable answers (some rules are a bit ambiguous so >1)
RULES = [
    ("Indy eventually reaches the idol chamber.", ["F idol"]),
    ("Indy never enters the snake pit.", ["G !snakes"]),
    ("Indy does not enter the idol chamber until he has the sandbag.", ["!idol U sandbag"]),
    ("Once Indy has the sandbag, he keeps it forever.", ["G(sandbag -> G sandbag)"]),
    ("Indy never goes from the hall straight into the idol chamber.", ["G(hall -> X !idol)"]),
    ("After Indy reaches the boulder run, he is never in the idol chamber again.",
     ["G(boulder -> G !idol)", "G(boulder -> X G !idol)"]),
    ("Indy visits the crypt before he ever enters the snake pit.", ["!snakes U crypt"]),
    ("Indy reaches the idol chamber holding the sandbag, and later reaches the exit.",
     ["F(idol & sandbag & F exit)", "F(idol & sandbag & X F exit)"]),
    ("Indy always carries his whip.", ["G whip"]),
    ("If Indy ever enters the snake pit, he must eventually reach the exit.",
     ["F snakes -> F exit", "G(snakes -> F exit)"]),
]


def spot_parse(formula):
    out = subprocess.run(["ltlfilt", "-f", formula], capture_output=True, text=True)
    return out.returncode == 0, out.stderr.strip()


def spot_equivalent(formula, gold):
    out = subprocess.run(["ltlfilt", "-f", formula, "--equivalent-to", gold],
                         capture_output=True, text=True)
    return bool(out.stdout.strip())


def get_formula(reply):
    m = re.search(r"Formula:\s*`*([^`\n]+)", reply)
    line = m.group(1) if m else reply.strip().splitlines()[-1] if reply.strip() else ""
    return line.strip().strip("`$").strip()


def translate(model, rule, max_fix=2):
    messages = [{"role": "user", "content": PROMPT.format(rule=rule)}]
    for fixes in range(max_fix + 1):
        reply = ask(model, messages)
        formula = get_formula(reply)
        ok, error = spot_parse(formula)
        if ok:
            return formula, fixes, None
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": FIX.format(error=error)}]
    return formula, fixes, error


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["gemma4:e4b"])
    args = ap.parse_args()
    results = {}
    for model in args.models:
        print(f"\n{model}")
        rows = []
        for rule, golds in RULES:
            formula, fixes, error = translate(model, rule)
            right = error is None and any(spot_equivalent(formula, g) for g in golds)
            rows.append({"rule": rule, "gold": golds, "llm": formula,
                         "fixes": fixes, "parse_error": error, "right": right})
            tag = "ok " if right else ("err" if error else "X  ")
            print(f"  {tag} {formula:35}  <- {rule}")
        score = sum(r["right"] for r in rows)
        print(f"  {score}/{len(rows)} equivalent to the answer key")
        results[model] = rows
    out = Path(__file__).parent / "nl2ltl_results.json"
    out.write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    main()
