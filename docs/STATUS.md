# Current handoff
Branch: feat/normal-trading, based on unmerged feat/shop-salvage-fee (a951082).
GitHub: main at 4429dbb, shop branch verified, no PR refs found. CI unverified. New work local only.
Milestone: Economy Lab compares direct ore resale across all four fee scenarios.
Run: `.\.venv\Scripts\python.exe compare.py --strategy trade`. Default remains salvage.
Result: All four complete 1/3 trades. A pays 8, receives 6 and cannot buy again with 7. Shop ends at 102. Shop fee adds zero cost versus the patch.
Limits: Direct resale never triggers salvage. Other progression paths and adoption remain untested.
Compatibility: Replay v2 adds optional strategy metadata. Recorded commands still drive playback.
Tests: 8 focused and 36 full tests passed, including replay checks. Import smoke and diff checks passed.
Next: Test a mixed route where A crafts and keeps a blade after a salvage cycle, comparing affordability under the patch and shop fee.
