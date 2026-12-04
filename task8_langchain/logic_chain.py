# task 8: logic-lm (task5) rebuilt in langchain, on top of my task7 backward chainer
#
# statement
#   -> retriever pulls the most relevant kb facts/rules (RAG, ollama embeddings)
#   -> llm turns the statement into a query (+ optional "assume" facts for what-ifs)
#   -> backchain.py proves it over the whole kb
#   -> True/False + proof trace   (false -> which part couldnt be proved)
# bad names / bad syntax -> error goes back into the prompt, try again (self-refine)
#
# run:  .venv/bin/python logic_chain.py "Indy can reach the idol chamber."
#       .venv/bin/python logic_chain.py --eval --models gemma4:e4b llama3.1:8b

import argparse
import difflib
import json
import re
import subprocess
import sys
import tempfile
from operator import itemgetter
from pathlib import Path

from langchain_core.documents import Document
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda, RunnablePassthrough
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "task7_backchain"))
import backchain as bc  # noqa: E402

KB_FILE = HERE.parent / "task7_backchain" / "temple_kb.pl"
KB_TEXT = KB_FILE.read_text()

# --- turning the kb into documents for retrieval ---
# embeddings work way better on english than on prolog, so every clause gets a sentence too

SAY = {
    "passage": lambda a, b, h: f"passage between {a} and {b}, hazard: {h}",
    "slide": lambda a, b: f"one-way slide from {a} down to {b}",
    "item_in": lambda r, i: f"the {i} lies in the {r}",
    "starts_with": lambda i: f"Indy starts with the {i}",
    "counters": lambda h, i: f"the {i} gets you past {h}",
}
RULE_SAY = {
    "connected": "rooms are connected by passages both ways, slides only one way",
    "visit": "Indy can visit a room if a connected room is visitable and he has the item for the hazard",
    "has": "Indy has an item if he started with it or it lies in a room he can visit",
    "needs": "a passage needs the item that counters its hazard",
    "idol_heist": "the heist works if he can reach the idol chamber and the exit and has the sandbag",
}

SCHEMA = """passage(RoomA, RoomB, Hazard)   two-way passage, Hazard is none if safe
slide(From, To)                 one-way
item_in(Room, Item)
starts_with(Item)
counters(Hazard, Item)          carrying Item gets you past Hazard
connected(A, B, Hazard)         rule: A leads to B (passages both ways, slides one way)
visit(Room)                     rule: Indy can get to Room at some point
has(Item)                       rule: Indy can get Item at some point
needs(A, B, Item)               rule: going from A to B needs Item
idol_heist                      rule: idol + sandbag + exit all possible"""


def kb_documents():
    docs = []
    for line in KB_TEXT.splitlines():
        line = line.split("%")[0].strip()
        if not line or line.startswith(":-"):
            continue
        head, body = bc.parse_clauses(line)[0]
        name = head[0] if isinstance(head, tuple) else head
        if not body and name in SAY:
            text = SAY[name](*map(bc.show, head[1:]))
        else:
            text = RULE_SAY.get(name, "")
        docs.append(Document(page_content=f"{text} | {line}", metadata={"clause": line}))
    return docs


def make_retriever(k):
    store = InMemoryVectorStore.from_documents(kb_documents(), OllamaEmbeddings(model="nomic-embed-text"))
    return store.as_retriever(search_kwargs={"k": k})


def format_docs(docs):
    return "\n".join(d.metadata["clause"] for d in docs)


# --- the prompt ---

PROMPT = ChatPromptTemplate.from_messages([
    ("system",
     "You turn statements about Indiana Jones in a temple into a query for a Prolog-style "
     "knowledge base. Predicates you can use:\n{schema}\n\n"
     "Use variables (capital letters) for anything unknown. Use exact names from the facts.\n"
     "For a what-if statement, add the imagined facts as assume lines.\n"
     "Reply in exactly this format and nothing else:\n"
     "assume: <fact>.        (zero or more lines, only for what-if statements)\n"
     "query: <goal>, <goal>.\n\n"
     "Example statement: If the whip were in the crypt, Indy could get it.\n"
     "assume: item_in(crypt, whip).\n"
     "query: has(whip)."),
    ("human",
     "Relevant facts and rules from the knowledge base:\n{context}\n\n"
     "Statement: {question}{feedback}"),
])

DIRECT = ChatPromptTemplate.from_messages([
    ("human", "Facts and rules about a temple:\n{context}\n\nIs this statement true or false? "
              "{question}\nAnswer with one word: True or False."),
])


def parse_reply(text):
    assume = [a.strip().rstrip(".") for a in re.findall(r"assume:\s*(.+)", text)]
    m = re.search(r"query:\s*(.+)", text)
    if not m:
        raise ValueError("no 'query:' line found")
    return {"assume": [a for a in assume if a], "query": m.group(1).strip().rstrip(".")}


# --- checking + proving ---

def vocabulary(clauses):
    preds, names = set(), set()

    def walk(t):
        if isinstance(t, tuple):
            for a in t[1:]:
                walk(a)
        elif isinstance(t, str):
            names.add(t)

    for head, body in clauses:
        for t in [head, *body]:
            preds.add((t[0], len(t) - 1) if isinstance(t, tuple) else (t, 0))
            walk(t)
    return preds, names


KB_PREDS, KB_NAMES = vocabulary(bc.parse_clauses(KB_TEXT))


WHAT_IF = re.compile(r"\b(if|would|were|had)\b", re.I)


def check_program(program):
    """raise ValueError with a fixable message if the llm used names the kb doesnt know"""
    assumed = bc.parse_clauses("".join(a + ". " for a in program["assume"]))
    # guard: llama liked to "assume" the exact thing it was asked, then prove it. thats cheating
    if assumed and not WHAT_IF.search(program.get("statement", "")):
        raise ValueError("this is not a what-if statement, so do not write any assume lines")
    for head, _ in assumed:
        if any(True for _ in bc.variables(head)):
            raise ValueError(f"assume facts can't have variables: {bc.show(head)}")
    goals = bc.parse_goals(program["query"])
    _, new_names = vocabulary(assumed)
    names = KB_NAMES | new_names  # what-ifs are allowed to invent new things
    for g in goals:
        pred = (g[0], len(g) - 1) if isinstance(g, tuple) else (g, 0)
        if pred not in KB_PREDS:
            raise ValueError(f"unknown predicate {pred[0]}/{pred[1]}")
        args = g[1:] if isinstance(g, tuple) else ()
        for a in args:
            if isinstance(a, str) and a not in names:
                close = difflib.get_close_matches(a, sorted(KB_NAMES), n=1)
                hint = f", did you mean {close[0]}?" if close else ""
                raise ValueError(f"unknown name '{a}'{hint}")


def why_not(kb, goal):
    """for a false query: which goal couldnt be proved"""
    for g in bc.parse_goals(goal):
        if not kb.ask(bc.show(g)):
            return f"could not prove {bc.show(g)}"
    return "the goals can't all be true together"


def solve(program):
    check_program(program)
    extra = "".join(a + ".\n" for a in program["assume"])
    kb = bc.KB(KB_TEXT + "\n" + extra)
    answers = kb.ask(program["query"])
    if answers:
        bindings, proof = answers[0]
        trace = [line for tree in proof for line in bc.proof_lines(tree)]
        return {**program, "answer": True, "bindings": bindings, "trace": trace}
    return {**program, "answer": False, "trace": [why_not(kb, program["query"])]}


# --- the chain ---

def build(model, k=8):
    llm = ChatOllama(model=model, temperature=0, reasoning=False, num_predict=300)
    retriever = make_retriever(k)
    retrieve = itemgetter("question") | retriever
    formulate = (
        RunnablePassthrough.assign(context=retrieve | format_docs, schema=lambda _: SCHEMA)
        | PROMPT | llm | StrOutputParser()
    )
    direct = (
        RunnablePassthrough.assign(context=retrieve | format_docs)
        | DIRECT | llm | StrOutputParser()
    )
    return formulate, direct, retriever


def logic_lm(formulate, question, max_fix=2):
    """formulate -> solve, feed errors back (self-refine). returns result + attempts"""
    feedback, attempts = "", []
    for _ in range(max_fix + 1):
        reply = formulate.invoke({"question": question, "feedback": feedback})
        try:
            result = (RunnableLambda(parse_reply)
                      | RunnableLambda(lambda p: {**p, "statement": question})
                      | RunnableLambda(solve)).invoke(reply)
            attempts.append({"reply": reply, "error": None})
            return result, attempts
        except (ValueError, SyntaxError, IndexError) as e:
            attempts.append({"reply": reply, "error": str(e)})
            feedback = (f"\n\nYour previous answer was:\n{reply}\n"
                        f"It failed: {e}. Fix it and answer in the same format.")
    return {"answer": None, "trace": [f"gave up: {attempts[-1]['error']}"]}, attempts


# --- gold answers from swipl, so im not grading with my own engine ---

def swipl_truth(gold):
    with tempfile.NamedTemporaryFile("w", suffix=".pl", delete=False) as f:
        f.write(KB_TEXT + "\n" + "".join(a + ".\n" for a in gold["assume"]))
    out = subprocess.run(["swipl", "-q", "-g", f"(({gold['query']}) -> write(true) ; write(false))",
                          "-t", "halt", f.name], capture_output=True, text=True, timeout=60)
    Path(f.name).unlink()
    return out.stdout.strip() == "true"


def evaluate(models, k):
    questions = json.loads((HERE / "questions.json").read_text())
    for q in questions:
        assert swipl_truth(q["gold"]) == q["label"], f"label wrong for #{q['id']}"
    results, table = {}, []
    for model in models:
        print(f"\n{model}")
        formulate, direct, _ = build(model, k)
        rows = []
        for q in questions:
            res, attempts = logic_lm(formulate, q["statement"])
            d = direct.invoke({"question": q["statement"]})
            found = re.findall(r"\b(true|false)\b", d, re.I)
            d_ans = found[-1].lower() == "true" if found else None
            rows.append({"id": q["id"], "statement": q["statement"], "label": q["label"],
                         "rag_only": d_ans, "logic_chain": res.get("answer"),
                         "query": res.get("query"), "assume": res.get("assume"),
                         "trace": res["trace"], "fixes": len(attempts) - 1, "attempts": attempts})
            mark = lambda a: "ok " if a == q["label"] else ("err" if a is None else "X  ")
            print(f"  #{q['id']:>2} rag-only {mark(d_ans)}  logic-chain {mark(res.get('answer'))}"
                  f"  fixes {len(attempts) - 1}  {res.get('query', '')}")
        n = len(rows)
        s = {"model": model,
             "rag_only": sum(r["rag_only"] == r["label"] for r in rows) / n,
             "logic_chain": sum(r["logic_chain"] == r["label"] for r in rows) / n,
             # like the paper: if the solver path gave up, fall back to the plain llm answer
             "with_backup": sum((r["logic_chain"] if r["logic_chain"] is not None else r["rag_only"])
                                == r["label"] for r in rows) / n,
             "ran": sum(r["logic_chain"] is not None for r in rows) / n}
        table.append(s)
        results[model] = {"summary": s, "rows": rows}
    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    print("\n| model | LLM + RAG only | LLM + RAG + backward chaining | + backup | queries that ran |")
    print("|---|---|---|---|---|")
    for s in table:
        print(f"| {s['model']} | {s['rag_only']:.0%} | {s['logic_chain']:.0%} | "
              f"{s['with_backup']:.0%} | {s['ran']:.0%} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("statement", nargs="?")
    ap.add_argument("--model", default="gemma4:e4b")
    ap.add_argument("--models", nargs="+", default=["gemma4:e4b", "llama3.1:8b"])
    ap.add_argument("--k", type=int, default=8, help="how many kb clauses to retrieve")
    ap.add_argument("--eval", action="store_true")
    args = ap.parse_args()
    if args.eval:
        return evaluate(args.models, args.k)
    formulate, _, retriever = build(args.model, args.k)
    statement = args.statement or "Indy can reach the idol chamber."
    print("retrieved:")
    for d in retriever.invoke(statement):
        print("   ", d.metadata["clause"])
    res, attempts = logic_lm(formulate, statement)
    for a in attempts:
        if a["error"]:
            print(f"fix needed: {a['error']}")
    print("\n" + "\n".join(f"assume {a}." for a in res.get("assume", [])))
    print(f"query: {res.get('query')}")
    print(f"answer: {res['answer']}")
    print("trace:")
    for line in res["trace"]:
        print("   ", line)


if __name__ == "__main__":
    main()
