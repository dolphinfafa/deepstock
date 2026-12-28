# Deepstock Project Guide

> Before any project work, read `project-index.md` first, then this document.

## Purpose

Deepstock is a multi-market, multi-strategy quantitative research and trading
project. Strategies are peers; new research is independent by default, not
automatically attached to ARC or another controller.
The initial priority is reproducible research and paper trading; live trading is
out of scope until separately designed, reviewed, and approved.

The owner directs the project. The MacBook Pro is the primary Codex
development and research workspace.
Use the development server for jobs, release verification and the dashboard.
The Windows quantitative computer owns collection and inputs that require a
local SDK or license. London Mac advises the owner on request. See
[operating roles](project-index.md#operating-roles).

## Mandatory Working Rules

1. Read `project-index.md` before any task, then read and maintain the
   documents in `.agent/workflows/`. Update them when a decision, architecture,
   operating procedure, or data contract changes.
2. Add a dated entry to `milestone/` for each day with meaningful project work.
   Record intent, changes, verification, and unresolved risks.
3. Put credentials, account identifiers, tokens, and other private values only
   in the local `.env` file. Never commit `.env`; use `.env.example` to document
   required variable names without values.
4. Run every Python command in the `deepstock` Conda environment:
   `conda run -n deepstock python ...`.
5. Write project-authored code comments, documentation, filenames, user-facing
   templates, and fixtures in English. Encode exact foreign-language provider
   literals with Unicode escapes when compatibility requires the original
   runtime value. The two Chinese Vue translation catalogs contain localized
   interface copy and are exempt from the English-only content check. Keep
   original user messages, provider captures, and immutable evidence on their
   authorized nodes. Run `python scripts/check_english_sources.py` from the
   project environment before release.

## Engineering Baseline

- Keep research reproducible: fix data ranges, record data sources, and retain
  assumptions required to recreate results.
- Prevent look-ahead bias, survivorship bias, and data leakage in every signal
  and backtest.
- Include transaction costs, slippage, liquidity constraints, and corporate
  actions in strategy evaluation when applicable.
- Treat market data licenses and API terms as constraints of the design.
- Default all execution integrations to paper trading. Do not place live orders
  without an explicit user request and a reviewed risk-control design.

## Project Layout

- `.agent/workflows/`: persistent project instructions and operating documents.
- `milestone/`: dated work records.
- `.env`: untracked local secrets and machine-specific configuration.
- `.env.example`: safe template for required environment variables.
