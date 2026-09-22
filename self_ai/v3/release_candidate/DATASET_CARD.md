# Meridian / MFAI Dataset v3 Card

Version: 3.0.0  
Status: **FROZEN FOR PHASE 5 TRAINING**  
Samples: 38,600

## Purpose

Dataset v3 is a synthetic healthcare-cybersecurity research dataset for future local MFAI training. It was generated from the fictional Meridian hospital laboratory and normalized through the real MedForensics evidence-package, parser, and NormalizedEvent boundary.

## Splits

- TRAIN: 24,200
- VALIDATION: 6,400
- LOCKED_TEST: 4,800
- ROBUSTNESS: 3,200

Scenario runs, seeds, and replay groups do not cross partitions. Model-visible records contain no targets, scenario IDs, family IDs, difficulty, generator truth, or forensic-tool conclusions. Protected label files remain separate.

## Intended use

Phase 5 may use TRAIN for fitting and VALIDATION for selection. ROBUSTNESS is diagnostic only. LOCKED_TEST remains unavailable until a single final candidate and evaluation plan are frozen.

## Limitations and prohibited interpretation

The dataset is fully synthetic and reflects generator assumptions. It contains no patient data and does not establish clinical effectiveness, real-hospital performance, evidentiary admissibility, security certification, or regulatory compliance. A future model must assist—not replace—qualified investigators.
