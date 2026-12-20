# Current handoff
Branch: feat/shop-salvage-fee. Check Git and PR state before starting another feature.
Milestone: Economy Lab compares baseline, patch, treasury fee and shop fee in equal scripted runs.
Result: Over three attempts A nets -2, +3, 0 and 0. The shop ends at 102, 97, 97 and 100.
Stress check: The shop fee preserves A's 9 and the shop's 100 for 101 cycles with unlimited ore. The patch and treasury fee fail sale 101.
Limits: Finite stock still blocks purchases. Normal progression and adoption are untested.
Compatibility: Treasury remains the default for old saves. Export v2 records the recipient and four scenarios.
Run: `.\.venv\Scripts\python.exe compare.py --cycles 101` creates new local HTML, CSV and JSON reports.
Tests: `.\.venv\Scripts\python.exe -m unittest discover -s tests` passed 34 tests. Import smoke and v1/v2 replay checks passed.
Next: Compare the shop fee against a normal trading strategy to check for unintended progression costs.
