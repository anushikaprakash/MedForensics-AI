# MFAI-Core v2 Pre-Test Selection Report

A1_UNWEIGHTED was selected using TRAIN and VALIDATION only. It achieved the highest validation macro F1 (0.979043), zero NORMAL-to-anomaly false positives, strong minority behavior, and used only 1,375 parameters. NETWORK recall remains limited to 0.75. Balanced variants reached 1.00 NETWORK recall but were rejected because each produced 43 NORMAL-to-NETWORK errors (2.21% of NORMAL validation samples) and lower macro F1 (0.960717). Locked Test was not accessed. This candidate is immutable for Phase 3.
