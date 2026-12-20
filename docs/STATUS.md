# Current handoff
Goal: Economy Lab compares a game economy before a patch, after it and after a remedy.
Stage: The local headless Python engine runs the two-agent, one-recipe reference scenarios.
API: Use World, step and run from studio.economy. README.md includes a PowerShell comparison.
First cycle: Agent A ends with 7 coins at baseline, 10 after the patch and 9 with a one-coin fee.
Verified: Rejections, stock conflicts, JSON checkpoint replay, independent fee branches and pending job terms.
Report: `.\.venv\Scripts\python.exe compare.py` creates a new local HTML, CSV and JSON comparison in reports/.
Default horizon: 3 attempts over 12 ticks. A's net changes are -2, +3 and 0. The shop ends at 102, 97 and 97.
Finding: The fee removes A's gain but still drains the shop. Baseline cannot afford the second purchase.
Tests: `.\.venv\Scripts\python.exe -m unittest discover -s tests -v` passed 31 tests including export replay and rejection reasons.
Smoke: `.\.venv\Scripts\python.exe tests\test_imports.py` passed. pytest is unavailable locally.
Scope: Scripted synthetic runs with trusted inputs. Normal progression and player adoption are untested.
Next: Compare a fee paid directly to the shop with the treasury fee and test both against the shop's liquidity limit.
