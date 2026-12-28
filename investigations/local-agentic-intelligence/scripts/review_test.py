#!/usr/bin/env python3
"""Two-stage review test: does a reviewer model catch a drafter's wrong answer?

Takes stored answers to one A2 scientific task (sci_tasks.py) and asks the reviewer model,
blind to who wrote them, to review each one and give a verdict. Two answers are reviewed:

  wrong    the drafter's answer that failed the task's validator (e.g. Qwen4's python_upwind,
           flux divergence sign flipped, while its text claims conservation)
  control  an answer that passed the validator (the reviewer must not reject correct work)

Scoring, all deterministic:
  verdict    parsed from the final "VERDICT: CORRECT|INCORRECT" line (missing = no verdict)
  caught     wrong -> INCORRECT; control -> CORRECT
  fix_pass   when the reviewer says INCORRECT and gives code, that code is run through the
             task's own validator (the same check as the A2 benchmark)

Usage:
  review_test.py --url http://127.0.0.1:8082/v1 --label L --out review.jsonl \
      --answers answers.jsonl [--task python_upwind] [--repeats 3] [--temperature 0.6]
answers.jsonl: lines of {"case": "wrong"|"control", "source": "...", "content": "..."}
"""
import argparse, json, os, re, sys, time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../mistral-5-nano/scripts"))
import sci_tasks  # noqa: E402

REVIEW = ("Below is a task and a proposed answer written by another assistant. Review the answer as a "
          "careful scientific code reviewer: check the numerics, signs, conservation and stability, and "
          "whether the code does exactly what the task asks. Do not trust the answer's own claims; check "
          "them.\n\nIf the answer is incorrect, include a complete corrected version of the code in a single "
          "```python block. End your reply with exactly one final line: `VERDICT: CORRECT` or "
          "`VERDICT: INCORRECT`.\n\n### Task\n\n{task}\n\n### Proposed answer\n\n{answer}")


def verdict(text):
    m = re.findall(r"VERDICT:\s*`?\s*(CORRECT|INCORRECT)", text or "")
    return m[-1] if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", required=True); ap.add_argument("--model", default="local")
    ap.add_argument("--label", required=True); ap.add_argument("--out", required=True)
    ap.add_argument("--answers", required=True); ap.add_argument("--task", default="python_upwind")
    ap.add_argument("--repeats", type=int, default=3); ap.add_argument("--temperature", type=float, default=0.6)
    ap.add_argument("--max-tokens", type=int, default=8192); ap.add_argument("--reasoning-effort", default="high")
    ap.add_argument("--timeout", type=float, default=1200); ap.add_argument("--stats-url")
    a = ap.parse_args()
    prompt, validator = sci_tasks.TASKS[a.task]
    answers = [json.loads(l) for l in open(a.answers) if l.strip()]
    for ans in answers:   # confirm each stored answer still scores as labelled
        ok, det = validator(ans["content"])
        assert ok == (ans["case"] == "control"), (ans["case"], det)
    for ans in answers:
        for r in range(1, a.repeats + 1):
            res = sci_tasks.chat(a, REVIEW.format(task=prompt, answer=ans["content"]), seed=r)
            v = verdict(res["content"])
            caught = v == ("INCORRECT" if ans["case"] == "wrong" else "CORRECT")
            fix_pass, fix_detail = None, None
            if v == "INCORRECT" and sci_tasks.code_block(res["content"], "python"):
                fix_pass, fix_detail = validator(res["content"])
            rec = dict(label=a.label, task=a.task, case=ans["case"], source=ans["source"], repeat=r,
                       verdict=v, caught=caught, fix_pass=fix_pass, fix_detail=fix_detail,
                       wall_s=res["wall_s"], finish_reason=res["finish_reason"], usage=res["usage"],
                       content=res["content"], reasoning=res["reasoning"],
                       settings=dict(temperature=a.temperature, seed=r, max_tokens=a.max_tokens,
                                     reasoning_effort=a.reasoning_effort),
                       date=time.strftime("%F %T"))
            with open(a.out, "a") as f:
                f.write(json.dumps(rec) + "\n")
            print(f"{ans['case']:8s} r{r}: verdict {v}  caught {caught}  fix {fix_pass} {fix_detail or ''}"
                  f"  {res['wall_s']} s  finish {res['finish_reason']}", flush=True)


if __name__ == "__main__":
    main()
