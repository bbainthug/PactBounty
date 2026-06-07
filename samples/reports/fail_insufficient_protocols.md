# Restaking Report: A Single Protocol Study

## Introduction

This report examines EigenLayer as a restaking primitive. Restaking allows validators to reuse
their staked ETH as colloateral for additional protocols. EigenLayer introduced this concept and
has become the dominant player in the space with over ten billion dollars in total value locked.

The protocol's Actively Validated Services framework allows external services to lease Ethereum's
economic security without bootstrapping their own validator sets from scratch. This is a powerful
primitive that reduces the cost of launching new decentralised infrastructure.

## Protocol

EigenLayer operates through a delegation model. Stakers deposit ETH or liquid staking tokens
and delegate to operators who run AVS software. Operators earn fees from AVS protocols and share
a portion with delegators.

The EigenPod mechanism allows native ETH stakers to participate directly. For liquid staking token
holders, strategy contracts handle the restaking mechanics. The system is non-custodial.

## Risk Analysis

EigenLayer introduces slashing risk beyond native Ethereum staking. If an operator misbehaves
on an AVS, a portion of their delegated stake can be slashed. The magnitude of slashing depends
on each AVS's slashing parameters.

Smart contract risk is material. The contracts are complex and despite multiple audits a zero-day
vulnerability could result in significant losses. The veto committee provides a safety mechanism
but adds centralisation. Operator concentration means a small number of entities control most
of the restaked capital creating systemic fragility.

## Conclusion

EigenLayer is the leading restaking protocol with the largest AVS ecosystem. The risks are real
but the protocol has been carefully designed to manage them. Future development should focus on
decentralising the operator set and expanding the AVS ecosystem.

## References

[1] EigenLayer whitepaper, https://docs.eigenlayer.xyz/overview/whitepaper
[2] EigenLayer audit by Trail of Bits, https://github.com/trailofbits/publications
[3] Delphi Digital restaking report 2024, https://members.delphidigital.io/reports/restaking
