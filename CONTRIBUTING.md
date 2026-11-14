# Contributing

Thanks for helping. The most useful contributions, in order:

1. **Real questions** you or your team asked about midPoint, with the answer and its source (docs page, schema
   element, sample, source file). Add them to `evals/questions.jsonl` (`id`, `skill`, `q`, `must`, `must_not`,
   `source`).
2. **Corrections** to the hand-written references, with a link that proves the point and the midPoint version.
3. **More connectors** in `tools/build_connectors.py` (Apache-licensed Evolveum connectors with
   `@ConfigurationProperty` classes).

Rules:

- Do not paste text from docs.evolveum.com: it is CC BY-NC-ND 4.0. Summarize in your own words and link the page.
  `tests/test_validators.py` fails on verbatim sentences (when the docs checkout from `tools/refresh.sh` exists).
- Never edit files whose first line says `GENERATED`; change the generator in `tools/` and run `tools/refresh.sh`.
- Every XML you add under `assets/`, or mark in Markdown with `<!-- validate: Type 4.10 -->`, must pass
  `validate_object.py` for the versions it claims.
- Python: standard library only, 3.10+.
- Run `python3 -m unittest discover -s tests` before opening a pull request.
