# MedLink repository instructions

- Use synthetic data only; never add credentials, real health information, or private Foundry configuration.
- Keep safety-critical decisions deterministic and testable. AIP output is always a draft until clinician approval.
- Treat `foundry/` as deployment documentation unless an authenticated Foundry project is explicitly configured.
- Run `python3 -m unittest discover -s packages/domain/tests -v` after domain changes.
- Update `docs/STATUS.md` and `CHANGELOG.md` when a phase changes.
