# Future Production Work

The current deliverable remains an advanced synthetic research/college prototype. A concrete Render deployment architecture, PostgreSQL production configuration, persistent private filesystem storage, shared rate limiting, and secure forensic worker protocol now exist, but the public service is not live until its HTTPS URL is deployed and acceptance-tested. The following enterprise and real-world work remains separate from current capability claims.

## Integrations

- Governed read-only EHR/FHIR audit connector; PACS/DICOM, LIS, pharmacy and medical-device gateways.
- SIEM/SOAR ingestion, Active Directory/identity telemetry and real endpoint agents.
- Vendor-supported memory, disk, network and cloud-forensic acquisition workflows.

## Platform engineering

- Complete the authenticated Render Blueprint deployment, paid-resource approval, public acceptance tests, and restoration drill described in `PRODUCTION_DEPLOYMENT.md`.
- Replace the single-instance persistent-disk design with object storage and a durable queue if horizontal scaling or zero-downtime disk-independent deployment is required.
- High availability, cross-region disaster recovery, centralized monitoring, and externally tested retention policies.
- Tamper-evident/immutable external audit storage and independently managed signing keys.
- Tenant isolation, key rotation, centralized identity/SSO/MFA and privileged-access management.

## Model and data science

- Legally governed, de-identified real-world multisite datasets with expert labels and representative benign controls.
- External validation, prospective shadow evaluation, fairness/error analysis, drift monitoring and formal change control.
- New untouched holdouts for every later model version; no reuse of the v3 locked set for selection.
- Independent reproducibility and adversarial/robustness review.

## Assurance and governance

- Threat model, penetration test, software-composition/SBOM process and external security assessment.
- Clinical safety, privacy, legal, regulatory and institutional review appropriate to jurisdiction/use.
- Human-factors/accessibility testing, incident response, support SLAs and operator training.
- Formal evidence-handling policy, legal admissibility review and laboratory/tool validation.

None of this document is evidence that the current prototype is production-ready.
