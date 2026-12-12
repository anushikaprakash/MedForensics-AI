# Approved frontend reconstruction: assets and geometry

Authority: the five original attachments supplied on 19 October 2026. Earlier UI QA captures are excluded as design sources.

## Asset inventory

| Asset | Use and assessment |
|---|---|
| approved-ui/brand-source-dashboard.png | Original 1448 x 1086 Dashboard; emblem, portrait, center heart/DNA and three recent-case photo regions. Only isolated decorative regions are displayed; all interface elements are HTML. |
| approved-ui/approved-settings-source.png | Original 1448 x 1086 Settings; center shield/DNA region. |
| approved-ui/approved-tools-source.png | Original 1672 x 941 Tools; right-hand workstation and acquisition artwork, six individual thumbnail regions. |
| mono-v4/clinical-dna-bg.png | Existing 1672 x 941 text-free grayscale laboratory/DNA scene. Used with distinct positioning and atmospheric treatments per route. It is a reconstructed scene rather than the exact source background. |
| mono-v4/heart-wireframe.png | Reconstructed anatomical heart; differs from source. Replaced on Dashboard by original heart/DNA artwork region. |
| mono-v4/investigator-avatar.png | Reconstructed portrait; differs from source. Original portrait region is used instead. |
| mono-v4/forensic-drive-banner.png | Reconstructed workstation; original artwork region is preferred on Tools. |
| forensic/acquisition-drive-v2.png | Earlier blue acquisition art; excluded from approved monochrome Tools page. |
| mono-v4/report-hero.png | Reconstructed report illustration. Preserved until the approved report reference is supplied. |
| dashboard/heart*, medforensics/*, approved-ui/*-v1.png | Earlier blue assets; excluded from the five approved pages. Legacy illustrations are desaturated in secondary workspaces. |

Original Final Forensic Report screenshot: not found. Existing report-foundation and ui-qa-report images are previous implementations, not approved references.

## Whole-page composition before components

| Page | Reference canvas | Main geometry |
|---|---|---|
| Dashboard | 1448 x 1086 | Header to y=124. Three upper columns 29.2% / remaining / 27.5%, 18px gaps. Left investigator/overview; center heading and heart/DNA; right analysis/status. Lower risk and recent cases, shared fixed dock. |
| Settings | 1448 x 1086 | Three columns; account / centered hero + shield / security. Second row notifications / integrations / theme. Third row preferences / audit spanning two columns. |
| Start | 1672 x 941 | Header then title through y=284. Form/status grid approximately 57% / 42%, 14px gap, baseline at y=304. |
| Tools | 1672 x 941 | Header to y=102. Workstation hero 224px; acquisition 248px; six thumbnails in 3 x 2 grid. |
| Cases | 1672 x 941 | Header/title to y=234. Three 72px statistics cards. Search/filter panel and internally scrolling table. |

The requested Times New Roman display face, Courier New UI face, minimum 14px text, truthful values and unsupported-control states take precedence where they differ from screenshot typography/data. Decorative layers never receive pointer events. Responsive pages grow and scroll rather than scaling text.

## Route map

- `/`: Dashboard; existing authorization-scoped dashboard projection.
- `/account`: Settings; authenticated user and existing connector-status API.
- `/investigations/start`: Real CSRF-protected investigation setup and Meridian status/retry.
- `/forensic-tools`: Six actual adapters, versions, guidance, acquisition and run history.
- `/cases-and-incidents`: Saved case/incident projection; client search, severity and date filtering.
- `/investigations/current?tab=evidence`: Existing evidence/timeline workflow.
- `/investigations/current?tab=report`: Existing report workflow, downloads and integrity verification.
- Other existing case, evidence, research, administration, audit and investigation routes retain their forms and shared shell.
