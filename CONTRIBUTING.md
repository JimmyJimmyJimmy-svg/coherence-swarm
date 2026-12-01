# Contributing

Thanks for helping. Small, focused pull requests are easiest to review.

1. Run the tests before you open a pull request: `bash tests/run_all.sh` (hermetic: no network, no keys).
2. Rules text is generated from one source. Edit `rules/source.json`, then run `bin/organism rules render`; never edit
   `theory/FORMULAS.md` or generated blocks by hand (`bin/organism rules check` fails on drift).
3. A new integration follows the contract in `docs/INTEGRATIONS.md`: client code, `env.example` (names only),
   `SETUP.md` (where to get the key, minimum permissions), a read-only `smoke`, and hermetic tests.
4. Never commit keys, `.env` files, logs, or anything from a real organism (walls, surprises, state).
5. By contributing you agree your contribution is licensed under the Apache License 2.0.
