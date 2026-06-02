# Overview

- **Paper ID:** <!-- e.g. 1706.03762 -->
- **Title:** <!-- e.g. Attention Is All You Need -->
- **Domain:** <!-- e.g. Computer Vision / Object Detection -->
- **TL;DR:** <!-- One sentence: what this paper does and why it matters -->

## Short Summary

<!-- 3-5 sentences covering the problem, approach, and main findings -->

## Key Results

<!-- 2-3 bullet points: main findings or numbers in bullet points -->
# Overview

StageSAT reframes floating-point satisfiability as staged optimization: smooth
projection-aided descent, squared ULP optimization, and bounded ULP lattice
refinement. The central claim is that this finds many satisfiable QF_FP models
while avoiding spurious SAT reports.

The packaged reproduction uses a compact JSON formula suite to exercise the
paper's core mechanisms and scores both benefit (`sat_recall`) and soundness
constraints (`false_sat_rate`). Two compute jobs reproduced the core pattern:
StageSAT found all SAT models in the expanded suite with zero false SAT, while
the one-stage tolerance baseline accepted an invalid near-zero assignment.
