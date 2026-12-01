# Community Energy Vault

## Public project overview

**Community Energy Vault** is an academic proof of concept for transparent energy-credit accounting in a community of ten households. It simulates monthly consumption, calculates charges and credits, records simulated euro receipts, distributes eligible annual payouts, and demonstrates an eight-of-ten governance rule.

**This repository is public source code, not a hosted website.** To interact with the dashboard, run the application locally using the Windows setup instructions below. Publishing the GitHub repository does not expose a live dashboard.

**Current implementation:** Python + Streamlit + SQLite, with Solidity smart contracts on a local Hardhat/EVM blockchain. The public Sepolia deployment is **not yet complete**. This checked-in codebase is **not** an Algorand implementation.

### See the project without installing anything

- [Dashboard preview](evidence/dashboard-overview.jpg) and [year-end settlement preview](evidence/simple-yearly-settlement.jpg)
- [Architecture diagram (PDF)](docs/architecture.pdf) and [business-process diagram (PDF)](docs/process.pdf)
- [Presentation walkthrough](docs/demo-guide.md) and [implementation documentation](docs/documentation.md)
- [Acceptance status and remaining work](docs/acceptance.md)
- [Recorded local test results](evidence/local-summary.json) and [security limitations](docs/security-review.md)

![Locally running Community Energy Vault dashboard](evidence/dashboard-overview.jpg)

**Demonstration boundaries:** All household usage and euro collections are simulated. No real electricity, bank funds, ETH, or tokens are transferred. Fine-grained meter truth and receipt authenticity remain trusted inputs; ballots are not permanently anonymous. The evidence in this repository demonstrates the local prototype, **not** a verified public-chain deployment or production security audit.

To share this project, send the repository link:
https://github.com/qaisahmed-khan/Community-Energy-vault

Ten fixed households share simulated community energy. A non-upgradeable Solidity contract calculates invoices, tracks confirmed simulated euro receipts, reserves proportional annual payouts and enforces eight-of-ten governance. It never transfers euros, ETH or tokens.

Status: **INCOMPLETE** under strict original-blueprint acceptance. The revised local prototype passes 14 contract + 39 Python/UI tests. Sepolia RPC/funding/evidence and the documented upstream transitive-prerelease policy exception remain unresolved; see `docs/acceptance.md`.

## Start on Windows

Install Node 24 (including npm) and Python 3.12+. From this directory:

```powershell
.\scripts\bootstrap.ps1
.\scripts\run-local.ps1
```

Open <http://127.0.0.1:8501>. Startup preserves the current deployment and checks the project-owned node. An explicit `-Fresh` creates a separate deployment, retaining existing manifests and evidence. Disposable Hardhat development keys are used only locally.

## Simple presentation: no terminal commands after startup

The app opens in **Simple demo**, with three tabs. Use **Start a new demo** for a separate clean 2027 contract, then:

1. Choose **Clear payout example** (or adjust H01-H10, usage scale, monthly variation, seed and seasonal usage). Click **Generate household readings**.
2. Click **Settle January** to explain one month, then **Settle all remaining months**. Each action calculates credits/bills on chain and records simulated invoice collections with the proper separate signer.
3. Click **Finish year and pay households**. The final table stays on 2027 and shows each household's credits, share, payout and payment status.

The clear example gives **€72 ÷ 360 positive credits = €0.20 per credit**. H01 has 240 credits and gets €48; H02 has 120 and gets €24. One displayed credit is one kWh. Credits still mean allowance minus use, netted over the year. Whole-cent allocation uses exact proportions and largest remainders.

Generation controls create synthetic monthly **usage**, not household solar output or an hourly physics model. Settled months are locked; regeneration affects only future months. You can edit an unsettled month's readings. Zero positive credits means no distribution and retained vault cash. **Advanced tools** retains the original seven views, role selectors and governance controls.

```powershell
.\.venv\Scripts\Activate.ps1
python -m cev.cli doctor
python -m cev.cli demo --network local --scenario golden --fresh
python -m cev.cli verify
.\scripts\check.ps1
```

`check.ps1` compiles, runs contract/Python/property/integration/AppTest checks, creates a fresh G2 demonstration and saves `evidence/local-summary.json`. It returns nonzero on failure. Use `scripts/stop-local.ps1` to stop only verified project-owned helpers. Never delete `.local` to resolve a timeout: it contains recovery material and private commitments.

## Exact examples

```powershell
python -m cev.cli settle-month --period 0 --use-wh '[100000,100000,100000,100000,100000,100000,145000,100000,100000,100000]' --intent g1-month
python -m cev.cli pay --period 0 --household 6 --amount 400 --intent g1-partial
python -m cev.cli simulate --year 2027 --seed 150
python -m cev.cli annual-prepare --year 2027
python -m cev.cli annual-payouts --year 2027 --household 0
python -m cev.cli annual-close --year 2027
python -m cev.cli governance-demo --yes 8
python -m cev.cli export --output evidence/export.json
```

G1 examples need a new deployment; G2 uses its own fresh deployment. `--help` documents every command. Use the same `--intent` to retry a business request. A changed payload needs a new explicit intent. A failed simulated payment or payout never submits a transaction.

## Sepolia

Public completion is pending. Separate random public-demo accounts and public funding addresses are in `evidence/sepolia-pending.json`. Keys are private under `.local/secrets`; never publish them.

Set `CEV_SEPOLIA_RPC_URL` in `.local/secrets/sepolia.env` to an HTTPS Sepolia endpoint; obtain faucet test ETH for the thirteen addresses. Run:

```powershell
.\scripts\run-sepolia.ps1
```

This checks chain 11155111 and estimated gas balances, deploys the tested bytecode, resumes G2 and waits for the real governance deadline. No mainnet fallback or token purchase is implemented. Dashboard interaction on Sepolia still needs to be demonstrated after funding. Optional source verification with explorer credentials is not yet automated.

## Evidence and reading

- `evidence/local-summary.json`: actual verification run, counts and contract manifest.
- `evidence/local-golden-*.json`: confirmed local transaction hashes, decoded events and reconciliation.
- `docs/documentation.md`: architecture, setup, code walkthrough and deviations.
- `docs/security-review.md`: triaged five-column review.
- `docs/report-draft.md`: evidence-based scientific draft with verified primary references.
- `docs/demo-guide.md`: presentation sequence and exact expected numbers.
- `docs/acceptance.md`: honest acceptance matrix and remaining work.

Fine-grained synthetic meter traces, salts, signed transactions and keys stay private. On-chain household outcomes and ballots are public. Demonstrator custody does not establish independent household consent. This is a teaching prototype, not a calibrated energy model or production payment system.
