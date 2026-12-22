# Contributing to GitHub Profile Circuit

Thanks for wanting to improve **GitHub Profile Circuit**! Bug fixes, new PCB themes, visual refinements, and docs improvements are all welcome.

## Guiding Principles

- **Python 3 stdlib only:** keep `pcb_contrib.py` zero-dependency so the GitHub Action stays fast and server-free.
- **Readable on both dark and light GitHub themes:** every theme should keep strong contrast for pads, text, traces, and signal pulses.
- **Accessible & lightweight SVGs:** keep output valid XML, preserve `role="img"` / `aria-label`, and respect `prefers-reduced-motion`.

## Local Development

No token is needed if you test offline with a saved GraphQL calendar JSON file:

```bash
python3 pcb_contrib.py --username demo --input-json calendar.json
```

Useful variants to check when editing SVG rendering:

```bash
python3 pcb_contrib.py --username demo --input-json calendar.json --show-mcu false
python3 pcb_contrib.py --username demo --input-json calendar.json --animate false
```

To fetch live GitHub data locally instead:

```bash
export GITHUB_TOKEN=ghp_your_token
python3 pcb_contrib.py --username YOUR_USERNAME --chip-label DEV
```

## Adding a New PCB Theme

1. Add a new `Theme` entry to `THEMES` in `pcb_contrib.py` (check contrast across levels `0`–`4`, `muted` text, `trace`, `trace_active`, and `pulse`).
2. Add the new theme name to the `dark_theme` and `light_theme` descriptions in `action.yml`.
3. Update the Inputs table (and optionally Built-in Themes) in `README.md`.
4. Render a preview SVG locally and verify it opens cleanly as valid XML in a browser — attach a screenshot to your PR!

## Submitting a Pull Request

1. Fork the repository and create a branch from `main`.
2. Keep changes focused and small (one feature or fix per PR).
3. Verify generated SVGs parse as valid XML and render cleanly in both `animate: true` and `animate: false` modes (and `show_mcu: false` if you touched layout or traces).
4. Open a pull request describing what changed and including screenshots for any visual update.

## Reporting Bugs or Suggesting Ideas

Use the issue templates under `.github/ISSUE_TEMPLATE/` so bugs and new theme ideas are easy to reproduce and review.
