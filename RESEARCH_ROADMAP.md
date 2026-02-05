# PR Template Research Roadmap

Status and future directions for the PR template analysis project.

## Current State (v1)

**Complete:**

- [x] Full-run dataset: 3,746 templates from 3,747 cleaned files, extracted via Gemini
- [x] Seven-stage pipeline: `fetch_repos → collect → clean → extract → normalize → analyze → synthesize`
- [x] Regex normalization taxonomy: 36 categories, 73.7% coverage (near ceiling for regex vs free-form LLM output)
- [x] Fork-tier stratified analysis with correlation analysis and FDR correction
- [x] Synthesis: feature recommendations (must-have / strongly recommended / context-dependent / optional) and exemplar selection
- [x] README with full methodology, findings, and limitations

**This is a solid practical study and portfolio artifact.** The pipeline is reproducible, the findings are stable at scale, and the limitations are documented honestly.

## What This Study Shows (and Doesn't)

**Shows:** What popular open-source projects converge on in their PR templates. Descriptive prevalence patterns, stratified by project maturity (fork tiers). Revealed-preference signal from 3,746 independent template design decisions.

**Doesn't show:** What makes templates _effective_. No outcome linkage (merge time, review quality, rework rates). Templates were analyzed in isolation — a template requesting tests doesn't mean tests are written.

The gap between "what projects do" and "what works" is the main limitation. Closing it would require outcome data, which is a fundamentally different (and harder) study.

## Next Step: Applied Synthesis (Pass 2)

Use the aggregate findings + exemplar templates to generate an evidence-based PR template for a specific project. This is the practical payoff of the research.

Approach:
1. Select 5 exemplar templates from tier 4 repos (diverse archetypes)
2. Assemble a structured prompt with: findings summary, exemplar content, project context
3. Use a frontier LLM to draft a template with per-section rationale
4. Integrate the result into the target project and document in the README

## Optional Upgrades (If Revisiting)

Ranked by leverage, not ambition. Each is independent.

### A. Gold Evaluation Set (highest leverage for credibility)

Hand-label ~200 checklist items and ~100 full template extractions. Measure regex taxonomy precision/recall against gold labels. This single step upgrades the study from "practical" to "methodologically sound" — it's the main gap a reviewer would flag.

### B. Bootstrap Confidence Intervals

Add uncertainty bounds to headline prevalence numbers and tier comparisons. Straightforward to implement (30 min), strengthens all quantitative claims. Not blocking, but would tighten the presentation.

### C. Semantic Classification Benchmark

Compare regex baseline against an embedding-based classifier and/or constrained LLM classifier on the gold set from (A). Would quantify the cost of the regex approach and motivate (or rule out) more sophisticated methods.

### D. Outcome Linkage (different study)

Correlate template features with downstream signals: PR time-to-merge, review cycles, reopen/rework rates. This is the path to causal claims, but requires substantially more data collection (PR metadata for thousands of repos) and careful confound management. More of a follow-up study than an upgrade.

## Publishable Angles

### Technical Report / Preprint (feasible now)

- Empirical landscape of PR template practices at scale
- Requires: gold eval set (A) and bootstrap CIs (B) to be credible
- Venue: arXiv preprint, or a software engineering workshop

### Workshop Submission (with upgrades A + C)

- "LLM-assisted mining of contribution process artifacts"
- Novelty: taxonomy design, evaluation framework, scale of analysis
- Venue: MSR, ICSE-NIER, or similar software engineering venues

## Practical Guidance

- The taxonomy is at its practical ceiling for regex. Further coverage gains require semantic methods, which introduce their own noise. 73.7% with documented limitations is better than 85% with hidden misclassifications.
- Treat prevalence numbers as lower bounds, not exact measurements. The 26.3% unmatched tail means true concept prevalence is likely slightly higher than reported.
- The strongest findings (core four: description, checklist, related issues, testing) are robust to normalization choices — they come from boolean extraction fields, not the regex taxonomy.
