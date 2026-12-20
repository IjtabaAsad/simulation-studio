# Current handoff
Branch: feat/shared-salvage based on local feat/ore-competition (c65b7f6).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. No PR refs seen. Subsequent dependent branches local only. CI unverified.
Milestone: Both players share the shop from the first salvage cycle. Reports track individual actions, completed cycles and routes, joint cycles and new blades.
Run: `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 1 --stock 6`.
Result: With nine coins each and the shop fee, one cycle plus two final blades needs eight ore. Six allow one final blade. With unlimited ore both finish 51 cycles under the shop fee. Patch and treasury each reject one sale in cycle 51.
Limits: Two fixed seeds illustrate priority changes. They do not estimate odds. The minimum varies A's cash only.
Compatibility: Shared v3 uses both players in each command phase and adds per-player metrics. Existing replay commands and engine are unchanged.
Tests: 24 focused and 52 full tests passed. Import smoke, diff checks, seven v1-v3 replay bundles and 2,304 balance checks passed.
Next: Measure how often each player finishes the shared route across a reproducible range of seeds under limited stock.
