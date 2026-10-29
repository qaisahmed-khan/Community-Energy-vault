# Implementation documentation

## 1. Overview and use case

User revision, 29 October 2026: the default client is now a three-step presenter flow (generate household use, settle months, final yearly payouts). Each household's base use, scenario preset, overall scale, monthly variation, seed and seasonal profile are adjustable. The user confirmed that generation means synthetic monthly usage and that credits remain allowance minus use. `src/cev/demo.py` creates labelled `DEMO_GENERATOR` monthly readings; these make no hourly physical-provenance claim. The existing `SIMULATOR` and `GOLDEN_FIXTURE` sources remain available in Advanced tools.

Community Energy Vault implements ten household energy accounts and a simulated euro vault. H01-H10 are permanent identities. January 2027 is period zero. Each household receives a monthly 100,000 Wh allowance; excess community energy use is billed at 20 cents/kWh. Signed annual credits and euro cash are distinct ledgers. Only confirmed, capped invoice receipts increase vault cash.

The oracle and recorder are trusted sources. The contract verifies who submitted a statement and how it affects accounting; it does not establish the physical or banking truth of the statement. No public write can set an arbitrary balance, rotate a role or override a household vote.

## 2. BPMN as-is/to-be and blockchain fit

`process.bpmn` contains a labelled centralized comparison process and the implemented process, with start/end events, tasks, lanes, exclusive gateways and sequence flows. `process.svg` and `process.pdf` are presentation exports. A central manager can perform the same calculations more cheaply; a chain adds a shared execution record and enforceable signer/period restrictions. The benefit is strongest where participants want verifiable application of common rules. Trusted meter and payment inputs, shared demo custody and public metadata limit the decentralization claim. Public consensus does not validate a meter.

## 3. Five layers and design patterns

The required order is client, application/API, consensus, ledger, nodes/network. `architecture.mmd`, `.svg` and `.pdf` describe the implementation. Streamlit is the client. Python services, web3.py and Solidity form the application layer. Local Hardhat mining supports development; the public path selects Sepolia. Contract storage/events form the authoritative ledger; SQLite holds private evidence and rebuildable projections. JSON-RPC nodes provide network access. Households are clients, never validators.

The oracle pattern links simulated meter/receipt inputs to the contract. Conditional release reserves an annual pool before full payout confirmations. Off-chain storage with an on-chain salted commitment retains hourly traces privately. Credits are non-transferable accounting entries, not tokens. Governance is application policy, separate from consensus.

## 4. Setup, versions and commands

Node 24.22.1 and Python 3.12.14 were available during implementation. Direct Node packages are stable and pinned in `package.json` and `package-lock.json`; Python packages in `requirements.lock`. The required official toolbox transitively pulls aes-js 4.0.0-beta.5 through ethers; no stable v4 is published. This conflicts with the brief's strict no-prerelease policy and remains a recorded acceptance exception, not a claim of full compliance. Solidity is exactly 0.8.28, optimizer 200 runs, EVM paris, viaIR enabled. Initial compiler download requires network access. Runtime bytecode is 13,667 bytes against the 24,576-byte limit.

Follow README quick start. `bootstrap.ps1` restores locks, installs the Python package and compiles/exports ABI. `run-local.ps1` starts hidden project-owned helpers, records PIDs, rejects an unrelated listener on 8545 and validates deployment code/block identity. `-Fresh` creates a deployment namespace without changing an existing contract. `check.ps1` runs all implemented suites and a fresh G2. The CLI provides doctor, deploy, demo, verify, simulate, settle-month, pay, annual-prepare, annual-payouts, annual-close, governance-demo and export.

On this host pip downloads, compiler cache access and local sockets required explicit sandbox escalation. These are execution-environment constraints, not application permission bypasses. POSIX startup is provided with a separately started node; Windows is the primary supported path.

## 5. Code walkthrough

`contracts/CommunityEnergyVault.sol` validates thirteen distinct constructor identities. Eleven business mutation routes cover settlement, receipts, annual preparation/payout/finish and proposal/vote/finalize/activate/correction. All accounting writes are nonpayable. Solidity checked integer arithmetic computes charges and allocations independently of Python previews. Each period settles all ten outcomes atomically. Annual weights use positive signed net credits without deducting outstanding invoices. Largest remainders distribute every eligible cent with index-order ties.

Rule proposals capture a base version and future effective period. At least eight member approvals and the full 120 seconds are required. The due-period barrier prevents settlement from skipping activation. A correction locks its unpaid current-year invoice and annual preparation until rejection/execution; the original month's rule drives recalculation. Original batch commitments persist.

`accounting.py` is a separate integer reference model. `simulator.py` uses PCG64 seed 150, chronological UTC hours, the fixed demand factors and solar curve, and ideal bounded battery dispatch. It validates energy conservation, allocation totals and continuity. `models.py` rejects boolean/fractional readings and malformed household sets.

`chain.py` checks network, ABI, runtime and deployment checkpoint. It persists an intent before signing, uses pending nonces under a process-safe lock, saves the signed hash/raw payload privately before broadcast, checks receipt status and supports rebroadcast/reconciliation of the same signed transaction. Confirmed-intent reuse checks its block hash. `service.py` commits canonical salted batches, indexes bounded event ranges, rebuilds projections and reconciles cash, invoices, credits, weights and payouts. A separate process-safe commitment lock prevents two simultaneous submissions from generating conflicting hashes for one request.

`storage.py` uses SQLite transactions with migration backups. Every business record is namespaced by deployment UUID. `app/Home.py` chooses Simple demo or Advanced tools. `demo_ui.py` presents household generation controls, monthly credit/bill previews and automatic local role selection. `app/advanced.py` preserves the seven original views and explicit signer controls. `presentation.py` derives the exact yearly credit value from immutable snapshots after preparation, so final figures remain visible after payout. All financial truth remains contract-backed; mutations are not cached.

## 6. Actual tests and rerun steps

Contract tests run on real Hardhat EVM instances through viem and the Node test runner. The suite contains fourteen cases, including authorization checks for all eleven routes, G1-G5, exact deadline voting, duplicate payments/payouts, retained funds, old debts, historical-version corrections and January activation across annual close. The revised Python suite contains 39 tests: the original 30 plus nine presenter/generation/yearly-summary/UI cases. These verify repeatable generation controls, preserved settled months, complete payout, exact displayed credit value, zero-positive-credit behavior and monthly retry after a receipt timeout. Use `evidence/local-summary.json` and `python-tests.xml` as the authoritative final record. Seven upstream Streamlit/Pandas chart deprecation warnings do not indicate test failures.

Run `scripts/check.ps1`. Logs retain each command and a nonzero exit code fails the check. Golden exports contain actual local hashes and events. These hashes are local evidence and must never be described as Sepolia evidence. Browser visual review and the public-network acceptance status are tracked separately in `acceptance.md`.

## 7. Five-column security self-review

See `security-review.md`, whose columns are asset, threat, likelihood, impact and mitigation. Priority, status and test references appear inside the mitigation cell. This is a source-level self-review, not an independent audit. Trusted input honesty and shared custody are declared limitations.

## 8. Deviations and remaining work

The default three-step demo is a user-authorized simplification. Its local-only presenter service automatically uses the distinct oracle, recorder and keeper keys; no contract authorization rule is removed. Monthly settlement and each invoice collection remain separate real transactions and resume with stable intent IDs after a failure. Original detailed views live in `app/advanced.py`. viaIR remains enabled; no contract change or new deployment ABI is required by this UI revision.

SQLite migrations now back up the database before version two adds persistent browser request records. Public money/credit projection and argument values use decimal strings; canonical commitment JSON retains its defined numeric schema. Typed contract error selectors are mapped to safe names, with an error-category fallback. Browser requests persist across reconnects until an explicit new-request action. Public explorer source verification is not automated; no explorer credential is configured. Demo keys are in ignored local storage, not a production hardware keystore. Sepolia acceptance and its required external steps are recorded in `acceptance.md`. No scientific or professor approval is claimed.
