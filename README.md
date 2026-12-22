# GitHub Profile Circuit

**Every commit leaves a trace.**

Turn your GitHub contribution graph into an animated printed circuit board.

[![GitHub Marketplace](https://img.shields.io/badge/GitHub%20Marketplace-GitHub%20Profile%20Circuit-b8963e?logo=github&logoColor=white&style=flat-square)](https://github.com/marketplace/actions/github-profile-circuit)
[![Release](https://img.shields.io/github/v/release/MatinBodaghi/github-profile-circuit?style=flat-square&color=2a2d32)](https://github.com/MatinBodaghi/github-profile-circuit/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-2a2d32?style=flat-square)](LICENSE)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-light.svg" />
  <img alt="GitHub Profile Circuit live demo" src="https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-dark.svg" />
</picture>

## Why GitHub Profile Circuit?

- **Clean & readable at a glance:** empty days render as bare PCB vias, levels 1–2 as two-terminal SMD pads, and levels 3–4 as circular ENIG pads — connected by copper traces.
- **Optional `U1` QFP chip** on the left routing 7 bus traces into the 53×7 array, with customizable `chip_label`.
- **Horizontal signal pulses** flowing left-to-right from `U1` across the PCB trace rails (respects `prefers-reduced-motion` and can be disabled).
- **Zero external servers:** outputs `pcb-dark.svg` and `pcb-light.svg` directly inside your repository using Python 3 stdlib only.

---

## Quick Start (30 seconds)

### 1. Add `.github/workflows/github-profile-circuit.yml` to your profile repo (`username/username`)

```yaml
name: Update PCB Contribution Graph

on:
  schedule:
    - cron: "0 0 * * *"
  workflow_dispatch:

permissions:
  contents: write

jobs:
  pcb:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4

      - uses: MatinBodaghi/github-profile-circuit@v1
        with:
          username: ${{ github.repository_owner }}
          chip_label: ${{ github.repository_owner }}
          # Works out of the box for public contributions (no secrets needed).
          # Optional: add a PAT secret with `read:user` to include private contributions.
          # github_token: ${{ secrets.PCB_TOKEN }}

      - name: Commit generated SVGs
        run: |
          git add dist/pcb-dark.svg dist/pcb-light.svg
          if git diff --cached --quiet; then exit 0; fi
          git config user.name "github-actions[bot]"
          git config user.email "41898282+github-actions[bot]@users.noreply.github.com"
          git commit -m "chore: update PCB contribution graph"
          git push
```

### 2. Embed in your `README.md`

```html
<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./dist/pcb-dark.svg" />
  <source media="(prefers-color-scheme: light)" srcset="./dist/pcb-light.svg" />
  <img alt="PCB contribution graph" src="./dist/pcb-dark.svg" />
</picture>
```

---

## Inputs

| Input | Default | Description |
| :--- | :--- | :--- |
| `username` | `github.repository_owner` | GitHub username to fetch |
| `github_token` | `github.token` | Token for GraphQL API (use a PAT with `read:user` for private contributions) |
| `dark_theme` | `matte-black` | `matte-black`, `fr4-green`, `osh-purple`, `solder-blue`, `silk-cream` |
| `light_theme` | `silk-cream` | `silk-cream`, `matte-black`, `fr4-green`, `osh-purple`, `solder-blue` |
| `out_dark` | `dist/pcb-dark.svg` | Output path for the dark SVG |
| `out_light` | `dist/pcb-light.svg` | Output path for the light SVG |
| `show_mcu` | `true` | Render the left `U1` QFP chip and 7 bus traces |
| `chip_label` | `username` | Short text printed on chip `U1` (first 8 chars if omitted, max 10 chars) |
| `animate` | `true` | Subtle horizontal CSS signal pulses flowing left-to-right across the PCB |
| `show_stats_footer` | `true` | Display `active days · longest streak` on bottom left |

---

## Built-in Themes

**`matte-black`** *(default dark)*
![matte-black theme](https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-dark.svg)

**`silk-cream`** *(default light)*
![silk-cream theme](https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-light.svg)

**`fr4-green`**
![fr4-green theme](https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-fr4-green.svg)

**`osh-purple`**
![osh-purple theme](https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-osh-purple.svg)

**`solder-blue`**
![solder-blue theme](https://raw.githubusercontent.com/MatinBodaghi/github-profile-circuit/main/dist/pcb-solder-blue.svg)

---

## Local Usage

```bash
export GITHUB_TOKEN=ghp_your_token
python3 pcb_contrib.py --username YOUR_USERNAME --chip-label DEV
```

Or test offline from a saved GraphQL response:

```bash
python3 pcb_contrib.py --username demo --input-json calendar.json --show-mcu false
```

## Contributing

Contributions, bug reports, and new PCB theme ideas are welcome! See [CONTRIBUTING.md](CONTRIBUTING.md) for local setup and theme guidelines, or open an [issue](https://github.com/MatinBodaghi/github-profile-circuit/issues).

## License

[MIT](LICENSE) — Built by [Matin Bodaghi](https://github.com/MatinBodaghi).
