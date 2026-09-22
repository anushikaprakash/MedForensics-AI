# Future Roadmap Proposals

The planned sixteen development phases are complete at release candidate `1.1.0-rc1`. The immediate next activity is **Comprehensive Final Validation and Defect Remediation**. It is not Phase 17, and it does not authorize new features.

## Governance Before Future Development

Any future scope requires a new specification and explicit approval after the development freeze and final validation. Prerequisites include:

- Independent security, privacy, legal, accessibility, and healthcare-domain review
- Formal stakeholder UAT and accountable deployment ownership
- Data classification, retention, deletion, legal-hold, recovery, monitoring, and incident-response policy
- Threat/privacy assessment for every new data source, identity integration, provider, protocol, or deployment topology
- Migration/rollback plans, isolated tests, capacity evidence, and documentation

## Candidate Research Only

The following ideas are neither implemented nor authorized:

- Independently governed datasets, multiple investigators, pre-registered experiments, statistical uncertainty, and replicated environments
- Approved proprietary log adapters with schema/version contracts and conformance fixtures
- PostgreSQL and background-job evaluation for controlled concurrent workloads
- MFA/SSO and organization-managed identity lifecycle
- Remote append-only audit/SIEM integration with approved retention
- Coordinated encrypted database/evidence/report/package backups and restore automation
- Tagged accessible PDF output and formal WCAG audit
- Provider-independent AI evaluation, model change control, and privacy governance
- Physical ESP32 validation using a documented board/cable/driver/reconnect/endurance matrix
- Formally isolated hardware-identity or event-signing research

## Excluded Without New Requirements and External Approval

Real hospital or patient data, clinical measurements, diagnosis/treatment decisions, therapy/device commands, public or multi-tenant hosting, remote/public ingestion, network scanning, exploitation, malware, firmware control, real medical-device protocols, blockchain, and unsupervised AI conclusions remain excluded.

The Digital Twin, Virtual Edge, and optional ESP32 must remain synthetic cybersecurity sources unless a future, independently governed program explicitly changes that boundary.
