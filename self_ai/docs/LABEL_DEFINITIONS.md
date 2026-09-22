# MFAI-Core Event Classifier v1 — Label Definitions

Labels apply to individual normalized events, never automatically to every event in an incident. Annotation uses independently specified synthetic event facts, not rule-engine output. If an event does not meet one anomaly definition, it is `NORMAL`, including benign context inside an incident.

## 0 — `NORMAL`

**Definition:** Routine, authorized, benign, recovery, administrative, contextual, or insufficiently supported activity that does not meet another event-level definition.

**Include:** successful routine login; single isolated failed login; normal EHR view; allowed internal connection; health check; authorized device review/change; scheduled restart; recovery/reconnect; investigation note; incomplete/conflicting record without anomaly criteria.

**Exclude:** events explicitly annotated by controlled scenario facts as participating in one of labels 1–6.

**Likely sources/scenarios:** every source; `SIM-NORMAL-001`, `SCN-BENIGN-001`, and benign/context events in every mixed scenario.

**Examples:** authorized maintenance login; scheduled task completed; routine heartbeat; incident-response note after ransomware-like activity.

**Confusions:** an authorized device configuration change versus label 5; scheduled restart versus label 6; isolated login failure versus label 1.

## 1 — `AUTHENTICATION_ANOMALY`

**Definition:** An authentication event annotated as part of repeated abnormal failures or a suspicious/unauthorized success following related failures.

**Include:** failed-login events when at least five related failures share a username, IP, or hostname within ten minutes; the related failures and success in a sequence of at least three failures followed by success for the same username and IP/hostname within fifteen minutes; an explicitly unauthorized authentication fact created by the generator under an event-level annotation rule.

**Exclude:** isolated failures; normal success/logout; access events occurring after authentication (label by their own behavior); scenario-wide credential-attack name; contradictory notes without event-level authentication anomaly facts.

**Likely event types/scenarios:** `Authentication`; `SIM-AUTH-001`, `SCN-AUTH-001`, ransomware progression, incomplete/conflicting controls.

**Example:** the fourth failure in a six-failure same-source burst; the subsequent suspicious success. A normal login within the same incident remains `NORMAL` unless it meets the sequence rule.

**Confusions:** network blocks from the same IP are label 2; abnormal EHR records after login are label 3.

## 2 — `NETWORK_ANOMALY`

**Definition:** A network event annotated as part of scan-like, high-volume blocked, or otherwise controlled abnormal connection behavior.

**Include:** blocked network events when at least ten related blocked connections share an IP within five minutes; events from one IP contacting at least five distinct hosts within ten minutes; future controlled unusual-connection patterns with an explicit event-level annotation rule.

**Exclude:** one blocked connection; allowed internal connection; neutral health check; authentication or server-denied events merely sharing an IP; incident name alone.

**Likely event types/scenarios:** `Network`; `SIM-NETWORK-001`, normal operations, ransomware progression.

**Example:** each qualifying blocked firewall event in a twelve-connection scan-pattern burst.

**Confusions:** authentication failure from the scan source is label 1 only if authentication criteria are met; generic server denial is normally `NORMAL` unless a network annotation rule includes it.

## 3 — `SUSPICIOUS_EHR_ACCESS`

**Definition:** An EHR-access event annotated as controlled abnormal access because it is explicitly unauthorized/abnormal, participates in high-volume access, or occurs in the specified synthetic off-hours pattern.

**Include:** EHR event with controlled unauthorized/bulk/export behavior; each related event in at least ten same-identity EHR accesses within ten minutes; after-hours EHR access (22:00–04:59) generated as suspicious rather than a documented authorized control.

**Exclude:** ordinary record view; normal/authorized after-hours control; authentication preceding access; patient or clinical content (never generated or inspected).

**Likely event types/scenarios:** `EHR Access`; `SIM-EHR-001`, `SCN-ACCESS-001`, `SCN-AUTH-001`, normal operations.

**Example:** one of eleven same-user after-hours bulk record views.

**Confusions:** a valid login at 23:30 is authentication context, not automatically label 3; intent is never inferred.

## 4 — `FILE_RANSOMWARE_ACTIVITY`

**Definition:** A file or malware/security event annotated as encryption-like, rapid file-change/rename/extension-change, or ransom-note behavior in the safe synthetic environment.

**Include:** synthetic file encryption/change events; qualifying rapid file-change events on a host within five minutes; ransom-note indicator tied to the synthetic file progression.

**Exclude:** ordinary file access; the authentication, network, device, response-note, or outage events in the same ransomware scenario; scenario/filename containing “ransom”.

**Likely event types/scenarios:** `File Activity`, `Malware`, selected `Security`; `SIM-RANSOM-001`, `SCN-RANSOM-001`.

**Example:** each event in the ten-event safe bulk-encryption sequence. The later service outage is label 6.

**Confusions:** service stops are label 6; generic security response records are `NORMAL`.

## 5 — `MEDICAL_DEVICE_CONFIGURATION_ACTIVITY`

**Definition:** A medical-device/configuration event annotated as suspicious or unauthorized configuration, firmware, calibration, mode, or access-control change.

**Include:** unauthorized device `config_change`; suspicious firmware/calibration/mode/access-control modification under controlled event-level facts.

**Exclude:** authorized scheduled configuration change; settings access/review without change; connection, heartbeat, warning, reconnect; authentication or network access around the device.

**Likely event types/scenarios:** `Medical Device`, `Configuration Change`; `SIM-DEVICE-001`, `SCN-DEVICE-001`, benign maintenance and normal-operation controls.

**Example:** the unauthorized synthetic infusion-pump configuration-change record. A subsequent warning remains `NORMAL` unless separately annotated.

**Confusions:** a device disconnection can be label 6; authorized maintenance is `NORMAL`. No patient impact is inferred.

## 6 — `SYSTEM_AVAILABILITY_INCIDENT`

**Definition:** An event annotated as an unscheduled service stop, service/application/server unavailability, offline state, connection loss, or device disconnection.

**Include:** `service_stopped`, `service_unavailable`, system offline, connection lost, or unscheduled device disconnected facts.

**Exclude:** scheduled restart; completed task; recovery/reconnect; warning without loss of availability; the file behavior that preceded an outage.

**Likely event types/scenarios:** `System`, `Availability`, selected `Medical Device`; ransomware progression and availability/control variations.

**Example:** synthetic file service stopped after the file-change sequence.

**Confusions:** file-encryption event is label 4; authorized scheduled restart is `NORMAL`. Availability does not establish patient harm.

## Deterministic annotation precedence

Phase 3 must generate one label per event from independent facts. Where an event appears eligible for multiple definitions, use the event's primary observable action in this precedence: availability failure (6), device configuration (5), file ransomware activity (4), suspicious EHR access (3), network anomaly (2), authentication anomaly (1), otherwise normal (0). Such collisions must be logged and minimized; precedence must not relabel separate supporting events.
