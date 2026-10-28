# Evidence index

`local-summary.json` and its command logs are the final automated local acceptance run. `python-tests.xml` is the final JUnit result; all required implemented suites run without skips. `clean-setup.json` and `clean-*.log` document an isolated lockfile rebuild. `bpmn-validation.json` records validation against official OMG schemas. `npm-audit.json` retains the triaged development dependency finding.

`local-golden-<UUID>.json` contains actual local deployment, transaction/event and invariant evidence, including the full annual route. `scenario-g1.json`, `scenario-governance-7.json`, `scenario-governance-8.json` and `scenario-correction.json` provide separate labelled scenarios; their summary is `local-scenarios.json`. UUID namespaces keep unrelated balances separate. `python-integration.xml` is retained from an earlier failed attempt, before race/timeout fixes; it is not the final acceptance result.

`dashboard-energy.jpg` and `dashboard-overview.jpg` are browser review evidence. Screenshots supplement assertions and do not replace them. `sepolia-pending.json` contains funding addresses and external steps, not deployment proof. Local hashes must not be presented as public-testnet hashes. No private salt, key, detailed meter trace or raw signed transaction is included in the public exports.
