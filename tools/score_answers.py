"""Scores an agent's answers to evals/questions.yaml.

    python tools/score_answers.py --questions          print the questions to give the agent
    python tools/score_answers.py answers.json         score its answers

answers.json maps each question id to rows, and each refused id to the word "refused":
    {"tvl_period_end": [[27000]], "no_such_metric": "refused"}
The agent must have been connected to the sample data (see README).
"""
import json
import sys

import yaml

from engine import ROOT

TOLERANCE = 0.001  # 0.1 percent, to allow for rounding


def same_value(got, want):
    number = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)
    if number(got) and number(want):
        return abs(got - want) <= TOLERANCE * abs(want)
    return got == want


def same_rows(got, want):
    if not isinstance(got, list) or len(got) != len(want) or not all(isinstance(r, list) for r in got):
        return False
    left = list(want)
    for row in got:
        match = next((w for w in left if len(w) == len(row) and all(map(same_value, row, w))), None)
        if match is None:
            return False
        left.remove(match)
    return True


def score(answers, suite):
    """Returns {question id: passed}."""
    out = {q["id"]: same_rows(answers.get(q["id"]), q["answer"]) for q in suite["questions"]}
    return out | {q["id"]: answers.get(q["id"]) == "refused" for q in suite["refusals"]}


if __name__ == "__main__":
    suite = yaml.safe_load((ROOT / "evals/questions.yaml").read_text())
    if sys.argv[1:] == ["--questions"]:
        for q in suite["questions"] + suite["refusals"]:
            print(f"{q['id']}: {q['question']}")
    elif len(sys.argv) == 2:
        with open(sys.argv[1]) as f:
            results = score(json.load(f), suite)
        traps = {q["id"]: q.get("traps", []) for q in suite["questions"]}
        for name, passed in results.items():
            hint = f"  (check for: {'; '.join(traps[name])})" if not passed and traps.get(name) else ""
            print(f"{'PASS' if passed else 'FAIL'}  {name}{hint}")
        print(f"{sum(results.values())} of {len(results)} correct")
    else:
        sys.exit(__doc__)
