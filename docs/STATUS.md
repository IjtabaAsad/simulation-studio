# Current handoff
Branch: feat/sample-batches based on local feat/stratified-seeds (0b51b2a).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. Later branches local only. CI unverified.
Milestone: Shared sampling supports repeatable batches, linked v3 reports, aggregate CSV and between-batch variation.
Run: `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --sample-seeds 2000 --batches 10`.
Result: At nine coins each, patch and both fees gave A 10,067 and B 9,933 finishes per 20,000 runs. A ranged from 48.25% to 52.20%. Sample standard deviation was 1.15 percentage points. Baseline had no finishes.
Limits: Fixed scripts and conditions do not establish general fairness. Full batch replays use substantial disk space.
Tests: 32 focused and 60 full tests passed. Import smoke, diff checks, 80,000 replay and outcome checks passed. Aggregate percentages verified against counts.
Next: Test how the first buyer's priority relates to final blade access across multiple salvage cycles.
