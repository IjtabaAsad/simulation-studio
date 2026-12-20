# Simulation Studio
- Explain new concepts briefly in Roman Urdu. Use English for code, tests and docs. Answer questions without changing files unless requested.
- Work locally. Do not access Drive or sync documents unless I explicitly request it.
- On a new development chat, consult docs/STATUS.md once. Reuse known context until it changes. Check relevant code and diffs. Read only the needed section of a reference. No routine repository scans.
- Keep the headless engine deterministic. Use integer money. Policies propose, the resolver settles. Keep UI, storage and network outside core.
- Make small changes. Preserve unrelated work. Run focused tests and summarize results. Run broader checks before integration. Never commit secrets or publish without approval.
- Update STATUS only at a milestone, handoff or blocker. Log only durable decisions. Keep answers concise unless I ask for depth.

## Feature workflow
- Work on one major feature per chat. Check Git status and the current branch first. Continue an unfinished feature on its existing branch.
- Keep main stable. Start each independent feature from up-to-date main on a short-lived feat/<topic>, fix/<topic> or chore/<topic> branch. If work depends on an unmerged branch, identify the dependency before branching.
- Add regression tests with behavior changes. Preserve replay compatibility and document format changes. Run focused tests, the full unittest suite, the import smoke test and git diff --check before integration.
- Review the staged diff. Commit only related files in small, descriptive commits. Keep local reports, references, credentials and environments out of Git.
- Push an approved feature branch to the private GitHub remote and verify its commit. Use a pull request into main, check CI and review before merging. Respect the user's approval scope for pushes, PRs and merges. Never force-push or bypass checks.
- At feature completion update docs/STATUS.md with the branch, outcome, test results, limitations and one next task. In Roman Urdu, summarize the outcome and GitHub state, tell the user to start a new chat and give a short copy-paste prompt with the correct branch and next task. Stop before starting another feature.
