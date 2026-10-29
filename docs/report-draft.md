# Transparent community-energy accounting with identity-based rule governance

**Unsigned draft for author review, 28 October 2026.** This text describes a prototype and separates actual local results from pending public-network evaluation.

## Abstract

Community energy accounts combine meter observations, household obligations and shared annual distributions. This prototype investigates whether an EVM contract can enforce consistent accounting and eight-of-ten governance when meter and payment sources remain trusted. A fixed ten-member contract calculates integer Wh credits and euro-cent invoices, accepts capped simulated receipts, reserves annual proportional payouts and activates approved future rules. Python supplies deterministic simulation and a durable transaction service; Streamlit exposes the workflow. A real local EVM run collected 7,200 cents and allocated 4,800 and 2,400 cents exactly. The revised prototype passes fourteen contract and thirty-nine Python/UI tests. Public Sepolia deployment is pending, and an upstream transitive prerelease conflicts with the strict dependency policy. Full specification acceptance is therefore incomplete. The evidence supports local policy enforcement, not truthful physical metering, independent custody or production readiness.

## 1. Introduction and research question

Shared-energy arrangements need understandable rules for monthly use, arrears and year-end money. A centralized ledger can perform these calculations, but participants must trust its administrator to apply them consistently. Smart contracts offer a reproducible execution record while still depending on off-chain observations. The research question is: **How effectively can a smart contract enforce transparent community energy accounting and eight-of-ten rule governance while meter and payment inputs remain trusted?**

The contribution is a reproducible prototype with deterministic accounting fixtures, signer restrictions, lifecycle locks and machine-readable transaction evidence. The evaluation compares implemented behavior with a separate Python integer reference, rather than interpreting dashboard screenshots as proof of correctness.

## 2. Background

Hardhat supplies local EVM execution, Solidity compilation and a Node test runner/viem workflow [1], [2]. web3.py documents build/sign/send transaction APIs and receipt handling [3], [4]. Ethereum's network documentation distinguishes application testnets and their purposes [5]. Household governance in this prototype is application logic, not an alternative consensus protocol.

Streamlit provides form widgets and application testing [6], [7]. SQLite transactions support durable local records [8]. Hypothesis provides generated test cases that can expose boundary failures beyond hand-selected fixtures [9]. BPMN supplies a standardized notation for comparing centralized and contract-mediated processes [10]. NumPy's PCG64 generator supplies a defined pseudorandom engine for reproducible simulation [11].

## 3. Concept and method

The design fixes ten households and separate oracle, payment-recorder and keeper accounts. All thirteen addresses must be distinct. The deployer retains no administrator authority. Meter outcomes are integer Wh; money is simulated integer cents. Monthly charges equal `(max(use-allowance,0)*tariff+500)//1000`. Annual weights equal positive signed net credits; unpaid invoices do not reduce those weights. Largest remainders allocate a positive eligible pool exactly, with household-index ties.

The research method is constructive implementation followed by deterministic scenarios and property tests. G1 tests a 145 kWh household with a 900-cent charge and a 400-cent partial receipt. G2 repeats a ten-value vector over twelve months. G3 tests rounding and zero cases. G4 compares seven versus eight approvals and future activation. G5 corrects an unpaid reading using its original rule. The hourly simulator is a synthetic, ideal-efficiency energy balance, not a calibrated engineering model.

## 4. Implementation

The five required layers are client, application/API, consensus, ledger and nodes/network. Streamlit invokes Python services; web3.py signs transactions; the non-upgradeable Solidity contract computes authoritative results. Contract events and storage form the shared ledger; local SQLite projections are reconstructible. The selected public network is Sepolia [5], although the current verified execution is local.

Salted canonical input commitments link private meter evidence to a public monthly hash. A durable intent is stored before signing, and its signed hash is persisted before broadcast. Request IDs and contract-level duplicate guards prevent a retried receipt from increasing cash twice. Pending nonces and process-safe locks serialize signers. Corrections freeze the target invoice; annual preparation freezes new receipts until the next year opens. All business functions are nonpayable and no ETH or token represents the euro vault.

## 5. Evaluation

The expanded contract suite contains fourteen Node-test cases covering all eleven mutation authorization checks plus accounting/lifecycle/governance scenarios. The revised Python suite contains 39 tests, including generated integer/physics properties, a full real-service G2, failed-broadcast/receipt-timeout recovery, checkpoint rollback, deployment isolation, concurrent receipt/payout recovery and three Streamlit AppTest tests. Nine cases were added for the 29 October household controls and presenter revision. These are test-case counts, not a count of every generated Hypothesis example. The exact final pass counts and command exit codes are retained in `local-summary.json` and the XML/log evidence.

G2 produced signed annual credits `[240000,120000,0,-120000,-240000,0,0,0,0,0]` Wh. Confirmed receipts totaled 7,200 cents; allocations were 4,800 to H01 and 2,400 to H02. The first payout leaves 2,400 cents of vault/reservation; both confirmations leave zero. Closing preserves 2027 and opens 2028. Reconciliation checks cash conservation, capped invoices, monthly charge arithmetic, annual credit sums, largest-remainder shares and payout totals.

Testing found a simultaneous-request commitment race. Two threads could generate different salted hashes for the same intent before acquiring the transaction lock. A separate process-safe commitment lock corrected this; the concurrent retry test passed afterward. An authorization assertion also needed to recognize viem's custom-error selector representation. A standalone CLI governance demonstration exposed a tuple-index error between the effective-period and correction-period fields. The mapping was fixed and accepted/rejected CLI routes plus resumption were added to the suite. These observations show why real integration and demonstration checks add evidence beyond a static UI.

The deployed runtime compiled to 13,667 bytes using Solidity 0.8.28, optimizer 200, viaIR and EVM paris. No throughput, real energy savings, public-testnet latency or independent human governance results were measured. Sepolia has no confirmed deployment evidence yet. The strict acceptance gaps in `acceptance.md` remain part of the evaluation outcome.

## 6. Discussion and conclusion

The available evidence demonstrates deterministic local enforcement of the tested accounting, role and governance policies. The public execution claim remains untested until funded Sepolia transactions and dashboard interaction are recorded. A contract cannot distinguish a truthful oracle from a permitted dishonest one. A recorder can falsely confirm a payment within an existing invoice cap. Holding all demo keys centrally proves distinct technical signers, not independent participant decisions.

Public monthly outcomes and ballots create transparency and privacy costs. Private salts reduce simple commitment guessing but do not hide outcomes already recorded on chain. The ideal battery and synthetic demand model do not establish engineering feasibility. A centralized comparison can provide the same arithmetic without consensus costs; the blockchain contribution lies in shared, inspectable restrictions and history.

Future research should evaluate independent key custody, independently measured inputs, participant usability and realistic dispute/refund handling. Those extensions were excluded from this version and are not implemented results. The prototype supports the research question only within the tested local boundaries; it is not evidence of production readiness.

## References

[1] Nomic Foundation, "Getting started with Hardhat 3," official documentation. https://hardhat.org/docs/getting-started (accessed 28 Oct. 2026).

[2] Nomic Foundation, "Configuration," official documentation. https://hardhat.org/docs/reference/configuration (accessed 28 Oct. 2026).

[3] web3.py, "Transactions," official documentation. https://web3py.readthedocs.io/en/stable/transactions.html (accessed 28 Oct. 2026).

[4] web3.py, "web3.eth API," official documentation. https://web3py.readthedocs.io/en/stable/web3.eth.html (accessed 28 Oct. 2026).

[5] Ethereum.org, "Networks," developer documentation. https://ethereum.org/developers/docs/networks/ (accessed 28 Oct. 2026).

[6] Streamlit, "Widget behavior," official documentation. https://docs.streamlit.io/develop/concepts/architecture/widget-behavior (accessed 28 Oct. 2026).

[7] Streamlit, "App testing," official documentation. https://docs.streamlit.io/develop/api-reference/app-testing (accessed 28 Oct. 2026).

[8] SQLite, "Atomic Commit In SQLite," official documentation. https://www.sqlite.org/atomiccommit.html (accessed 28 Oct. 2026).

[9] Hypothesis, "Hypothesis documentation," official documentation. https://hypothesis.readthedocs.io/en/latest/ (accessed 28 Oct. 2026).

[10] Object Management Group, "Business Process Model and Notation, Version 2.0.2," specification. https://www.omg.org/spec/BPMN/2.0.2/ (accessed 28 Oct. 2026).

[11] NumPy, "Permuted congruential generator (64-bit, PCG64)," official documentation. https://numpy.org/doc/stable/reference/random/bit_generators/pcg64.html (accessed 28 Oct. 2026).

## Appendix: independent-work and AI-use declaration template

Author: ____________________  Course: ____________________  Date: ____________________

I have reviewed the source, experiments, references and limitations, can explain the submitted work, and have disclosed the AI tools and assistance used according to my institution's rules. My description of independent contributions and AI assistance is: ____________________.

Signature (author only): ____________________

This is an unsigned template. No authorship, personal understanding, institutional compliance, instructor approval or submission is asserted by this draft.
