# Acceptance and handoff

**Status: INCOMPLETE.** The local prototype and its implemented acceptance suites pass. Sepolia evidence is pending, and the official toolbox brings one upstream transitive prerelease that conflicts with the blueprint's strict dependency-release policy. No public-chain success or full specification completion is inferred from local hashes.

| Acceptance | Local evidence / result | Public status |
|---|---|---|
| Reproducible environment | `clean-setup.json`: isolated Python lock restoration, editable install/import, npm ci, compile and contract tests; exact lockfiles. Direct packages are stable; official toolbox transitively requires aes-js 4.0.0-beta.5 through ethers 6.17.0. Strict no-prerelease policy is not satisfied. | Same versions provided; public RPC/funding unavailable |
| Complete contract | Solidity 0.8.28 compiled, runtime 13,667 bytes; eleven mutation ABI routes, fixed roles and no owner API; `build.log` | Sepolia deployment pending |
| Correct accounting | G1-G5 contract/reference/service checks; G2 collects 7,200 cents and pays 4,800 / 2,400; zero final cash and reservation | Full annual route pending |
| Complete lifecycle | Partial/failed receipt, reserved/failed/full payout, annual freeze, prior debts, 7/8 votes, correction locks and January activation tested | Governance/activation pending |
| Real local application | Seven Streamlit views; AppTest reads all views and submits invalid/valid readings to a real EVM; browser chart review saved as JPEG | Dashboard Sepolia interaction pending |
| Public deployment | Separate random accounts and public funding list prepared; network/bytecode/preflight guards implemented | No configured HTTPS endpoint or faucet funding; no claimed public hash |
| Tests and security | Revised `local-summary.json`: 14 contract + 39 Python tests, zero failures/errors/skips; typed access checks for all writes; new generation controls, monthly automation, payout formula and presenter UI tested | Hardhat's upstream Zod development-tool advisory triaged; public environment not audited |
| Course artifacts | Two schema-validated BPMN processes and SVG/PDF exports, editable five-layer architecture, report draft with 11 verified primary references, security review and demo guide | Report expressly labels pending public evidence |
| User handoff | Localhost app, owned PID record, README start/check/resume commands and redacted scenario exports | Single public resume command provided |

## Material limitations

Meters and euro confirmations are synthetic; permitted oracle/recorder dishonesty remains possible. All demo signers are held by one operator. Votes are public identity ballots. This prototype is not a production custody, meter verification, banking or refund system. The documented upstream build-tool advisory concerns oversized untrusted Zod input; no critical contract/accounting correctness defect is known after the included tests. Optional explorer source verification is manual unless later automated with a configured credential.

The official viem toolbox 5.0.7 depends on ignition-core 3.1.11, ethers 6.17.0 and aes-js 4.0.0-beta.5. The npm registry lists no stable aes-js 4 release; its newest stable line is 3.1.2. A silent downgrade or incompatible cryptographic API override was not applied. The strict release-policy gate needs a compatible upstream stable dependency chain, or an explicit author-approved specification exception. This is separate from successful local functional testing.

## Exact external step

Fill `CEV_SEPOLIA_RPC_URL` in `.local/secrets/sepolia.env` with an HTTPS endpoint for chain 11155111. Obtain faucet test ETH for the thirteen addresses in `evidence/sepolia-pending.json`; private keys are already generated separately from local demo keys. The deployment preflight prints any underfunded address and conservative gas estimate. Do not buy tokens or use mainnet.

Resume from this directory with `scripts/run-sepolia.ps1`. It deploys/validates, runs/resumes G2, submits separately signed ballots promptly, waits for the real deadline and exports evidence. Public writes require inclusion plus a second block before confirmation. Afterward use the dashboard's Sepolia selector to demonstrate a monthly write/read and save actual explorer links. The author must review the report and sign the independent-work/AI declaration personally; nothing is submitted to an instructor or LMS.

## Local service

Open <http://127.0.0.1:8501>. Restart with `scripts/run-local.ps1`; process IDs are in `.local/processes.json`. Startup refuses stale deployment identities instead of silently resetting the node. If the node has intentionally been restarted, explicitly use `-Fresh`, then run the golden demo. All previous manifests and exported evidence remain available.
