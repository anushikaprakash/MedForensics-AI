# Phase A change log

This work makes existing functions visible and understandable. It does not retrain v3, modify locked-test data, replace evidence, add a live hospital connector, push to GitHub or deploy a new release.

## Application changes

| File(s) | Purpose |
|---|---|
| `app/__init__.py` | Register authenticated guidance routes. |
| `app/config.py` | Allow an operator-configured Meridian URL. |
| `app/guidance/__init__.py` | Define the guidance blueprint. |
| `app/guidance/routes.py` | How It Works, Feature Status, model information, training history, Meridian workflow, demonstration and safe case-selection routes; shared case workspace context. |
| `app/guidance/services.py` | Case-scoped selection, database-derived progress and specialist-tool explanations/compatibility. |
| `app/guidance/registry.py` | Authoritative feature-to-UI/service/model/test mappings and role/configuration-aware links. |
| `app/guidance/verification.py` | Source fingerprint invalidates stale closure receipts. |
| `app/mfai/history.py` | Read-only 46-check release/dataset/candidate/evaluation lineage verification, without locked partition rows or retraining. |
| `app/events/routes.py` | Persisted prediction detail; safe v3 feedback for unavailable models/unresolved times; bounded eligible-event batch; preserve legacy safe-failure behavior; reject unsupported log-parser inputs with useful feedback. |
| `app/mfai/services.py` | Present saved context cutoff/fingerprint and safe completion status; frozen inference code is unchanged. |
| `app/mfai/forms.py` | Clear Analyze Eligible Case Events action label. |
| `app/forensic_tools/routes.py` | Preserve authorized evidence/tool selections from navigation; pass tool-card metadata without duplicate probing. |
| `app/investigation/routes.py` | Route the architecture view to the clickable System Map; skip non-log formats in bulk parsing. |
| `app/investigation/workflow.py` | Count pending parsing only for supported log formats; retain total evidence and integrity scope. |
| `app/investigation/pipeline.py` | Verify every original, then parse compatible logs; disclose skipped non-log evidence instead of failing the log pipeline on packet captures/images. |

## Interface changes

| File(s) | Purpose |
|---|---|
| `app/templates/guidance/_case_select.html` | Authorized investigation context picker. |
| `app/templates/guidance/choose_case.html` | Case selection that retains the selected tool. |
| `app/templates/guidance/flow.html` | Ten-step help/system map and eleven-step demonstration with next-step guidance. |
| `app/templates/guidance/features.html` | Capability registry plus current runtime checks and dated verification. |
| `app/templates/guidance/model.html` | Model/training history, frozen metrics, candidate comparison and limitations. |
| `app/templates/guidance/meridian.html` | Explain separate source generation/export/import and manual versus future incident-generated cases. |
| `app/templates/layout/shell.html` | Shared Case Workspace and guidance stylesheet. Retains earlier shell/account-menu work. |
| `app/templates/dashboard/_sidebar.html` | Visible learning/model/status/Meridian/demo links with active-page states and existing role gates. |
| `app/templates/index.html` | First-use guide links from Command Center. |
| `app/templates/cases/create.html` | Explain case creation without hiding the manual workflow. |
| `app/templates/cases/detail.html` | Real progress counts and suggested next action. |
| `app/templates/evidence/detail.html` | Compatible tools, preselected actions and parsing-versus-tool explanation. |
| `app/templates/evidence/list.html` | Teaching upload/import empty state. |
| `app/templates/forensic_tools/hub.html` | Six useful tool cards with version/status/formats/instructions/actions. |
| `app/templates/forensic_tools/case_tools.html` | Teaching empty state for absent results. |
| `app/templates/investigation/demo.html` | Link older administrator demo preparation to the new guided mode/training history. |
| `app/templates/mfai/insights.html` | Explicit batch/prediction/model/history/review actions and teaching empty state. |
| `app/templates/mfai/detail.html` | Saved seven-score result, input/evidence/context/provenance, sensitivities and review form. |
| `app/templates/mfai/_result.html` | Confidence, context count, hash and result link; responsive score table. |
| `app/templates/reports/list.html` | Explain how to proceed when no report exists. |
| `app/static/css/guidance.css` | Responsive guidance/progress layouts, readable hashes and narrow-screen table behavior; inherits approved colors. |

## Tests, audit tools and documentation

| File(s) | Purpose |
|---|---|
| `tests/test_closure_a.py` | New routes, training proof/no locked rows, failed proof, registry references, progress, stored predictions, case isolation, preselection and safe failure tests. |
| `tests/test_sidebar_migration.py` | Verify expanded navigation ordering and real destinations. |
| `tests/test_phase16_integration.py` | Expect the requested System Map title. |
| `tools/check_closure_a.cjs` | Authenticated browser page/link/control checks at desktop/tablet/mobile sizes, screenshots and explicit skipped-record reporting. |
| `tools/verify_closure_a.py` | Full-suite runner and fail-closed seal requiring matching source, zero test failures/errors, browser success and model lineage. |
| `docs/FINAL_USER_GUIDE.md` | Current user workflow from login to report, with limitations and recovery. |
| `docs/FINAL_PROFESSOR_DEMO.md` | Updated click/say/show script, actual trained-model facts and saved live example. |
| `docs/FINAL_CLOSURE_A_REGISTRY.md` | Generated authoritative inventory after successful verification. |
| `docs/closure_a_verification.json` | Generated source-bound verification receipt, read by Feature Status. |
| `outputs/closure-a/` | Generated test/browser/live-workflow receipts, screenshots and local server logs; not evidence originals or model training inputs. |

## Pre-existing work preserved in the working tree

The tree was already modified when Phase A began. These files retain the earlier light-palette/shell/readiness changes rather than reverting user work:

- `app/security/readiness.py`: model-version-aware verification.
- `app/static/css/ui-polish.css`: approved light steel-blue UI layout/palette.
- `app/static/js/dashboard.js`, `app/static/js/theme-init.js`: light default and versioned theme preference.
- `tests/test_final_phase1_configuration.py`, `tests/test_final_ui_spec.py`: readiness/light-theme regressions.
- `tools/check_unified_ui.cjs`, `tools/dashboard_visual_check.cjs`: earlier browser checks and theme-toggle assertions.

No commit, remote push or deployment is part of this closure task. Phase B has not been started.
