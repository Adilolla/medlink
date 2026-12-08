# MedLink interface design

Four role-specific screens follow the supplied original wireframes. The desktop clinician can see the consultation, its evidence, and the proposed order together. The patient scrolls through approval, location, pharmacy selection and a separate confirmation. Pharmacy staff work from the order and stock panels. Network staff see the incident beside its recovery and supplier actions.

| Token | Value | Use |
| --- | --- | --- |
| Ink / masthead | `#16343e` / `#132f38` | Text, role navigation |
| Canvas / card | `#f5f7f7` / white | Page and work surfaces |
| Action | `#08786e` | Primary actions and focusable links |
| Border | `#d9e3e2` | Tables, cards and related groups |
| Warning / disruption | `#81531a` / `#a43e37` | Drafts, shortages and interrupted bookings |
| Focus | `#209cce` | Keyboard focus outline |

DM Sans is served locally. Type uses tabular numerals for playback times. Panels have 12 px radii, 13–19 px inner gutters and visible borders. The consultation waveform represents the bundled synthetic recording. Audio progress follows the player. Clicking evidence highlights the original speaker turn.

Disabled actions communicate prerequisites through adjacent consent, required-field or status text. A human-readable stage accompanies every status color. The patient review receives keyboard focus when a pharmacy is selected. The disruption notice adapts the shadcn/ui Alert component's semantic slots to local design tokens. Large tables wrap into the narrow layout. The mobile patient header gives space back to treatment and pickup.

Clinical, patient and operations captures come from the same end-to-end browser scenario. The original four wireframes are in [medlink_ui_assets](medlink_ui_assets). The finished screens are in [docs/screenshots](docs/screenshots).

## Call-first product direction

The clinician workspace uses a full-width dark canvas (`#172733`) rather than a dashboard grid. An absolutely positioned light assistant (`#f0f5f3`) floats over the canvas on desktop and stacks below it on narrow screens; the participant and control dock remain outside the overlay's footprint. The patient portal uses a green care journey hero (`#184d40`), clear treatment/pharmacy/pickup progression, and actual committed activity. A distinct launcher connects all four role links to one isolated workspace. Previous captures are historical; generate updated captures with `MEDLINK_CAPTURE=../docs/screenshots npm test` from `frontend/` after installing dependencies.
