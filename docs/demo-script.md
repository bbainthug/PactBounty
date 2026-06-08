# PactBounty — 3-5 Minute Demo Script

> For live or recorded demo presentation to judges.
> Estimated time: 3–5 minutes.

---

## Opening (30 sec)

"Bounty platforms today have a trust gap: once a researcher submits a report, who decides if it's good enough to get paid? A human reviewer reading 1,000-word reports at scale is slow and inconsistent. PactBounty asks: can an AI agent handle the acceptance decision, generate structured feedback, and prepare a verifiable payment proposal — while keeping humans in the loop for the final authorization?"

---

## Problem & Solution (45 sec)

**The problem:**
- Research bounties require subjective quality judgments before payment
- Manual review is slow; automated payment without review is risky
- No audit trail from submission → acceptance → payment authorization

**What PactBounty does:**
1. AI runs deterministic checks (word count, required sections, protocol coverage, references, no placeholders, no stuffing)
2. AI runs semantic checks (mechanism clarity, protocol comparison, risk specificity, factual accuracy vs reference brief)
3. AI generates structured revision feedback if submission fails
4. AI tracks what changed between v1 and v2
5. AI generates a payment proposal with a full policy gate
6. **Human explicitly confirms** before any settlement intent is created
7. Every step is logged as an immutable audit event

---

## Live Demo Walkthrough (2 min)

### Page 1 — Create Task
"Here's the bounty: a restaking ecosystem research report. 0.001 SETH, Sepolia testnet. The acceptance criteria are fixed: 800 words, required sections, protocol coverage, no placeholders."

Press **Run Full Demo Flow**.

### Page 2 — Submit Deliverable
"v1 was rejected — only 154 words, missing protocol comparison, factual errors about EigenLayer. The AI generated 6 specific feedback items: add word count, fix mechanism explanation, add protocol comparison, etc.

v2 was accepted — 865 words, all deterministic checks pass, all 6 semantic dimensions pass. The diff shows +711 words, fixed issues include mechanism_explanation and factual_conflicts."

### Page 3 — Acceptance Report
"Here's the full acceptance report. Both deterministic and semantic results are visible. Every report includes a disclaimer: the AI is advisory, not the final arbiter."

### Page 4 — Policy & Approval
"Before any payment proposal is generated, 8 policy checks run: acceptance passed, not already settled, amount consistent, recipient consistent, chain/token consistent, CAW boundary available, no denial risk. All pass — policy is ALLOWED.

Notice: human confirmation is required here. The system will not proceed without it."

Click **Confirm Payment**.

### Page 5 — Receipt & Audit
"Settlement runs after confirmation. The receipt shows a local simulation — tx hash is `0xdemo-local-simulated-tx`, explicitly labeled as not a real on-chain transaction.

Below that, the real Phase 0 evidence: a genuine Sepolia testnet transaction from our CAW integration smoke test — tx hash `0xb684d1...`, block 11007701, verified on Etherscan.

The audit log shows 15+ events covering the full lifecycle."

---

## CAW Integration Highlight (30 sec)

"The Cobo Agentic Wallet integration was validated in Phase 0:
- We created a real Pact on the CAW platform, got it approved via the mobile app
- Executed a real SETH transfer through the CAW policy engine
- Confirmed policy denial when amount exceeded the limit
- Tracked the transaction on-chain to block 11007701

That real CAW evidence is embedded in this demo as read-only REPLAY mode. The demo itself does not make new CAW API calls — all settlement in the demo is local simulation, clearly labeled."

---

## Safety Boundary Summary (30 sec)

| Claim | Evidence |
|-------|----------|
| AI is advisory, not arbiter | Disclaimer on every report and proposal |
| Human confirmation required | `human_confirmed=True` gate before settlement intent |
| No auto-payment | Settlement flow blocked without explicit confirmation |
| Real CAW verified | Phase 0 tx on Sepolia, block 11007701 |
| Demo is local simulation | Receipt labeled `[local simulation — not a real on-chain tx]` |
| Full audit trail | 15+ immutable JSONL audit events per task |

---

## Closing (15 sec)

"PactBounty shows that AI agents can handle structured quality assessment and policy-gated payment preparation at scale — with humans staying in control of the final authorization. The Cobo Agentic Wallet provides the policy enforcement layer that makes this trustworthy on-chain."
