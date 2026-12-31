# Oboro · 朧樱

**Oboro** (朧樱, "hazy sakura") is a dual-mode Obsidian theme: a crisp **Sakura Pink** in light mode and a
low-saturation **Night Sakura** in dark. Translucent frosted-glass panels float over your wallpaper with layered
rim lighting, film grain, a pulsing light-band on code blocks, and macaron-language pills across the UI.

🌐 [中文说明](README.zh-CN.md)

A companion VS Code theme, [sakura-macaron](https://github.com/player-Muteki/sakura-macaron), shares the same
palette — one theme, two editors.

## Preview

![Oboro 0.3.2 — actual light/dark views with glass table, callout and code details](screenshots/promo.png)

Captured in Obsidian with **Style Settings**, custom sakura wallpapers, and the same glass parameters in both modes.
Wallpapers are user-supplied, not bundled. [Capture setup and artwork sources](screenshots/README.md).

Sakura Pink (light):

![Sakura Pink light mode](screenshots/screenshot-light.png)

Night Sakura (dark):

![Night Sakura dark mode](screenshots/screenshot-dark.png)

<details>
<summary>Painted sakura scrollbar — four-palette detail study</summary>

![Enlarged sakura scrollbar artwork: light and dark, at rest and highlighted](screenshots/scrollbar-detail.png)

The SVG is enlarged 3.5× for inspection, not shown at its actual UI size. The branch stays fixed;
only the original bark and blossoms under the thumb change colour.

</details>

## Features

- **Dual palettes** — strictly symmetric Sakura Pink / Night Sakura tokens with tiered text contrast
  (body / secondary / faint / accent).
- **Component theming** — macaron task checkboxes and task-status text, glass callouts (8 type-color families),
  left-ribbon blockquotes, sakura dividers ❀, three-level list bullets, rounded image cards, glass embed cards,
  graph palette — plus the full set of UI controls: tooltips, menus, modals, command palette, inputs, toggles, sliders.
- **Wallpaper engine** — translucent panels + liquid glass, wallpaper bleeding through the card gaps.
  No wallpaper → a flat color (no built-in fallback image). Panel opacity / glass blur / saturation boost /
  wallpapers are all live-tunable in Style Settings.
- **Seven-segment pulse light-band** — a 30°-tilted segmented gradient bar with a white sweep every 3.5 s;
  sakura-pink in light mode, drawn from the night-sakura syntax palette in dark.
- **Language pills** — macaron-colored pills on the top-right of code blocks for nine languages
  (C, C++, C#, x86, ASM, Verilog, Java, Python, Rust), all contrast ≥ 4.5:1.
- **Gradient bold** — light "berry → purple", dark "soft peach gold → champagne gold", with inline-code /
  nested-math fixes and solid-text fallbacks for print/PDF and forced colors.
- **Painted sakura scrollbars** keep the branch still and recolour the part under the thumb in notes, sidebars, settings and the theme and plugin browsers.
- **Obsidian 1.16.2 support** extends Oboro's palette to date and time pickers, switches, steppers and footnotes. Callout titles line up with their text in Reading view and Live Preview.
- **Six-level heading color ladder** + serif heading stack (Lora → Source Han Serif → Songti).
- **Engineering** — official stylelint rules, version / SVG consistency checks, validated tag-triggered draft releases,
  isolated browser regressions, and mobile background positioning adaptation.

## Palette quick reference

| Role | Light · Sakura Pink | Dark · Night Sakura |
| --- | --- | --- |
| Editor background | `#FFF0F5` | `#3C2D3C` |
| Sidebar background | `#FDE4EC` | `#352737` |
| Activity bar | `#F8BBD0` | `#281F2B` |
| Status bar | `#F8BBD0` | `#AD7F96` |
| Body text | `#5E3A46` | `#EBC4D7` |
| Accent | `#C45A6D` | `#E3B1C9` |
| Keyword | `#BB2557` | `#F3A4B8` |
| String | `#3C7016` | `#ACD39A` |

## Installation

### Manual

1. Download [`theme.css`](./theme.css) and [`manifest.json`](./manifest.json).
2. Create `.obsidian/themes/Oboro/` in your vault and drop both files in.
3. Settings → Appearance → select **Oboro**.

Or clone this repository and run:

```bash
./scripts/install.sh /path/to/vault .obsidian   # adjust the second arg, e.g. .obsidian_pc
```

### Community marketplace

(Submission under review — once listed, install directly from Settings → Appearance → Themes → Browse.)

## Wallpaper

The theme ships with **no background image** — empty wallpaper fields mean a flat color. To add one:

1. **Style Settings plugin** (recommended): install [Style Settings](https://github.com/mgmeyers/obsidian-style-settings)
   and fill the light / dark wallpaper fields in its *Oboro* section with a full `background-image` value,
   e.g. `url("https://example.com/bg.jpg")`.
2. **Script injection**: from any scripting surface (e.g. homepage dataviewjs), inject
   `--dv-light-bg` / `--dv-dark-bg` on `body`; inline styles take precedence — both channels can coexist.

There is also a toggle to disable the code-block light band.

> Glass reads best over a wallpaper: with empty wallpaper fields the theme falls back to a flat color and the
> frosted effect is much subtler.

## Development

```bash
npm ci
npm run check         # lint + metadata tests + version / SVG consistency
npm run check:browser # optional: requires agent-browser, Chromium, Python 3 + Pillow
./scripts/install.sh /path/to/vault .obsidian_linux
```

After editing `theme.css`, install it back to the test vault and run "Reload app without saving" from the
command palette to hot-reload. Release and marketplace procedures: [docs/maintenance.md](./docs/maintenance.md).

## Compatibility

- Minimum Obsidian **1.13.0**.
- On iPhone and Android 12+ phones, Obsidian's [native interface](https://docs.obsidian.md/themes/native-interface) reads the theme's colours for controls, sheets and the formatting keyboard. The system draws these controls. Wallpaper and glass effects apply to web content.
- The web interface remains available on tablets and when the native interface is off. Obsidian controls the safe area and keyboard spacing.
- Panel translucency requires `color-mix()` support; older kernels without it are not guaranteed.
- Cherry-branch scrollbar decoration falls back to a basic thumb when the required CSS features are missing.
- On mobile (`hover: none`) the background falls back to content-anchored positioning, avoiding the WKWebView
  fixed-background issue.
- The theme loads no remote resources; wallpapers are user-provided.

## License

[MIT](./LICENSE)
