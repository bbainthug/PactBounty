# Restaking Reference Brief — PactBounty Acceptance Package

## Task Brief

Evaluate a research report on the Restaking ecosystem. The report must demonstrate genuine
understanding of restaking mechanics, substantive comparison of at least two protocols, concrete
risk analysis, and clear use of cited sources.

### Core Questions the Report Must Answer

1. **Mechanism**: What is restaking and how does it extend cryptoeconomic security to new services?
2. **Protocols**: How do EigenLayer, Symbiotic, and/or Karak differ in architecture and design?
3. **Risks**: What are the specific, concrete risks (not generic statements)?
4. **Market**: What is the current state and trajectory of the restaking market?

## Key Facts (Ground Truth)

### Restaking Mechanics
- Restaking allows validators to reuse already-staked ETH (or LSTs) as collateral for additional
  services, called Actively Validated Services (AVS) on EigenLayer.
- Slashing conditions from AVS participation are additive to native Ethereum slashing risk.
- Restaking does NOT remove ETH from the consensus layer; the same ETH secures both.
- Liquid Restaking Tokens (LRTs) represent claims on restaked positions and introduce secondary
  liquidity and depeg risks.

### Protocol Facts

**EigenLayer**
- Developed by Eigen Labs; first restaking protocol on Ethereum mainnet.
- Supports ETH and liquid staking tokens (LSTs) as collateral.
- AVS operators run additional software and can be slashed by AVS-specific conditions.
- Has a veto committee (security council) that can block slashing during early phases.
- TVL exceeded $10 billion in 2024.

**Symbiotic**
- Supports arbitrary ERC-20 tokens as collateral — not limited to ETH or LSTs.
- Architecture separates vaults, operator sets, and network registries into independent modules.
- More composable than EigenLayer but with higher smart contract complexity.
- Backed by Paradigm and Cyber Fund.

**Karak**
- Multi-chain restaking platform supporting Ethereum, Arbitrum, BNB Chain.
- Universal Staking Framework abstracts chain-specific staking mechanics.
- Introduces bridge risk for cross-chain restaked assets.

**Babylon**
- Extends restaking to Bitcoin using Bitcoin-native staking with slashing via covenant scripts.
- Does not require wrapping BTC; uses timelock contracts on Bitcoin L1.

### Known Risks (Concrete)
1. **Slashing contagion**: A compromised or buggy AVS can slash all delegators to that operator.
2. **Operator concentration**: Top 5 operators control majority of EigenLayer TVL.
3. **Smart contract risk**: Complexity of strategy contracts, EigenPods, and vault modules.
4. **LRT depeg**: If an LRT depegs, DeFi protocols using it as collateral face cascading liquidations.
5. **Yield sustainability**: Current APYs include AVS token incentives that will diminish over time.
6. **Governance risk**: Admin keys and multisigs can modify slashing parameters during early phases.
7. **Bridge risk**: Karak's multi-chain model requires trust in cross-chain bridges.

### Known Conflicts to Flag
- Claiming restaking "removes ETH from Ethereum consensus" is INCORRECT.
- Claiming EigenLayer supports arbitrary ERC-20 tokens is INCORRECT (that is Symbiotic).
- Claiming Babylon wraps BTC is INCORRECT.
- Claiming all restaking protocols require ETH as collateral is INCORRECT (Symbiotic accepts any ERC-20).
- Claiming there is no slashing risk on EigenLayer is INCORRECT.
