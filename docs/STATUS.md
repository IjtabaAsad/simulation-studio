# Current handoff
Branch: feat/stratified-seeds based on local feat/seed-sweep (c1aeb27).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. No PR refs seen. Subsequent dependent branches local only. CI unverified.
Milestone: Shared runs can sample each interval of the full unsigned 32-bit seed range once with a separate fixed sampler.
Run: `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --sample-seeds 2000`.
Result: At nine coins each, A/B finishes were 986/1014 across the sample versus 1029/971 for consecutive seeds 0-1999. Patch and both fees matched. Neither finished at baseline.
Limits: One sample and fixed scripts do not establish general fairness. Detailed replays grow with sample size and cycles.
Compatibility: Sampled v3 adds optional sampling metadata. Recorded initial states still drive replay.
Tests: 30 focused and 58 full tests passed. Import smoke, diff checks, 2,000 interval checks and 8,000 replay and outcome checks passed.
Next: Compare independent sample batches to measure variation in completion rates at fixed stock.
