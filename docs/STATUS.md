# Current handoff
Branch: feat/seed-sweep based on local feat/shared-salvage (862a8a7).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. No PR refs seen. Subsequent dependent branches local only. CI unverified.
Milestone: Shared strategy supports inclusive seed ranges, a compact HTML report and summary.csv.
Run: `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6 --seeds 0 999`.
Result: With nine coins each, A/B finishes were 419/581 on seeds 0-999 and 610/390 on 1000-1999 for patch and both fees. Neither finished at baseline.
Limits: Consecutive seed results depend on range and do not establish general fairness. Detailed replay size grows with seeds and cycles.
Compatibility: Default seeds and v3 replay schema unchanged.
Tests: 27 focused and 55 full tests passed. Import smoke, diff checks and 8,000 replay and outcome checks passed.
Next: Compare consecutive seeds with a reproducible sample spread across the full 32-bit range.
