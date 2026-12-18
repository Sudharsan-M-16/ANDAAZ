# ADR 0001: Local deterministic harness

Keep domain contracts in src/andaaz without infrastructure imports. Future adapters must sit outside contracts. React is a separate frontend with no cloud credentials. Default verification performs no network calls or inference. Network audits are explicit and must fail on unavailable services. Evaluation and release remain blocked until real product criteria and evidence exist. Cache only deterministic architecture results using content hashes of inputs and checker; never cache audits, evaluation or release decisions.
