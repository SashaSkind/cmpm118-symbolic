# backward chaining for first order logic (horn clauses), from scratch
# start from the question, find a rule that matches, prove its body. keeps a proof tree for the why
#
# terms: Var("X") for variables, tuples for everything else
#   ('visit', 'crypt')  = visit(crypt)
# kb syntax is prolog-ish:  head :- body1, body2.   or just   fact.
#
# run: python3 backchain.py "visit(idol_chamber)"

import itertools
import re
import sys
from pathlib import Path


class Var:
    def __init__(self, name):
        self.name = name

    def __repr__(self):
        return self.name


# --- parsing ---

TOKEN = re.compile(r"\s*([A-Za-z_][A-Za-z0-9_]*|:-|[(),.])")


def tokenize(text):
    text = re.sub(r"%.*", "", text)  # drop comments
    pos, out = 0, []
    while pos < len(text.rstrip()):
        m = TOKEN.match(text, pos)
        if not m:
            raise SyntaxError(f"cant read: {text[pos:pos + 20]!r}")
        out.append(m.group(1))
        pos = m.end()
    return out


def parse_term(tokens, i, names):
    name = tokens[i]
    if name[0].isupper() or name[0] == "_":
        if name == "_":  # each _ is a fresh variable
            name = f"_{len(names)}"
        return names.setdefault(name, Var(name)), i + 1
    if i + 1 < len(tokens) and tokens[i + 1] == "(":
        args, i = [], i + 2
        while True:
            arg, i = parse_term(tokens, i, names)
            args.append(arg)
            if tokens[i] == ")":
                return (name, *args), i + 1
            i += 1  # skip comma
    return name, i + 1  # plain atom


def parse_clauses(text):
    """returns list of (head, [body goals])"""
    text = re.sub(r"^:-.*$", "", text, flags=re.M)  # skip swipl directives like :- table
    tokens, i, clauses = tokenize(text), 0, []
    while i < len(tokens):
        names = {}  # variables are local to one clause
        head, i = parse_term(tokens, i, names)
        body = []
        if tokens[i] == ":-":
            i += 1
            while True:
                goal, i = parse_term(tokens, i, names)
                body.append(goal)
                if tokens[i] == ".":
                    break
                i += 1
        clauses.append((head, body))
        i += 1  # skip the dot
    return clauses


def parse_goals(text):
    return parse_clauses(f"q :- {text}.")[0][1]


# --- unification ---

def walk(t, s):
    while isinstance(t, Var) and t in s:
        t = s[t]
    return t


def occurs(v, t, s):
    t = walk(t, s)
    if t is v:
        return True
    return isinstance(t, tuple) and any(occurs(v, a, s) for a in t[1:])


def unify(a, b, s):
    """returns a new substitution or None"""
    a, b = walk(a, s), walk(b, s)
    if a is b or a == b and not isinstance(a, Var):
        return s
    if isinstance(a, Var):
        return None if occurs(a, b, s) else {**s, a: b}
    if isinstance(b, Var):
        return unify(b, a, s)
    if isinstance(a, tuple) and isinstance(b, tuple) and a[0] == b[0] and len(a) == len(b):
        for x, y in zip(a[1:], b[1:]):
            s = unify(x, y, s)
            if s is None:
                return None
        return s
    return None


def resolve(t, s):
    """plug the substitution into a term"""
    t = walk(t, s)
    if isinstance(t, tuple):
        return (t[0], *(resolve(a, s) for a in t[1:]))
    return t


def show(t):
    if isinstance(t, tuple):
        return f"{t[0]}({', '.join(show(a) for a in t[1:])})"
    return str(t)


# --- the actual backward chainer ---

fresh = itertools.count()


def rename(clause):
    # new variable names every time a rule is used (standardizing apart)
    head, body = clause
    new = {}

    def r(t):
        if isinstance(t, Var):
            return new.setdefault(t, Var(f"{t.name}_{next(fresh)}"))
        if isinstance(t, tuple):
            return (t[0], *(r(a) for a in t[1:]))
        return t

    return r(head), [r(g) for g in body]


def is_variant(a, b):
    # same goal up to variable names (visit(X) vs visit(Y))
    names = {}

    def same(x, y):
        if isinstance(x, Var) and isinstance(y, Var):
            return names.setdefault(x, y) is y
        if isinstance(x, tuple) and isinstance(y, tuple):
            return len(x) == len(y) and x[0] == y[0] and all(map(same, x[1:], y[1:]))
        return x == y

    return same(a, b)


class KB:
    def __init__(self, text):
        self.clauses = parse_clauses(text)
        self.steps = 0  # how many rule/fact tries, for the writeup

    def prove_all(self, goals, s, ancestors):
        """yield (substitution, proof trees) for a list of goals"""
        if not goals:
            yield s, []
            return
        first, rest = goals[0], goals[1:]
        for s1, tree in self.prove(first, s, ancestors):
            for s2, trees in self.prove_all(rest, s1, ancestors):
                yield s2, [tree] + trees

    def prove(self, goal, s, ancestors):
        goal_now = resolve(goal, s)
        # loop check: trying to prove something we're already in the middle of proving
        # (visit(a) needs visit(b) needs visit(a)...) would go forever, so give up on that branch
        if any(is_variant(goal_now, a) for a in ancestors):
            return
        for clause in self.clauses:
            head, body = rename(clause)
            s1 = unify(goal, head, s)
            if s1 is None:
                continue
            self.steps += 1
            for s2, trees in self.prove_all(body, s1, ancestors + [goal_now]):
                yield s2, (goal, trees)

    def ask(self, query):
        """all answers to a query like 'visit(X)': list of (bindings, proof)"""
        goals = parse_goals(query)
        qvars = {v.name: v for g in goals for v in variables(g)}
        seen, answers = set(), []
        for s, trees in self.prove_all(goals, {}, []):
            bindings = {n: show(resolve(v, s)) for n, v in qvars.items() if not n.startswith("_")}
            key = tuple(sorted(bindings.items()))
            if key not in seen:  # same answer can be proved many ways, keep the first
                seen.add(key)
                answers.append((bindings, [finish(t, s) for t in trees]))
        return answers

    def forward_chain(self):
        """every fact that follows, bottom up (like task 3's infer). used to check prove()"""
        known = {c[0] for c in self.clauses if not c[1]}
        rules = [c for c in self.clauses if c[1]]
        while True:
            new = set()
            for head, body in rules:
                for s in match_all(body, known, {}):
                    fact = resolve(head, s)
                    if fact not in known:
                        new.add(fact)
            if not new:
                return known
            known |= new


def variables(t):
    if isinstance(t, Var):
        yield t
    elif isinstance(t, tuple):
        for a in t[1:]:
            yield from variables(a)


def match_all(goals, facts, s):
    if not goals:
        yield s
        return
    for f in facts:
        s1 = unify(goals[0], f, s)
        if s1 is not None:
            yield from match_all(goals[1:], facts, s1)


def finish(tree, s):
    goal, children = tree
    return resolve(goal, s), [finish(c, s) for c in children]


def proof_lines(tree, indent=0, shown=None):
    # same subgoal shows up a lot (visit(hall_of_echoes)...), only expand it the first time
    shown = set() if shown is None else shown
    goal, children = tree
    if not children:
        tag = "  (fact)"
    elif goal in shown:
        tag, children = "  (proved above)", []
    else:
        tag = ""
        shown.add(goal)
    lines = ["  " * indent + show(goal) + tag]
    for c in children:
        lines += proof_lines(c, indent + 1, shown)
    return lines


def print_proof(tree):
    for line in proof_lines(tree):
        print("    " + line)


if __name__ == "__main__":
    kb = KB((Path(__file__).parent / "temple_kb.pl").read_text())
    query = sys.argv[1] if len(sys.argv) > 1 else "visit(idol_chamber)"
    answers = kb.ask(query)
    print(f"?- {query}.   {'true' if answers else 'false'}  ({kb.steps} rule tries)")
    for bindings, proof in answers[:5]:
        if bindings:
            print("  " + ", ".join(f"{k} = {v}" for k, v in bindings.items()))
        for tree in proof:
            print_proof(tree)
