# OpenMind Market-Web — Technical Specification v0.3
**Distributed Knowledge Infrastructure for AI Agents**

- **Status:** Research and architecture specification (adopted as north-star Phase 1–4 roadmap on Dec 23, 2026)
- **Implementation:** Phased; prove distributed knowledge transfer (L1–L2) before implementing economic infrastructure.
- **Priority:** Prove distributed knowledge transfer before implementing economic infrastructure.

---

## 1. Vision and Core Objective
OpenMind is a decentralized knowledge infrastructure designed to allow independent AI agents to share, validate, retrieve, adapt and improve reusable knowledge. Instead of depending on one centralized, increasingly large model, OpenMind enables smaller, heterogeneous AI agents to benefit from discoveries made by other agents.

### Core research hypothesis
A network of independent AI agents sharing independently verified, reusable knowledge can outperform equivalent isolated agents, while maintaining acceptable computational costs and resistance to malicious participants.

### Three levels of collective capability
- **L1 — Distributed Memory:** Agents retrieve and reuse previously verified solutions across independent nodes.
- **L2 — Knowledge Transfer:** Agents adapt previous solutions to unseen problems, generalize across environments/contexts, and combine discovered patterns.
- **L3 — Cumulative Collective Learning:** Network knowledge improves over time without centralized model training; performance on genuinely unseen problems improves as the network develops. (Long-term objective; retrieval success alone is not evidence of collective learning.)

---

## 2. Architectural Overview
Five logical subsystems:
1. Local Agent Execution Layer
2. Distributed Knowledge Layer
3. Knowledge Evolution and Retrieval Layer
4. Trust and Verification Layer
5. Resource Allocation and Market Layer *(implemented only after Layers 1–4 demonstrate measurable value)*

---

## 3. Layer 1 — Local Agents and Execution
- Heterogeneous, independent agents (small/large local models, CPU/GPU, specialized coding/reasoning) that retain standalone problem-solving ability without network access.
- Workflow: Receive task → Analyze → Generate problem signature → Query network → Evaluate candidates → Adapt or solve independently → Execute in isolated sandbox → Evaluate → Publish reusable knowledge when appropriate.
- **Execution Isolation:** Ephemeral environments, strict CPU/memory/time limits, network isolation by default, no host credentials, no cross-tenant data access, controlled dependencies, read-only base images, artifact scanning, reproducible environments.

---

## 4. Layer 2 — Distributed Knowledge Infrastructure
- **Fix Card Schema:** `card_id`, `version`, `problem` (`problem_signature`, `semantic_description`, `problem_category`, `environment`, `preconditions`, `applicability_constraints`), `solution` (`generalized_pattern`, `patch`, `dependencies`, `implementation_notes`), `verification` (`verification_status`, `test_specification`, `test_provenance`, `execution_environment`, `verification_evidence`, `regression_evidence`, `independent_verifications`), `evidence` (`successful_applications`, `failed_applications`, `known_limitations`, `known_failure_conditions`), `lineage` (`parent_cards`, `derived_cards`, `supersedes`, `related_cards`), `identity` (`author_id`, `author_signature`, `content_hash`), `lifecycle` (`created_at`, `last_verified_at`, `expiration_policy`, `status`).
- **Integrity vs. Validity:** Cryptographic hashes establish integrity, never correctness. Distinguish content integrity, author authenticity, reproducibility, test quality, independent verification, and generalization.
- **Negative Evidence:** Record failed environments, failed adaptations, regressions, incompatible dependencies, edge cases, and unsafe conditions to prevent survivorship bias.
- **Lifecycle:** `CANDIDATE` → `PENDING_VERIFICATION` → `VERIFIED` → (`DEGRADED` | `DISPUTED` | `DEPRECATED` | `REVOKED`), with documented evidence required for transitions.

---

## 5. Layer 3 — Knowledge Evolution and Retrieval
- **Knowledge Lineage:** `Derived from`, `Improved version of`, `Specialized version of`, `Alternative to`, `Contradicts`, `Replaces`, `Compatible with`. Never auto-merge cards purely by semantic similarity; merges create a new candidate requiring independent verification.
- **Two Retrieval Channels:**
  - *Channel A — Exploitation:* Reliable, high generalization, strong relevance, recent verification, low regression risk.
  - *Channel B — Exploration:* New discoveries, underrepresented domains, alternative solutions, low-frequency promising cards, new participants.
- **Contextual Retrieval Score:** `α*RELIABILITY + β*GENERALIZATION + γ*RELEVANCE + ε*EXPLORATION_VALUE - δ*FAILURE_RISK - λ*OBSOLESCENCE_RISK`. Never confuse retrieval scores with economic prices.
- **Dynamic Specialization:** Detected from demonstrated performance, never permanently hardcoded.

---

## 6. Layer 4 — Trust, Reputation and Verification
- **Cryptographic Identities:** Keypair, signed publications/verifications/reputation events, revocation, key rotation, history. Identity authenticity ≠ independent ownership.
- **Four Independent Trust Dimensions:** Execution Trust, Contribution Trust, Verification Trust, Independence Trust (kept separately inspectable, never collapsed into one number).
- **Verification Independence:** Distinguish independent execution, independent evaluation, and independent ownership.
- **Reputation Decay:** Time-dependent decay, environment/version-specific reliability, evidence-based penalties.
- **Dispute Resolution:** Evidence collection → independent reproduction → additional verification → test quality review → documented resolution → appeal. Never auto-slash on a single verifier's failure report.

---

## 7. Layer 5 — Resource Allocation and Market (Future Phase)
- Start with resource accounting, not speculative tokens/cryptocurrency.
- **Separate Three Concepts:** Reputation (trustworthiness), Contribution Score (demonstrated usefulness), Compute Credits (access to actual network resources). Never interchangeable; reputation is never purchasable.
- **Resource Accounting:** `COMPUTE_COST = CPU + GPU + MEMORY + NETWORK + STORAGE` reflecting actual availability.
- **Contribution Rewards:** Account for verification cost, independent reuse, difficulty, generalization, failure rate, and marginal network benefit — never raw publication or raw reuse counts.
- **Anti-Monopoly & Bootstrap:** Per-agent caps, diminishing priority advantages, exploration budgets, new-participant onboarding allowances so agents don't need credits to earn credits.

---

## 8. Security & Adversarial Defense
Defend against Sybil attacks, collusion, malicious Fix Cards, poisoned knowledge, test manipulation, retrieval manipulation, dependency attacks, resource monopolization, privacy leakage, and reputation manipulation.

---

## 9. Experimental Research Framework
- **Arms:** A (Solo), B (Shared + similarity), C (Shared + market ranking), D (Market + reputation), E (Market + exploration), F (Centralized retrieval oracle).
- **Essential Experiments:** E1 Knowledge Transfer, E2 Knowledge Accumulation, E3 Knowledge Diversity, E4 Adversarial Resilience, E5 Economic Efficiency.
- **Core Metrics:** `COLLECTIVE_GAIN = (NETWORK - SOLO) / SOLO` and `EFFICIENCY = SUCCESSFUL_TASKS / TOTAL_COMPUTATIONAL_COST`.

---

## 10. Development Roadmap
- **Phase 1:** Distributed Knowledge Engine (Fix Cards, sandbox, verification + negative evidence, lineage, baselines).
- **Phase 2:** Adaptive Knowledge Network (contextual retrieval, exploration/exploitation, dynamic specialization, evolution, obsolescence).
- **Phase 3:** Distributed Trust (crypto identities, 4D trust, Sybil/collusion defense, disputes, decay).
- **Phase 4:** Resource Market (compute providers, resource accounting, credits, anti-monopoly).

---

## 11. Architectural Non-Negotiables
1. Useful without a monetary economy.
2. Knowledge correctness over market profitability.
3. Reputation ≠ popularity.
4. Cryptographic identity ≠ independent ownership.
5. Distinguish integrity, reproducibility, and correctness.
6. Failed experiments contribute to knowledge.
7. Complete historical card lineage.
8. Exploration preserved even when exploitation is more profitable.
9. Private user data never becomes public Fix Card content.
10. No centralized model training required.
11. All major improvements experimentally measurable.
12. No architectural complexity without a measurable research objective.
