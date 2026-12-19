import json, re, pathlib
docs = "\n".join(p.read_text(errors="ignore") for p in pathlib.Path("data/docs").rglob("*") if p.is_file())
for l in open("data/eval/golden.jsonl"):
    q = json.loads(l)
    for tok in re.findall(r"`([^`]+)`", q["reference"]):
        if tok not in docs:
            print(q["id"], q["category"], tok)