# Task 9: LangGraph agent

task 8 moved into a langgraph state graph. now it grades what it retrieved and fixes itself (more retrieval, short reasoning first, error fixing and a meaning check). same kb, backward chainer and 15 statements as task 8

```mermaid
graph TD;
    START([start]) --> retrieve
    retrieve --> grade
    grade -.->|fewer than 3 relevant| retrieve
    grade -.-> formulate
    formulate --> solve
    solve -.->|ok| check_meaning
    solve -.->|unknown name| retrieve_missing
    retrieve_missing --> retrieve
    solve -.->|other error| formulate
    solve -.->|too many errors| END([end])
    check_meaning -.->|"doesnt match"| formulate
    check_meaning -.->|ok| END
```

| node | what it does |
|---|---|
| retrieve | vector search, gets 6 more each time |
| grade | llm keeps only the relevant clauses |
| formulate | one `reasoning:` line first, then assume/query |
| solve | task 8 checks + task 7 backward chainer |
| retrieve_missing | llm used a name the kb doesnt have → search for that word |
| check_meaning | llm reads the query back and says if it matches the statement |

every run prints the path it took:
```
retrieve #1 -> 6 clauses | grade: kept 2/6 | retrieve #2 -> 12 clauses | grade: kept 11/12 |
formulate | solve: visit(waterfall_exit) -> True | check_meaning: ok
```

## results (15 statements)

| model | task 8 | task 9 v1 | task 9 |
|---|---|---|---|
| gemma4:e4b | 93% | 87% | 87% |
| llama3.1:8b | 53% | 67% | **93%** |

- llama got way better, the retries finally got it past writing assume lines. some of its "right" answers are from weird queries that happen to work tho, like `counters(poison_darts, Shield)`
- the meaning check is way too strict w/ small models. gemma rejected 13 of its 14 correct queries. in v1 (`eval_output_v1.txt`) a retry after a wrong reject could break a correct answer, so now it keeps the last answer that worked
- grading is picky too, sometimes kept 2 of 18 clauses
- still broken: gemma writes `X \= snake_pit` and my backward chainer cant read that

checks done by code (solver, unknown names, assume guard) helped every time. checks done by another small llm call were mostly noise

```bash
python3 -m venv .venv && .venv/bin/pip install langgraph langchain-core langchain-ollama numpy
ollama pull nomic-embed-text
.venv/bin/python logic_graph.py "If a safe passage led from the entrance to a secret vault, Indy could reach the secret vault."
.venv/bin/python logic_graph.py --eval --models gemma4:e4b llama3.1:8b
.venv/bin/python logic_graph.py --draw      # diagram → graph.md
```
