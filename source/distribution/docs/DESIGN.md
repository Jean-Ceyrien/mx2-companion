# MX2 Companion design charter

The base is the website (`docs/`): same fonts, same colours. The app uses these tokens in `distribution/ui/style.css`.

## Logo (validated)

- The interface logo is the `#logo` symbol in `distribution/ui/index.html`: a blue `#4548f5` tile (radius 23/100) with three controls and the word MX2 written sideways.
- Sidebar size: 44 px (30 px in the narrow layout), with an accent shadow at 35 % (`.brand-mark`).
- Always use this tile. Never a plain blue square, and never the dark "two jogs" icon inside the interface.
- The dark "two jogs" icon (`app-icon.png`, `app-symbol.svg`) is only the macOS app icon and the website icon.

## Type

| Role | Font | Size / weight | Tracking |
| --- | --- | --- | --- |
| Page title (h1) | Space Grotesk | 40 / 500 | -0.05em |
| Section title (h2) | Space Grotesk | 18–24 / 500 | -0.03em |
| Text | Manrope | 13–15 / 500 | 0 |
| Labels, kickers | Manrope | 11–12 / 700–800 | +0.04em |

## Colours

| Token | Value | Use |
| --- | --- | --- |
| ground | `#101317` | window background |
| side | `#15191e` | sidebar |
| panel | `#1b2026` | cards, panels |
| sunken | `#242b33` | wells, inactive controls |
| line | `#262d35` | borders |
| ink | `#f4f5f6` | main text |
| muted | `#aab3be` | secondary text |
| faint | `#8a94a0` | hints (4.5:1 on panel and sunken) |
| accent | `#4548f5` (hover `#5a5cf9`, text `#9b9dff`) | selection, primary action |
| paper | `#dbe0e7` | light callouts |
| green / amber / red | `#3fcf8e` / `#e3a560` / `#ff6b70` | ready / pending / error |
| idle | `#6f7883` | empty pad |

Pad mode colours match the MX2 LEDs:
blue `#4c6bff`, magenta `#e14fd6`, orange `#ff8a3d`, cyan `#35d0e0`, green `#3fcf8e`, purple `#a56bff`, yellow `#f2d04b`.

## Space and shape

- Spacing scale: 4, 8, 12, 16, 24, 32, 40 px.
- Radii: 6 (chips), 8 (controls), 10 (pads), 12 (panels).

## Motion

- Easing: `cubic-bezier(.23, 1, .32, 1)`.
- Press: `scale(.97)` in 160 ms. Hover: 150 ms colour only.
- No animation on keyboard actions.
- `prefers-reduced-motion`: fades only, no scale.

## Pads page (mockup A)

- One sentence says who plays the pads (Companion, Traktor or djay Pro); "How it works" is folded.
- The MX2 is drawn: 4 mode buttons (with SHIFT), then the 2 × 4 pads in the mode colour.
- Click a pad, or press it on the MX2, to select it; the inspector on the right edits it.
- A sticky status bar says whether changes still need Install.

## Every page: four zones

Each page uses the same structure as the Pads page:

1. **Header**: the H1 repeats the menu label (Bonus becomes **Pad Memory**, Sound and help becomes **Help**), followed by one sentence. Page actions sit on the right, with one primary button at most.
2. **Stage**: the MX2, drawn the same way on every page (`#0d1014` well, 10 px radius), with a 12 px faint caption under it.
3. **Inspector**: 300 px wide. A kicker, a title, rows, then actions at the bottom.
4. **Status bar**: sticky at the bottom. A dot, the state, a detail, and an action. System state goes here, not in the intro sentence.

Shared rules:
- Use a segmented control for 2–4 choices and a menu beyond that. The selected option is always accent.
- Settings apply right away. Only installing into djay needs a button.
- Danger actions are red text, never a filled button.
- Status dots: green = ready, amber = pending, red = error, idle = inactive. The sidebar and the status bar use the same dots.
- Options keeps only switches. LED colors, the light show and the pads live on their own pages.
- Pressing a physical control selects its counterpart on screen (Pads, later LED colors and Controls).

The full exploration (analysis, mockups A/B/C, charter board) is a private design canvas in the maintainer's Claude account.

## Greyed options (v2)

An option that needs another option or mode is disabled, dimmed, and shows the reason as a pill after its name ("Needs Native mode", "Needs knob and fader pickup"…). Rules live in `blockedBy()` in app.js. The Options page rail lists every value that differs from `option_defaults`, each with its own Reset.
