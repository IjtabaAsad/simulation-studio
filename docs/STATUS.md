# Current handoff
Branch: feat/starting-cash based on local feat/mixed-progression (8b42f7c), which depends on feat/normal-trading and feat/shop-salvage-fee.
GitHub: Last check showed main at 4429dbb and shop branch at a951082, no PR refs. Later branches local only. CI unverified.
Milestone: A configurable opening balance and exact minimum cash for the full mixed route.
Run: `.\.venv\Scripts\python.exe compare.py --strategy mixed --cycles 1 --starting-cash 8`.
Result: With unlimited ore, one cycle and a new blade require 10 coins at baseline, 8 with the patch and 9 with either fee. At 8 the first salvage fee is unaffordable.
Limits: Fixed commands and prices. Every action must succeed. More player cash cannot fix stock shortages or the shop liquidity limit at sale 101.
Compatibility: Mixed v3 adds optional ledger metrics for opening cash, minimum, blocker and full completion. Replay commands are unchanged.
Tests: 16 focused and 44 full tests passed. Import smoke, diff checks, v1-v3 replays and 1,344 direct simulation comparisons passed.
Next: Measure how a competing buyer affects blade access when ore is scarce.
