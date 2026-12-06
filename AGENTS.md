# MedLink repository instructions

- Use synthetic data only; never add credentials or real health information.
- Keep safety-critical decisions deterministic and testable. Model output is always a draft until clinician approval.
- Keep the local application independently runnable; Ollama and whisper.cpp are optional.
- Run `python3 -m unittest discover -s packages/domain/tests -v` after domain changes.
- Run `PYTHONPATH=. pytest -q` and `npm run build --prefix frontend` after application changes.
- Update `docs/STATUS.md` and `CHANGELOG.md` when a phase changes.
