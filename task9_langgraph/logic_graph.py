# task 9: task8 chain as a langgraph agent
# retrieve -> grade -> (too few relevant? retrieve again) -> formulate -> solve -> check_meaning -> end
# solve error: bad name -> search for that name, other error -> formulate again
# diagram in README.md
#
# run:  .venv/bin/python logic_graph.py "Indy can reach the idol chamber."
#       .venv/bin/python logic_graph.py --eval --models gemma4:e4b llama3.1:8b
#       .venv/bin/python logic_graph.py --draw     (writes graph.md)

import argparse
import json
import re
import sys
from pathlib import Path
from typing import TypedDict

from langchain_core.prompts import ChatPromptTemplate
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_ollama import ChatOllama, OllamaEmbeddings
from langgraph.graph import END, START, StateGraph

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "task8_langchain"))
import logic_chain as t8  # noqa: E402  task8: kb docs, schema, parser, checker, solver

MAX_RETRIEVALS = 3
MAX_FIXES = 2
MAX_MEANING_RETRIES = 1


class State(TypedDict, total=False):
    question: str
    k: int
    search: str              # what we search with (question, or a name that was missing)
    docs: list               # retrieved clauses so far
    relevant: list           # the ones the llm kept
    retrievals: int
    reply: str
    program: dict
    result: dict
    error: str
    fixes: int
    meaning_retries: int
    feedback: str
    log: list                # what happened, step by step (for the writeup)


# --- prompts ---

GRADE = ChatPromptTemplate.from_messages([
    ("human",
     "Statement: {question}\n\nKnowledge base clauses:\n{numbered}\n\n"
     "Which clauses are useful for deciding if the statement is true? Rules about visit/has/"
     "connected are useful for anything about reaching rooms or getting items.\n"
     "Reply with only the numbers, comma separated, e.g. 1, 4, 5"),
])

FORMULATE = ChatPromptTemplate.from_messages([
    ("system",
     "You turn statements about Indiana Jones in a temple into a query for a Prolog-style "
     "knowledge base. Predicates:\n{schema}\n\n"
     "Use variables (capital letters) for unknowns and exact names from the clauses.\n"
     "ONLY if the statement is a what-if (if/would/had/were), add the imagined facts as assume lines. "
     "Never assume the thing you are asked about.\n"
     "First write one short line starting with 'reasoning:' about which predicate fits. Then:\n"
     "assume: <fact>.   (only for what-ifs)\n"
     "query: <goal>, <goal>.\n\n"
     "Example statement: If the whip were in the crypt, Indy could get it.\n"
     "reasoning: what-if about an item location, then ask if he can have it\n"
     "assume: item_in(crypt, whip).\n"
     "query: has(whip)."),
    ("human", "Relevant clauses:\n{context}\n\nStatement: {question}{feedback}"),
])

MEANING = ChatPromptTemplate.from_messages([
    ("human",
     "Predicates:\n{schema}\n\nA program was written for this statement.\n"
     "Statement: {question}\nProgram:\n{program}\n\n"
     "Is the query true exactly when the statement is true? Think about whether it asks the "
     "same thing, not whether it is true. Reply 'yes' or 'no: <what is wrong>' on one line."),
])


# --- nodes ---

def make_graph(model):
    llm = ChatOllama(model=model, temperature=0, reasoning=False, num_predict=300)
    store = InMemoryVectorStore.from_documents(
        t8.kb_documents(), OllamaEmbeddings(model="nomic-embed-text"))

    def retrieve(state):
        k = state.get("k", 6)
        found = [d.metadata["clause"] for d in store.similarity_search(state["search"], k=k)]
        docs = list(dict.fromkeys(state.get("docs", []) + found))  # keep order, no dupes
        n = state.get("retrievals", 0) + 1
        return {"docs": docs, "retrievals": n, "k": k + 6,
                "log": state.get("log", []) + [f"retrieve #{n} '{state['search']}' -> {len(docs)} clauses"]}

    def grade(state):
        numbered = "\n".join(f"{i}. {c}" for i, c in enumerate(state["docs"], 1))
        reply = (GRADE | llm).invoke({"question": state["question"], "numbered": numbered}).content
        picks = {int(n) for n in re.findall(r"\d+", reply) if 0 < int(n) <= len(state["docs"])}
        relevant = [c for i, c in enumerate(state["docs"], 1) if i in picks]
        return {"relevant": relevant,
                "log": state["log"] + [f"grade: kept {len(relevant)}/{len(state['docs'])}"]}

    def after_grade(state):
        if len(state["relevant"]) < 3 and state["retrievals"] < MAX_RETRIEVALS:
            return "retrieve"
        return "formulate"

    def formulate(state):
        context = "\n".join(state["relevant"] or state["docs"])
        reply = (FORMULATE | llm).invoke({"schema": t8.SCHEMA, "context": context,
                                          "question": state["question"],
                                          "feedback": state.get("feedback", "")}).content
        return {"reply": reply, "log": state["log"] + ["formulate"]}

    def solve(state):
        try:
            program = {**t8.parse_reply(state["reply"]), "statement": state["question"]}
            result = t8.solve(program)
            return {"program": program, "result": result, "error": "",
                    "log": state["log"] + [f"solve: {program['query']} -> {result['answer']}"]}
        except (ValueError, SyntaxError, IndexError) as e:
            fixes = state.get("fixes", 0) + 1
            return {"error": str(e), "fixes": fixes,
                    "feedback": f"\n\nYour previous answer was:\n{state['reply']}\nIt failed: {e}. Fix it.",
                    "log": state["log"] + [f"solve error: {e}"]}

    def after_solve(state):
        if not state["error"]:
            return "check_meaning"
        if state["fixes"] > MAX_FIXES:
            return END
        missing = re.search(r"unknown name '(\w+)'", state["error"])
        if missing and state["retrievals"] < MAX_RETRIEVALS:
            return "retrieve_missing"
        return "formulate"

    def retrieve_missing(state):
        # bad name: go look up clauses about that word so the next try sees the real names
        name = re.search(r"unknown name '(\w+)'", state["error"]).group(1)
        return {"search": name.replace("_", " ")}

    def check_meaning(state):
        prog = state["program"]
        text = "".join(f"assume: {a}.\n" for a in prog["assume"]) + f"query: {prog['query']}."
        reply = (MEANING | llm).invoke({"schema": t8.SCHEMA, "question": state["question"],
                                        "program": text}).content.strip()
        ok = reply.lower().startswith("yes")
        tries = state.get("meaning_retries", 0)
        if ok or tries >= MAX_MEANING_RETRIES:
            return {"log": state["log"] + [f"check_meaning: {'ok' if ok else 'still no, keeping it'}"],
                    "error": ""}
        return {"error": "meaning", "meaning_retries": tries + 1,
                "feedback": f"\n\nYour previous answer was:\n{state['reply']}\n"
                            f"A reviewer said it does not match the statement: {reply}. Fix it.",
                "log": state["log"] + [f"check_meaning: rejected ({reply[:80]})"]}

    def after_meaning(state):
        return "formulate" if state["error"] == "meaning" else END

    g = StateGraph(State)
    g.add_node("retrieve", retrieve)
    g.add_node("grade", grade)
    g.add_node("formulate", formulate)
    g.add_node("solve", solve)
    g.add_node("retrieve_missing", retrieve_missing)
    g.add_node("check_meaning", check_meaning)
    g.add_edge(START, "retrieve")
    g.add_edge("retrieve", "grade")
    g.add_conditional_edges("grade", after_grade, ["retrieve", "formulate"])
    g.add_edge("formulate", "solve")
    g.add_conditional_edges("solve", after_solve, ["check_meaning", "retrieve_missing", "formulate", END])
    g.add_edge("retrieve_missing", "retrieve")
    g.add_conditional_edges("check_meaning", after_meaning, ["formulate", END])
    return g.compile()


def run(graph, question):
    state = graph.invoke({"question": question, "search": question}, {"recursion_limit": 40})
    # v1 threw away a good answer when a later retry broke. now: keep the last one that solved
    result = state.get("result")
    return result or {"answer": None, "trace": [f"gave up: {state.get('error')}"]}, state


def evaluate(models):
    questions = json.loads((HERE.parent / "task8_langchain" / "questions.json").read_text())
    task8 = json.loads((HERE.parent / "task8_langchain" / "results.json").read_text())
    results, table = {}, []
    for model in models:
        print(f"\n{model}")
        graph = make_graph(model)
        rows = []
        for q in questions:
            res, state = run(graph, q["statement"])
            rows.append({"id": q["id"], "statement": q["statement"], "label": q["label"],
                         "answer": res["answer"], "query": res.get("query"),
                         "assume": res.get("assume"), "trace": res["trace"], "log": state["log"]})
            mark = "ok " if res["answer"] == q["label"] else ("err" if res["answer"] is None else "X  ")
            print(f"  #{q['id']:>2} {mark} {res.get('query', '')}")
            print("       " + " | ".join(state["log"]))
        n = len(rows)
        old = task8.get(model, {}).get("summary", {})
        s = {"model": model,
             "task8_chain": old.get("logic_chain"),
             "graph": sum(r["answer"] == r["label"] for r in rows) / n,
             "ran": sum(r["answer"] is not None for r in rows) / n,
             "extra_retrievals": sum(sum("retrieve #" in l for l in r["log"]) - 1 for r in rows),
             "meaning_rejections": sum(sum("rejected" in l for l in r["log"]) for r in rows),
             "fixes": sum(sum("solve error" in l for l in r["log"]) for r in rows)}
        table.append(s)
        results[model] = {"summary": s, "rows": rows}
    (HERE / "results.json").write_text(json.dumps(results, indent=2))
    pct = lambda x: "-" if x is None else f"{x:.0%}"
    print("\n| model | task 8 chain | task 9 graph | answered | extra retrievals | meaning rejections | error fixes |")
    print("|---|---|---|---|---|---|---|")
    for s in table:
        print(f"| {s['model']} | {pct(s['task8_chain'])} | {pct(s['graph'])} | {pct(s['ran'])} | "
              f"{s['extra_retrievals']} | {s['meaning_rejections']} | {s['fixes']} |")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("statement", nargs="?")
    ap.add_argument("--model", default="gemma4:e4b")
    ap.add_argument("--models", nargs="+", default=["gemma4:e4b", "llama3.1:8b"])
    ap.add_argument("--eval", action="store_true")
    ap.add_argument("--draw", action="store_true")
    args = ap.parse_args()
    if args.draw:
        mermaid = make_graph(args.model).get_graph().draw_mermaid()
        (HERE / "graph.md").write_text(f"# the graph\n\n```mermaid\n{mermaid}```\n")
        return print(mermaid)
    if args.eval:
        return evaluate(args.models)
    res, state = run(make_graph(args.model), args.statement or "Indy can reach the idol chamber.")
    print("steps:\n   " + "\n   ".join(state["log"]))
    print("\n" + "".join(f"assume {a}.\n" for a in res.get("assume", [])) + f"query: {res.get('query')}")
    print(f"answer: {res['answer']}\ntrace:")
    for line in res["trace"]:
        print("   ", line)


if __name__ == "__main__":
    main()
