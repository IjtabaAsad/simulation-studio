# Economy Lab handoff
Branch: feat/stock-shortages based on feat/opening-priority (184cb86). The phase is complete locally.
Results: See [Economy Lab findings](ECONOMY_LAB.md). With one fresh batch each round, at least one player missed five consecutive purchases in 232 of 1,000 runs. Two runs had ten consecutive misses.
Limits: The ten-round experiment uses the shop fee, fixed commands and one external two-ore restock per round. Reproduce with seed and round count.
Verification: 4 focused and 67 full tests passed. Import smoke and whitespace checks passed. All 10,000 purchases and streaks matched an independent scheduler calculation.
GitHub: Last check showed main at 4429dbb and feat/shop-salvage-fee at a951082. Later dependent commits are local. CI unverified.
Next: Review the combined phase diff against main and obtain approval for GitHub integration before starting another phase.
