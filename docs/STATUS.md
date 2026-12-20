# Current handoff
Branch: feat/mixed-progression based on local feat/normal-trading (3f6ceaa), which depends on feat/shop-salvage-fee (a951082).
GitHub: Last check showed main at 4429dbb and no PR refs. CI unverified. Normal and mixed work local only.
Milestone: Compare the final blade purchase and delivery after a configurable number of salvage cycles.
Run: `.\.venv\Scripts\python.exe compare.py --strategy mixed --cycles 1`.
Result: Patch and shop fee both deliver a blade after one cycle, leaving 2 and 1 coins respectively. Baseline has only 7 before purchase.
Limits: Fixed commands. At 101 cycles the patch can craft from remaining ore despite a capacity rejection. No adaptive player behavior.
Compatibility: Mixed replay v3 appends commands_after_cycles once. Salvage and trade exports remain v2.
Tests: 11 focused and 39 full tests passed. Import smoke, replay and diff checks passed.
Next: Check how starting cash changes the minimum balance needed to finish the mixed route.
