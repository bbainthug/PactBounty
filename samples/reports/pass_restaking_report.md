# Restaking Ecosystem Analysis: EigenLayer, Symbiotic, and Karak

## Introduction

Restaking has emerged as one of the most significant innovations in the Ethereum ecosystem over the
past two years. By allowing validators to reuse their staked ETH as cryptoeconomic security for
additional protocols, restaking dramatically expands the utility of capital already committed to
Ethereum's proof-of-stake consensus. This report surveys the three leading restaking protocols —
EigenLayer, Symbiotic, and Karak — evaluating their architecture, risk profiles, and market
positioning as of mid-2024.

The restaking narrative gained momentum after EigenLayer's mainnet launch and has since attracted
billions in total value locked. Understanding the nuances between these platforms is essential for
anyone allocating capital or building on top of restaking infrastructure. This report provides a
structured comparison to inform that analysis.

## Protocol Overview

### EigenLayer

EigenLayer pioneered the restaking concept on Ethereum. Launched by Eigen Labs, it introduced the
notion of Actively Validated Services (AVS) — external protocols that can lease Ethereum's
economic security. Stakers can deposit ETH or liquid staking tokens (LSTs) and opt into one or
more AVS operators.

Key design choices include a modular slashing framework and a marketplace where AVS operators
compete for restaker delegation. As of early 2024, EigenLayer had accumulated over \$10 billion
in restaked assets, making it the dominant player in the space [1].

### Symbiotic

Symbiotic takes a more generalised approach. Rather than being Ethereum-native, Symbiotic supports
arbitrary ERC-20 collateral, allowing protocols outside the Ethereum staking ecosystem to
participate. This design gives Symbiotic flexibility to support a broader range of assets and
networks.

Symbiotic's architecture separates collateral vaults, operator sets, and network registries into
independent modules. This composability is its primary differentiator, though it introduces
additional smart contract complexity [2].

### Karak

Karak positions itself as a multi-chain restaking platform. Its design supports restaking across
multiple networks including Ethereum, Arbitrum, and BSC. Karak's differentiator is its Universal
Staking Framework, which abstracts away chain-specific staking mechanisms.

Early metrics show Karak attracting users who want chain-agnostic exposure to restaking yields
without being tied to a single L1 [3].

## Risk Analysis

Restaking amplifies both yield and risk. The primary risks across all three protocols are:

**Slashing Contagion**: A bug or malicious AVS could trigger cascading slashing events affecting
all stakers who opted into that service. EigenLayer's veto committee provides a first line of
defence, but the mechanism is still relatively untested at scale.

**Smart Contract Risk**: All three protocols rely on complex smart contracts. Symbiotic's modular
design, while flexible, increases the overall attack surface. Audits from reputable firms (Trail
of Bits, Sigma Prime) have been conducted, but audit coverage does not eliminate risk [4].

**Liquidity Risk**: Liquid restaking tokens (LRTs) issued by protocols like Renzo and EtherFi
introduce an additional layer of complexity. If an LRT depegs from its underlying collateral,
it can trigger forced liquidations across DeFi protocols that accept LRTs as collateral.

**Operator Concentration**: A small number of node operators currently handle the majority of
restaked assets. This concentration creates systemic risk if a large operator is slashed or
goes offline.

**Governance Risk**: All three protocols rely on multisig governance or timelocked admin keys
during their early phases. This means a compromised governance key could alter slashing parameters,
upgrade contracts, or drain treasury funds. Decentralised governance through token voting is
planned for later stages but introduces its own coordination challenges and plutocratic dynamics.

**Yield Sustainability**: Restaking yields are currently subsidised by token incentives from
AVS protocols. As these incentives taper, yields will depend on genuine fee revenue from AVS
services. The long-term economics are unproven and participants should not extrapolate current
APYs into perpetuity without accounting for this subsidy dependency.

## Market Comparison

| Protocol   | Collateral      | Chain Support | TVL (approx) | Key Differentiator         |
|------------|-----------------|---------------|--------------|----------------------------|
| EigenLayer | ETH, LSTs       | Ethereum      | \$10B+       | Pioneer, largest AVS set   |
| Symbiotic  | Any ERC-20      | Ethereum      | \$1B+        | Generalised collateral      |
| Karak      | ETH, LSTs, more | Multi-chain   | \$500M+      | Universal Staking Framework |

Renzo and EtherFi have also built significant liquid restaking products on top of EigenLayer,
further deepening the ecosystem. Kelp and Mellow offer alternative LRT strategies targeting
different risk tolerances.

## Conclusion

The restaking space is evolving rapidly. EigenLayer maintains a dominant first-mover position,
but Symbiotic's flexible collateral model and Karak's multi-chain ambitions represent credible
alternatives. The key risks — slashing contagion, smart contract vulnerabilities, and operator
concentration — are non-trivial and should be weighted carefully by any participant.

Investors and builders should monitor AVS adoption rates, slashing incident history, and
regulatory developments closely. The coming 12 months will likely see significant consolidation
as AVS ecosystems mature and real economic security is tested in practice.

## References

[1] EigenLayer Documentation, https://docs.eigenlayer.xyz
[2] Symbiotic Protocol Whitepaper, https://symbiotic.fi/whitepaper
[3] Karak Network Documentation, https://docs.karak.network
[4] Trail of Bits — EigenLayer Audit Report, https://github.com/trailofbits/publications
