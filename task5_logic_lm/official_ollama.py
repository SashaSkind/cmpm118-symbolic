# runs the authors logic-lm prompts w/ llama as plain text completion (raw=true, no chat template)
# their prompts are for old completion models. through the chat api llama redid the example puzzle -> 0/20 ran
# writes the same json their logic_inference.py / evaluation.py read
#
# run from their repo w/ its venv:
#   cd ~/CMPM118/third_party/Logic-LLM
#   .venv/bin/python ~/CMPM118/my_tasks/task5_logic_lm/official_ollama.py --model llama3.1:8b --name llama3.1-raw

import argparse
import json
import os
import urllib.request

from tqdm import tqdm


def complete(model, prompt, stop):
    body = json.dumps({"model": model, "prompt": prompt, "raw": True, "stream": False,
                       "options": {"temperature": 0, "num_predict": 1024, "stop": stop}}).encode()
    req = urllib.request.Request("http://localhost:11434/api/generate", body,
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as resp:
        return json.load(resp)["response"].strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="llama3.1:8b")
    ap.add_argument("--name", default="llama3.1-raw", help="model name used in their output file names")
    ap.add_argument("--dataset", default="LogicalDeduction")
    ap.add_argument("--data_path", default="./data_small")
    args = ap.parse_args()

    # reuse their prompt building so the prompt is exactly theirs
    import sys
    sys.path.insert(0, "models")
    from logic_program import LogicProgramGenerator
    gen_args = argparse.Namespace(data_path=args.data_path, dataset_name=args.dataset, split="dev",
                                  model_name=args.name, save_path="./outputs/logic_programs",
                                  api_key="unused", stop_words="------", max_new_tokens=1024)
    gen = LogicProgramGenerator(gen_args)

    outputs = []
    for ex in tqdm(gen.load_raw_dataset("dev")):
        # "###" too: llama keeps going and invents the next problem otherwise
        program = complete(args.model, gen.prompt_creator[args.dataset](ex), ["------", "###"])
        outputs.append({"id": ex["id"], "context": ex["context"], "question": ex["question"],
                        "answer": ex["answer"], "options": ex["options"],
                        "raw_logic_programs": [program]})
    out = os.path.join("./outputs/logic_programs", f"{args.dataset}_dev_{args.name}.json")
    with open(out, "w") as f:
        json.dump(outputs, f, indent=2, ensure_ascii=False)
    print(f"wrote {len(outputs)} programs to {out}")


if __name__ == "__main__":
    main()
