# Restaking Research Report v2

## Introduction

Restaking is a cryptoeconomic primitive that allows validators and liquid staking token holders
to reuse already-staked ETH as collateral for additional services called Actively Validated
Services (AVS). Crucially, restaking does NOT remove ETH from Ethereum's consensus layer —
the same ETH simultaneously secures Ethereum and any AVS the staker opts into. Slashing
conditions become additive: misbehaviour on an AVS can trigger slashes on top of native
Ethereum staking risk.

EigenLayer pioneered this mechanism on Ethereum mainnet in 2023. Symbiotic and Karak have
since launched with distinct architectural approaches. This report compares all three protocols
across architecture, risk profile, and market position.

## Protocol Comparison

### EigenLayer

EigenLayer supports ETH and liquid staking tokens (LSTs such as stETH and rETH) as collateral.
Operators run AVS-specific software and can be slashed by AVS-defined conditions. A veto
committee (security council) can block slashing during the early phase — a pragmatic safety
mechanism that introduces some centralisation. EigenLayer had accumulated over $10 billion in
TVL by early 2024, making it the dominant protocol [1].

### Symbiotic

Unlike EigenLayer, Symbiotic supports arbitrary ERC-20 tokens as collateral — not just ETH or
LSTs. Its architecture separates vaults, operator sets, and network registries into independent
modules, enabling composable integration. This flexibility comes at the cost of higher smart
contract complexity and a larger attack surface [2].

### Karak

Karak operates as a multi-chain restaking platform supporting Ethereum, Arbitrum, and BNB Chain
through its Universal Staking Framework. This abstraction hides chain-specific mechanics behind
a unified interface but introduces bridge risk for assets restaked across chains [3].

## Risk Analysis

### Slashing Contagion

The primary systemic risk is slashing contagion: a single buggy or compromised AVS can trigger
cascading slashes across all operators who opted into that service. The magnitude depends on
per-AVS slashing parameters and the proportion of total stake delegated to affected operators.

### Operator Concentration

A small number of operators control the majority of EigenLayer TVL. This concentration means
a single operator failure has outsized systemic impact. Decentralisation of the operator set
remains an open challenge.

### LRT Depeg Risk

Liquid Restaking Tokens (LRTs) such as those issued by Renzo and EtherFi represent claims on
restaked positions. An LRT depeg — triggered by a slashing event or market panic — can cascade
through DeFi protocols that accept LRTs as collateral, causing forced liquidations.

### Yield Sustainability

Current restaking APYs include AVS token incentive subsidies that will diminish over time.
Real yields will depend on genuine AVS fee revenue. The economic sustainability of current
yield levels at scale is unproven.

## Market State and Trajectory

EigenLayer reached over $10 billion in TVL within two years of mainnet launch. Symbiotic and
Karak have attracted meaningful TVL as credible alternatives. The AVS ecosystem is nascent —
as of mid-2024, most economic security is still subsidised rather than earned from real
service fees. The coming 12–24 months will test whether AVS fee revenue can sustain current
yield levels as incentive subsidies taper.

## Conclusion

Restaking is a genuinely novel cryptoeconomic primitive with proven demand and meaningful
systemic risks. EigenLayer leads by TVL and AVS ecosystem depth, but Symbiotic's generalised
collateral model and Karak's multi-chain ambitions are credible alternatives. The risks —
slashing contagion, operator concentration, LRT depegs, and yield sustainability — are
non-trivial and require active monitoring by any participant.

## References

[1] EigenLayer Documentation, https://docs.eigenlayer.xyz
[2] Symbiotic Protocol Architecture, https://symbiotic.fi/whitepaper
[3] Karak Network Documentation, https://docs.karak.network
[4] Trail of Bits EigenLayer Audit, https://github.com/trailofbits/publications
