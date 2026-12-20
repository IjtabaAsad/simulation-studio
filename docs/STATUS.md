# Current handoff
Branch: feat/ore-competition based on local feat/starting-cash (db2ef97).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. No PR refs seen. Subsequent dependent branches local only. CI unverified.
Milestone: B joins the final blade purchase after A runs the mixed route. Two seeds test both settlement orders in each scenario.
Run: `.\.venv\Scripts\python.exe compare.py --strategy competition --cycles 1 --stock 4`.
Result: With nine coins each and four ore, the shop fee gives the blade to the first buyer. Baseline A has seven coins so B wins both orders. With six ore both get blades under the shop fee.
Limits: Fixed orders demonstrate sensitivity to priority. They do not estimate odds. B waits until the final purchase.
Compatibility: Competition uses v3 with eight runs, two-actor final commands and actor-specific metrics. No engine changes.
Tests: 19 focused and 47 full tests passed. Import smoke, diff checks, five v1-v3 replay bundles and 1,792 balance checks passed.
Next: Compare blade access when both players participate from the first salvage cycle.
