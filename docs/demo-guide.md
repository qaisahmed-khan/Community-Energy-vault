# Demonstration guide

## Recommended: simple three-step demo

Open localhost:8501, keep **Simple demo** selected, and click **Start a new demo**. The three tabs keep generation, monthly settlement and yearly payouts separate. A new demo creates a separate contract and preserves prior evidence.

1. **Generate household energy use.** Choose **Clear payout example** for easy numbers, or set H01-H10 individually. Use overall usage, random variation, random seed and winter/summer controls to create different scenarios. Click **Generate household readings**. Say: "These are simulated monthly readings for each household. Each has a 100 kWh monthly allowance."
2. **Settle the months.** Show January's usage, credits and bills. Click **Settle January**; the oracle records readings and the recorder confirms simulated invoice payments. The vault increases only through those confirmed receipts. Click **Settle all remaining months** to complete the year. No manual role switching is needed in this local presenter view.
3. **Final yearly settlement.** Explain the displayed formula: **€72 vault ÷ 360 positive net credits = €0.20 per credit**. H01's 240 credits pay €48; H02's 120 credits pay €24. Click **Finish year and pay households**. The contract reserves exact shares, confirms payouts and closes the year. The final 2027 table remains visible after the live vault is empty.

One credit means one kWh of unused allowance. Negative months offset positive months before annual eligibility is calculated. Only positive annual balances receive money. The displayed per-credit rate is for explanation; the contract computes exact proportional whole-cent shares and allocates remainder cents deterministically.

Try **Mostly high usage** for more bills, **Mostly low usage** for more credits, or **Everyone uses the allowance** with zero variation for no bills/credits. Regenerating preserves settled months. **Adjust this month before settling** changes future inputs. **Blockchain proof → Check the ledger** verifies the results. Advanced tools retains the detailed controls below.

## Advanced demonstration (optional)

1. Start `scripts/run-local.ps1`, open localhost:8501, and show the network/address and trust notice. Explain signed energy credits versus simulated euro cash. Signer selection uses centrally held disposable demo keys.
2. For G1, deploy with `python -m cev.cli deploy --fresh`. On Energy & simulation submit a vector containing `true` or a missing reading and show rejection. Then submit `[100000,100000,100000,100000,100000,100000,145000,100000,100000,100000]` as oracle. H07 has -45 kWh credit and EUR 9.00 due. Select payment recorder; confirm 400 cents. Outstanding becomes 500 cents. Retry the same CLI `--intent` and confirm no new vault effect; the contract independently rejects a duplicate receipt transaction. Do not mix this deployment with G2.
3. Run `python -m cev.cli demo --scenario golden --fresh`. The saved evidence includes twelve monthly settlements, 24 invoice receipts, annual preparation, two payouts and close. Before preparation EUR 72.00 is available; H01 receives EUR 48.00 and H02 EUR 24.00. A failed simulated payout can be shown before successful confirmation by executing the annual steps separately. Reservation remains until confirmation. Final vault/reservation are zero and 2028 is OPEN.
4. For governance use another fresh deployment. `governance-demo --yes 7` rejects. On a separate fresh deployment `governance-demo --yes 8` approves after the chain deadline, settles period zero under v1, activates at period one and settles it under v2. Nonmember/duplicate/late ballots are tested in the contract suite. For corrections show G5 test/evidence and the Governance unpaid-reading correction form.
5. Open Audit & exports. Reconcile; inspect transaction hashes and events, historical rules and exported JSON/CSV. Show `evidence/local-summary.json` and actual test logs. Public-testnet explorer links may only be shown after `run-sepolia.ps1` produces real confirmed evidence. Current public status is pending RPC configuration/faucet funding, not an inferred deployment.

The deterministic hourly simulation is synthetic and idealized. GOLDEN_FIXTURE vectors test accounting and do not claim physical provenance. Figures under `docs/` summarize the implemented route.
