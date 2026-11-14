# Evaluation

`questions.jsonl` — 40 questions a midPoint engineer asks, one per line:

- `q` — the question;
- `must` — facts a correct answer has to contain;
- `must_not` — common wrong answers that cost points;
- `source` — the schema element, source file or documentation page the expected answer comes from.

Most questions target what breaks real configurations: elements that are new, deprecated or removed between 4.8
and 4.10, exact element and property names, query syntax, REST paths, which notifier does what.

## How the results were produced

1. **Baseline**: a model answers every question closed-book (no skills, no web, no files).
2. **With skills**: the same model answers using only `skills/` (it may run the scripts), still no web.
3. **Grading**: a separate agent that wrote neither answer set grades both, blind (answers shuffled as A/B per
   question), against `must` / `must_not`:
   - 2 = every `must` fact present and correct, nothing from `must_not`;
   - 1 = partly right (some facts missing or vague) and nothing harmful;
   - 0 = wrong, missing the core fact, or contains a `must_not` error.
4. `score.py` un-blinds the grades and writes `results.md`.

Files of the last run are in `runs/`. To reproduce with another model, repeat steps 1–3 and run:

```bash
python3 evals/score.py evals/runs/grades.jsonl evals/runs/blind_map.json > evals/results.md
```

Limits: the questions were written by the maintainer from the same sources the skills use, so the set measures
whether the skills deliver what the schema and the code say, not unknown unknowns. One run, one model. Real-world
questions with sources are the most valuable contribution.
