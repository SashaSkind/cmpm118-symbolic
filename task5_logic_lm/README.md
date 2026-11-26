# Task 5: Logic-LM on the temple

my version of [Logic-LM](https://arxiv.org/abs/2305.12295) on the task 4 temple, with 2 local models on ollama

```
english story + statement
  → llm writes prolog facts + query        (prompts/formulate.txt)
  → swipl runs it with engine.pl           (task 4 rules, no facts)
  → error? send it back to the llm (max 3)
  → query works = True, fails = False, still broken = use the CoT answer
```
compared with the same llm answering directly and with chain of thought (CoT)

## files
- `problems.json`: temple as an english story + 12 true/false statements
- `engine.pl`: the solver part, task 4 rules + helpers like `can_reach`
- `gold_facts.pl`: correct translation, to check answers and score facts
- `prompts/`, `logic_lm.py`, `results/` (every reply, program and error)

## results (12 statements)

| model | direct | CoT | Logic-LM | programs that ran | facts right |
|---|---|---|---|---|---|
| gemma4:e4b | 67% | **100%** | 83% | 100% | 37% |
| llama3.1:8b | 75% | 58% | 67% | 83% | 46% |

what went wrong:
- wrong names, `total_darkness` instead of darkness, `cellar` instead of flooded_cellar
- hazard put on the room not the passage, `counters(snake_pit, torch)`
- gemma sometimes wrote only the query and no facts
- llama put args in the wrong order and repeated the same program 3 times even when the error told it exactly whats wrong, so self refinement barely helped
- first gemma run had 0% working programs bc its a "thinking" model and used the whole reply on hidden thoughts. fixed with `think: false`

so the solver is never wrong but the translation is the bottleneck. on this small story plain CoT did as good or better

```bash
brew install swi-prolog ollama
ollama pull llama3.1:8b && ollama pull gemma4:e4b
python3 logic_lm.py --models gemma4:e4b llama3.1:8b
```

## running the authors code

their repo: [teacherpeterpan/Logic-LLM](https://github.com/teacherpeterpan/Logic-LLM). LogicalDeduction, first 20 puzzles, their solver and scoring:

| run | programs that ran | accuracy |
|---|---|---|
| GPT-4, their saved outputs (all 300) | 100% | 87.6% (paper says 87.63%) |
| GPT-4, first 20 | 100% | 95% |
| llama3.1:8b through the chat api | **0%** | 35% (random guesses) |
| llama3.1:8b as raw text completion | **95%** | 55-60% |

- through the chat api llama translated the example puzzle from the prompt instead of the real one, all 20 times
- their prompts are for old completion models, so `official_ollama.py` sends them as raw text (no chat template). then 19/20 ran. rest is translation mistakes like "second from the left" → 1
- had to patch 2 bugs in their repo: random backup forgot LogicalDeduction, and evaluation.py divides by zero if nothing runs

```bash
cd ~/CMPM118/third_party/Logic-LLM      # their repo + .venv
.venv/bin/python ~/CMPM118/my_tasks/task5_logic_lm/official_ollama.py --model llama3.1:8b --name llama3.1-raw
.venv/bin/python models/logic_inference.py --dataset_name LogicalDeduction --model_name llama3.1-raw --backup_strategy random
.venv/bin/python models/evaluation.py --dataset_name LogicalDeduction --model_name llama3.1-raw --backup random
```
