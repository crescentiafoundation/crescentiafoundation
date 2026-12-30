# Crescentia Foundation Live Edge HUD (Cloudflare Workers)

Zero-commit real-time SVG horizon HUD styled in Crescentia Foundation's Crescere Obsidian-Navy / Warm Ivory palette. It pings `https://crescentiafoundation.me` (`cf: { cacheTtl: 30 }`), measures live edge latency, displays the current UTC timestamp alongside the current roadmap phase (`PHASE 01 / 04`), and renders a dual-theme (`?theme=dark` / `?theme=light`) animated blush-gold horizon sine wave with `Cache-Control: no-cache, no-store, must-revalidate, max-age=0`.

## Deploy in 60 Seconds

```bash
cd edge-hud
npx wrangler login
npx wrangler deploy
```

Note the deployed URL printed by Wrangler (e.g., `https://crescentia-edge-hud.<subdomain>.workers.dev`).

## Connect to `README.md`

Replace the two local fallback HUD paths in `../README.md`:

```html
<source media="(prefers-color-scheme: dark)" srcset="https://crescentia-edge-hud.<subdomain>.workers.dev/?theme=dark">
<img src="https://crescentia-edge-hud.<subdomain>.workers.dev/?theme=light" width="100%" alt="Crescentia Foundation Live Edge Telemetry HUD">
```

Test both modes directly in your browser before pushing:

- Dark: `https://crescentia-edge-hud.<subdomain>.workers.dev/?theme=dark`
- Light: `https://crescentia-edge-hud.<subdomain>.workers.dev/?theme=light`
