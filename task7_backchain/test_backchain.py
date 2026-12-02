# tests for backchain.py, run: python3 test_backchain.py
# 1. unification by itself
# 2. backward chaining finds exactly what forward chaining finds
# 3. same answers as swipl on the same kb file
# 4. loops dont hang

import subprocess
from pathlib import Path

from backchain import KB, Var, parse_goals, resolve, show, unify

KB_FILE = Path(__file__).parent / "temple_kb.pl"
kb = KB(KB_FILE.read_text())
passed = 0


def check(name, ok, detail=""):
    global passed
    print(f"{'ok  ' if ok else 'FAIL'} {name}" + (f"   {detail}" if detail else ""))
    assert ok, name
    passed += 1


# --- 1. unification ---

X, Y = Var("X"), Var("Y")
s = unify(("p", X, "b"), ("p", "a", Y), {})
check("unify p(X, b) = p(a, Y)", s is not None and resolve(X, s) == "a" and resolve(Y, s) == "b")
check("unify p(a) != p(b)", unify(("p", "a"), ("p", "b"), {}) is None)
check("unify p(X, X) != p(a, b)", unify(("p", X, X), ("p", "a", "b"), {}) is None)
check("occurs check: X != f(X)", unify(X, ("f", X), {}) is None)
s = unify(("p", X), ("p", ("f", Y)), {})
check("unify into a nested term", show(resolve(X, s)) == "f(Y)")

# --- 2. backward vs forward chaining ---

everything = kb.forward_chain()
for query in ["visit(R)", "has(I)", "needs(A, B, I)", "connected(A, B, H)"]:
    goal = parse_goals(query)[0]
    forward = {show(f) for f in everything if f[0] == goal[0]}
    backward = {show(resolve(goal, s)) for s, _ in kb.prove_all([goal], {}, [])}
    check(f"{query}: backward == forward", backward == forward, f"{len(backward)} answers")

# --- 3. backward vs swipl ---

QUESTIONS = [
    "visit(idol_chamber)", "visit(waterfall_exit)", "has(sandbag)", "has(shield)",
    "idol_heist", "connected(boulder_run, idol_chamber, H)", "needs(chasm_ledge, sun_gate, whip)",
    "needs(hall_of_echoes, idol_chamber, torch)",
]
for q in QUESTIONS:
    mine = bool(kb.ask(q))
    out = subprocess.run(["swipl", "-q", "-g", f"({q} -> write(true) ; write(false))",
                          "-t", "halt", str(KB_FILE)], capture_output=True, text=True, timeout=60)
    theirs = out.stdout.strip() == "true"
    check(f"{q} = {mine} (swipl says {theirs})", mine == theirs)

# --- 4. loops ---

loopy = KB("""
edge(a, b). edge(b, c). edge(c, a). edge(c, d).
path(X, Y) :- edge(X, Y).
path(X, Y) :- edge(X, Z), path(Z, Y).
""")
ends = sorted(b["Y"] for b, _ in loopy.ask("path(a, Y)"))
check("cycle a->b->c->a terminates", ends == ["a", "b", "c", "d"], f"path(a, Y): {ends}")
check("unreachable is false, not a hang", loopy.ask("path(d, a)") == [])

print(f"\n{passed} checks passed")
