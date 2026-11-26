# logic-lm reimplementation (pan et al. 2023) on my task4 temple
# 1. llm translates story + statement -> prolog facts + query  (problem formulator)
# 2. swipl runs it with engine.pl                               (symbolic reasoner)
# 3. if swipl errors, send the error back to the llm to fix it  (self-refiner)
# 4. still broken -> fall back to the chain of thought answer   (backup, like the paper)
# baselines: llm answers directly / llm thinks step by step
#
# run: python3 logic_lm.py --models llama3.1:8b gemma4:e4b
# needs ollama running + swipl installed, no pip stuff

import argparse
import json
import re
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
ENGINE = HERE / "engine.pl"
GOLD_FACTS = HERE / "gold_facts.pl"
OLLAMA = "http://localhost:11434/api/chat"
FACT_TYPES = ["passage/3", "slide/2", "item_in/2", "starts_with/1", "counters/2"]


def prompt(name, **fill):
    text = (HERE / "prompts" / f"{name}.txt").read_text()
    for key, value in fill.items():
        text = text.replace(f"[[{key.upper()}]]", value)
    return text


def ask(model, messages):
    # think=false: gemma4 is a "thinking" model and burned the whole reply on hidden thoughts
    # num_predict caps the reply, small models sometimes ramble forever
    body = json.dumps({"model": model, "messages": messages, "stream": False, "think": False,
                       "options": {"temperature": 0, "num_predict": 2048}}).encode()
    req = urllib.request.Request(OLLAMA, body, {"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=300) as resp:
            return json.load(resp)["message"]["content"]
    except TimeoutError:
        return ""  # counts as no answer


def get_program(reply):
    # grab the ```prolog block, if theres none just use the whole reply
    m = re.search(r"```(?:prolog)?\s*\n(.*?)```", reply, re.S)
    return (m.group(1) if m else reply).strip() + "\n"


def swipl(goal, program, timeout=60):
    """load engine + program, run goal. returns (stdout, errors or None)"""
    with tempfile.TemporaryDirectory() as tmp:
        prog = Path(tmp) / "program.pl"
        prog.write_text(program)
        try:
            out = subprocess.run(
                ["swipl", "-q", "-g", f"consult('{ENGINE}'), consult('{prog}'), {goal}",
                 "-t", "halt"],
                capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return "", "timeout (the search took too long)"
        errors = [line.replace("[Thread main] ", "").replace(str(prog), "program.pl")
                  for line in out.stderr.splitlines()
                  if line.startswith("ERROR") and "-g consult(" not in line]
        return out.stdout.strip(), ("\n".join(errors) or None)


def run_query(program):
    # catch errors inside the query so swipl prints a normal error message
    out, err = swipl("catch((query -> write(true) ; write(false)), E, "
                     "(print_message(error, E), fail))", program)
    if err:
        return None, err
    return out == "true", None


def facts_of(program):
    # every fact the program states, passages sorted so direction doesnt matter
    goal = ("forall((member(F/N, [passage/3, slide/2, item_in/2, starts_with/1, counters/2]),"
            " functor(H, F, N), clause(H, true)),"
            " ((H = passage(A, B, Z), A @> B -> writeq(passage(B, A, Z)) ; writeq(H)), nl))")
    out, _ = swipl(goal, program)
    return set(out.splitlines())


GOLD = facts_of(GOLD_FACTS.read_text())


def parse_true_false(reply):
    found = re.findall(r"\b(true|false)\b", reply, re.I)
    return found[-1].lower() == "true" if found else None


def logic_lm(model, story, statement, max_refine):
    messages = [{"role": "user", "content": prompt("formulate", story=story, statement=statement)}]
    attempts = []
    for round_no in range(max_refine + 1):
        reply = ask(model, messages)
        program = get_program(reply)
        answer, error = run_query(program)
        attempts.append({"program": program, "answer": answer, "error": error})
        if error is None:
            break
        messages += [{"role": "assistant", "content": reply},
                     {"role": "user", "content": prompt("refine", error=error)}]
    return attempts


def run_model(model, data, max_refine):
    story = data["story"]
    rows = []
    for p in data["problems"]:
        t0 = time.time()
        direct_reply = ask(model, [{"role": "user", "content": prompt(
            "direct", story=story, statement=p["statement"])}])
        cot_reply = ask(model, [{"role": "user", "content": prompt(
            "cot", story=story, statement=p["statement"])}])
        attempts = logic_lm(model, story, p["statement"], max_refine)
        final = attempts[-1]
        llm_facts = facts_of(final["program"])
        row = {
            "id": p["id"], "statement": p["statement"], "label": p["label"],
            "direct": parse_true_false(direct_reply),
            "cot": parse_true_false(cot_reply), "cot_reply": cot_reply,
            "first_try": attempts[0]["answer"], "logic_lm": final["answer"],
            "refine_rounds": len(attempts) - 1, "attempts": attempts,
            "facts_right": len(llm_facts & GOLD), "facts_wrong": sorted(llm_facts - GOLD),
            "facts_missing": sorted(GOLD - llm_facts),
        }
        rows.append(row)
        mark = lambda a: "ok " if a == p["label"] else ("err" if a is None else "X  ")
        print(f"  #{p['id']:>2}  direct {mark(row['direct'])}  cot {mark(row['cot'])}  "
              f"logic-lm {mark(row['logic_lm'])} (fixes: {row['refine_rounds']}, "
              f"facts {row['facts_right']}/{len(GOLD)})  {time.time() - t0:.0f}s")
    return rows


def summary(model, rows):
    n = len(rows)
    acc = lambda key, backup=False: sum(
        (r[key] if r[key] is not None or not backup else r["cot"]) == r["label"]
        for r in rows) / n
    ran_first = sum(r["first_try"] is not None for r in rows)
    ran_final = sum(r["logic_lm"] is not None for r in rows)
    ran_right = sum(r["logic_lm"] == r["label"] for r in rows if r["logic_lm"] is not None)
    return {
        "model": model,
        "direct": acc("direct"), "cot": acc("cot"),
        "logic_lm_no_refine": acc("first_try", backup=True),
        "logic_lm": acc("logic_lm", backup=True),
        "runs_first_try": ran_first / n, "runs_after_refine": ran_final / n,
        "accuracy_when_runs": ran_right / ran_final if ran_final else 0,
        "facts_right": sum(r["facts_right"] for r in rows) / (n * len(GOLD)),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--models", nargs="+", default=["llama3.1:8b"])
    ap.add_argument("--max-refine", type=int, default=3)
    args = ap.parse_args()

    data = json.loads((HERE / "problems.json").read_text())
    (HERE / "results").mkdir(exist_ok=True)
    table = []
    for model in args.models:
        print(f"\n{model}")
        rows = run_model(model, data, args.max_refine)
        s = summary(model, rows)
        table.append(s)
        out = HERE / "results" / f"{model.replace(':', '_')}.json"
        out.write_text(json.dumps({"summary": s, "rows": rows}, indent=2))

    pct = lambda x: f"{100 * x:.0f}%"
    print("\n| model | direct | CoT | Logic-LM (no refine) | Logic-LM | runs 1st try | runs after refine | acc when runs | facts right |")
    print("|---|---|---|---|---|---|---|---|---|")
    for s in table:
        print(f"| {s['model']} | {pct(s['direct'])} | {pct(s['cot'])} | {pct(s['logic_lm_no_refine'])} | "
              f"{pct(s['logic_lm'])} | {pct(s['runs_first_try'])} | {pct(s['runs_after_refine'])} | "
              f"{pct(s['accuracy_when_runs'])} | {pct(s['facts_right'])} |")


if __name__ == "__main__":
    main()
