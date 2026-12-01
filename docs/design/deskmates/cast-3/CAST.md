# Deskmates: cast 3, the career mates

Nine desk objects, one per career on Career Navigator's Careers tab. Drawn by the Designer for COM-380 (30 Nov 2026,
`Company-HQ/projects/dsba-hub/docs/design/career-characters/`) to the same rules as cast 1 and 2: 200 × 200 artboard,
base on y = 180, the 5 px `#14234D` outline, the shared face, the `mate-*` group classes, palette colours only.

Files are named by the career's role id (`data-analyst-idle.svg`), so the role id is the deskmate's name in the app.

| Role id | Character | Object |
| --- | --- | --- |
| `data-analyst` | Tally | clipboard with a bar chart |
| `data-scientist` | Fizz | lab flask |
| `business-analyst` | Brief | briefcase with a sticky note |
| `bi-developer` | Dash | desk monitor showing a dashboard |
| `risk-analyst` | Brolly | umbrella |
| `financial-analyst` | Digit | calculator with a paper tape |
| `ml-engineer` | Chip | microchip |
| `product-analyst` | Ace | dartboard with two darts |
| `consultant` | Flip | flip chart with a 2 × 2 grid |

| Pose | When the app shows it | Alt text |
| --- | --- | --- |
| idle | On the shelf; beside the career when nothing is being said | "Tally, the clipboard" |
| talking | While new bubbles appear. `scripts/deskmates.mjs` adds the idle mouth as `.mate-mouth-rest`, and the two mouths swap every 140 ms (none with reduced motion) | "Tally, talking" |
| happy | All seven questions asked | "Tally, happy" |

Run `node scripts/deskmates.mjs && npx prettier --write src/ui/deskmates/art` from `web/` after any change here.
