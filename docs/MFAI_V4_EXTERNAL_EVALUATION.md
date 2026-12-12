# MFAI-Core v4 external evaluation

Status: **INITIAL BLIND RESULTS SEALED — NO RETRAINING**

The candidate was designed, selected on VALIDATION_V4, frozen, hashed, and evaluated once on LOCKED_TEST_V4 before either external result was inspected. External data was not used for feature engineering, threshold selection, architecture selection, or fitting.

## LANL real anonymized enterprise data

- Dataset: LANL Unified Host and Network Data Set, WLS day-01 bounded prefix.
- Description: real anonymized enterprise telemetry; **not healthcare data**.
- Official source: `https://csr.lanl.gov/data/2017/`
- Reproducible mirror: `https://huggingface.co/datasets/Taqui/lanl-cyber-datasets`
- License: LANL copyright and related-rights waiver to the extent possible under law (CC0-style).
- Download date: 2026-10-10.
- Full logical file SHA-256 from mirror LFS object: `1108d608ff65e28735face6763c8252f6aad7b9eac0932adca4652b4cff1626e`.
- Local 8 MiB prefix SHA-256: `92bfb3b8bb4c9aca7ee7950e7fae5ead25890aaa1c6a8243d2ebc866a943b6e6`.
- Selection: first bounded byte range, complete JSON records only, then successful authentication/logoff event semantics only; no model-output filtering.
- Parsed records: 8,000; selected events: 2,405; users: 59; hosts: 1,476; sequences: 80.
- Selected timestamps in this prefix: 2017-01-01 00:00:01 UTC.

The WLS release does not provide definitive benign truth for every operational record. The result therefore evaluates a documented successful-authentication/logoff normal-selection protocol, not a claim that every record is proven benign.

Result: NORMAL recall 0.0000 and false-positive rate 1.0000. The model labeled 85% of sequences `AUTHENTICATION_ANOMALY` and 15% `NETWORK_ANOMALY`; all emitted an attack-correlation signal.

## Local OWASP Juice Shop unseen sessions

- Application: official OWASP Juice Shop v20.2.0 Windows Node 24 release.
- Environment: disposable local copy bound to `127.0.0.1:3000`; no public or third-party system was targeted.
- Release ZIP SHA-256: `8797297ae1bd271025fce534b18ae5d7161bb5e96d9a8efe610e13457b64cb0e`.
- Telemetry SHA-256: `af7d4aefdf0d6417d0de6326c58b3375227f4750fe79e822ecc626b2ebe58df8`.
- Sessions/events: 10 sessions and 91 client-observed HTTP events.
- Composition: four normal browse/login sessions, three suspicious-authentication sessions, and three unusual-access sessions.
- Activity was non-destructive; no challenge answers were used.

The official Windows bundle lacked one OpenTelemetry internal folder. Only the disposable evaluation copy was repaired from the declared npm package, and its listener was restricted to loopback. No MedForensics application file was changed for this repair.

Result: attack-chain recall 1.0000 across the six suspicious/unusual sessions, but NORMAL sequence recall 0.0000 across the four normal sessions. All ten sequences were labeled `NETWORK_ANOMALY`, so this is sensitivity without usable specificity.

## Interpretation and decision

The external results show severe domain shift and false-positive collapse despite excellent synthetic locked-test metrics. The likely issue is that the synthetic feature distribution and temporal context amplitudes are not calibrated to sparse real adapter output. This is a research finding, not a reason to tune on the blind result.

No v4.1 adaptation was performed. Any future adaptation must create a designated external training split and a new independent holdout separated by time, user, host, session, or source before changing features or thresholds.

Verdict: **MFAI-CORE V4 REQUIRES FURTHER RESEARCH**.
