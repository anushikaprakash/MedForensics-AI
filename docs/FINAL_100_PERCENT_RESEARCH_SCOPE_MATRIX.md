# Final research-scope capability matrix

Final local acceptance: **PASSED** on source fingerprint `4177f1b3f48a842f8f0cf78c17a1de2856f7524eed19d1e19a777e70f519f981`. The complete suite recorded 2,090 passed, 1 skipped, 0 failed, and 0 errors; the authenticated browser audit recorded 113 rendered checks and 67 valid internal links. Public deployment remains separately subject to Render account authorization and billing approval.

This matrix concerns the defined synthetic college/research scope. It is not a certification for clinical, legal, regulatory, or real-hospital production use.

| Capability | Visible | Working | Tested | Status / evidence |
|---|---:|---:|---:|---|
| Command Center and two starting choices | Yes | Yes | Yes | Monitor Hospital and Start Manual Investigation are direct actions. |
| Manual cases and assignments | Yes | Yes | Yes | Existing case suite and authorization tests. |
| Meridian as separate application/database | Yes | Yes | Yes | Independent app integration tests. |
| Authenticated Meridian observable-event API | Yes | Yes | Yes | Token rejection/acceptance and truth-leakage test. |
| Bounded collector, batching and backpressure | Yes | Yes | Yes | Closure B queue tests and worker CLI. |
| Rolling retention and incident freeze | Yes | Yes | Yes | Expiry/freeze test. |
| Live Monitoring stream and processing states | Yes | Yes | Yes | Authenticated UI route and real database rows. |
| Automatic evidence preservation and normalization | Yes | Yes | Yes | Evidence/parser service integration test. |
| Continuous deterministic rules | Yes | Yes | Yes | Existing engine called by bounded processor; findings linked. |
| Continuous frozen MFAI-Core v3 | Yes | Yes | Yes | Persisted v3 runs in Closure B integration test. |
| Transparent multi-signal correlation | Yes | Yes | Yes | Basis records rule/severity/context/source/AI contributions; AI alone prohibited. |
| Incident Inbox and in-app alert | Yes | Yes | Yes | Inbox/detail/actions and header notification. |
| Human-confirmed one-click case creation | Yes | Yes | Yes | Closure B end-to-end service and HTTP actions. |
| Incident evidence window, hash and custody | Yes | Yes | Yes | Ordinary evidence service and audit log. |
| Manual vs incident case origin | Yes | Yes | Yes | Case list/detail labels and model fields. |
| Timeline and findings after incident conversion | Yes | Yes | Yes | Closure B case assertions. |
| Forensic-tool selection after acquisition | Yes | Yes | Yes | Existing genuine adapter tests; never auto-launched. |
| Reports, report verification and provenance | Yes | Yes | Yes | Existing end-to-end report suite. |
| MFAI training status and lineage | Yes | Yes | Yes | 46 read-only hash/provenance checks; no locked rows opened. |
| Controlled future v4 research design | Yes | Yes | Yes | Documented proposal; deliberately not automatic. |
| Predefined cloud forensic worker | Yes | Yes | Yes | Allowlisted job protocol; no generic shell. |
| Role-based access, CSRF, audit and case isolation | Yes | Yes | Yes | Security regression suites. |
| EHR/SIEM/AD/device real-hospital connectors | Yes | No | No | **NOT IMPLEMENTED / NOT CONFIGURED**; explicitly visible in Live Monitoring. |
| Real-hospital/clinical validation | Yes | No | No | **NOT IMPLEMENTED** and outside the research scope. |
| Public Render URL | Documentation | Credential-bound | Configuration tested | `render.yaml` is present; an actual URL must not be claimed without a successful account deployment. |

There is no feature categorized as working but hidden. Current test counts and the source-bound verification receipt are recorded only after the final suite completes.
