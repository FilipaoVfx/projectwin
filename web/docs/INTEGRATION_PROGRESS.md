# Progress: docs/superpowers/plans/2026-11-28-pulso-api.md
Baseline frontend: 30/30 tests. Baseline backend: 49/49 tests.
Backend unmodified; optional MCP and Anthropic packages unavailable in this environment, not required for simulated test mode.
Pre-flight: Gateway view contracts feed all pages. Keep DemoBank branch untouched.

Ruling: USDT view totals retain 6 decimal places per existing currency contract; corrected test expectation, not numerical behavior.

Source SHA256 projectwin-main.zip: 6a4e8737ca31ef6d3ac5f8e0ca024678c5431b21291481dd96024efd1ac340ec

Source SHA256 belo-life-frontend.zip: 024b0accd08cf50e5bbeb0294c33a773ce390bf5edcb896d13037e8799d8f760

Tasks 1-3: complete for the documented frontend integration scope.
Verification: 64 frontend tests; 49 unchanged backend tests; browser suites 3 + 16 + 2 + 1 + 11 checks, all passing.
Review: internal, no independent subagent available. Native browser network restricted; real FastAPI HTTP bridge used and disclosed in QA.md.
Rulings: backend sub-cent balances use exact 18-place ledger comparison; user input precision remains unchanged. Recheck server mode before every write. Slow GET responses must preserve active modal input. Capture endpoints differ: text is previewed, invoice success already persists.
Known boundaries: single connected bank account, custodial group books, no native CORS/OAuth/IA/MCP integration verification. No server changes.
