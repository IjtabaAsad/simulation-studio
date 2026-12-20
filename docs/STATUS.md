# Current handoff
Branch: feat/opening-priority based on local feat/sample-batches (9894df5).
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. Later branches local only. CI unverified.
Milestone: Shared sweeps and batches report new final blade deliveries and full routes by opening buy order in HTML and priority.csv.
Run: `.\.venv\Scripts\python.exe compare.py --strategy shared --cycles 3 --stock 14 --sample-seeds 1000`.
Result: With nine coins each, the same 1,000 seeds and one final batch of ore, the shop fee gave the opening player 476, 484 and 500 final blades after 1, 3 and 10 cycles respectively.
Limits: Seeded order is observational. Initial stock was 6, 14 and 42 to hold final scarcity fixed. No engine or replay changes.
Tests: 35 focused and 63 full tests passed. Import smoke and diff checks passed. Priority totals verified against 12,000 run ledgers.
Next: Measure how repeated stock shortages affect consecutive missed purchases for each player.
