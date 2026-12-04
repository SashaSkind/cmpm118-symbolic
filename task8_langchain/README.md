# Task 8: Logic-LM in LangChain

my task 5 Logic-LM rebuilt in langchain, on top of my task 7 backward chainer and the temple kb (`../task7_backchain/temple_kb.pl`, 22 facts, 9 rules). every answer is true/false + a proof trace

```
statement → retriever (top 8 kb clauses) → prompt → llm → assume/query → check → backward chainer → true/false + trace
                                                             ↑ error? goes back into the prompt (max 2)
```

## how it works
- every fact/rule becomes a document + an english sentence, bc embeddings match english way better than prolog
- RAG: `OllamaEmbeddings(nomic-embed-text)` + `InMemoryVectorStore`, top 8 go in the prompt so the llm sees the exact names
- llm writes `query:` and for what-if questions also `assume:` lines (like `assume: starts_with(shield).`)
- checks before proving: unknown predicates, unknown names ("did you mean idol_chamber?"), assume lines only for what-ifs, no variables in assumed facts
- backward chainer proves it over the whole kb, retrieval only helps the translation
- false answers say which goal couldnt be proved

```
$ .venv/bin/python logic_chain.py "Indy can get a shield somewhere in the temple."
query: has(shield)
answer: False
trace:
    could not prove has(shield)
```

## results (15 statements, 3 what-ifs, answers checked with swipl)

| model | llm + RAG only | + backward chaining | + paper's backup |
|---|---|---|---|
| gemma4:e4b | 47% | **93%** | 93% |
| llama3.1:8b | 80% | 53% | 87% |

- gemma went 47% → 93% when it only had to translate
- llama cheated. it "assumed" the exact thing it was asked and then proved it (first run is in `eval_output_no_guard.txt`). after i added the guards it kept writing assume lines anyway (28 times) and gave up on 7 questions
- so checking how the answer was made catches answers that are right for the wrong reason

```bash
python3 -m venv .venv && .venv/bin/pip install langchain-core langchain-ollama numpy
ollama pull nomic-embed-text
.venv/bin/python logic_chain.py "If Indy had brought a shield, he could get past the poison darts."
.venv/bin/python logic_chain.py --eval --models gemma4:e4b llama3.1:8b
```
