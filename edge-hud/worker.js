// edge-hud/worker.js — Zero-commit live SVG horizon HUD for Crescentia Foundation
// Deploy on Cloudflare Workers free tier (100k req/day).
// Usage in README.md:
//   Dark:  https://<your-worker>.workers.dev/?theme=dark
//   Light: https://<your-worker>.workers.dev/?theme=light

function esc(value) {
  return String(value)
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

export default {
  async fetch(request) {
    const url = new URL(request.url);
    const theme = url.searchParams.get('theme') === 'light' ? 'light' : 'dark';
    const isDark = theme === 'dark';

    const t0 = Date.now();
    let status = 'OPERATIONAL';
    let statusColor = isDark ? '#4ADE80' : '#15803D';
    let latency = 18;

    try {
      const res = await fetch('https://crescentiafoundation.me', {
        method: 'GET',
        headers: { 'User-Agent': 'Crescentia-Edge-HUD/1.0' },
        cf: { cacheTtl: 30, cacheEverything: false },
      });
      latency = Math.max(1, Date.now() - t0);
      if (!res.ok) {
        status = `HTTP ${res.status}`;
        statusColor = isDark ? '#E2B6A6' : '#9E5E5E';
      }
    } catch {
      latency = Math.max(1, Date.now() - t0);
      status = 'CHECKING';
      statusColor = isDark ? '#D89D9D' : '#9E5E5E';
    }

    const utc = new Date().toISOString().slice(11, 19) + ' UTC';
    // Crescentia Foundation dual-theme palette (Crescere Obsidian-Navy / Warm Ivory)
    const bg1 = isDark ? '#0E131D' : '#FCF9F6';
    const bg2 = isDark ? '#171E2B' : '#F4ECE6';
    const border = isDark ? '#E2B6A6' : '#C99A9A';
    const ink = isDark ? '#FCF9F6' : '#1C2331';
    const muted = isDark ? '#9BA4B5' : '#6B655F';
    const wave = isDark ? '#E2B6A6' : '#9E5E5E';
    const waveDim = isDark ? '#D89D9D' : '#D89D9D';

    // Modulate horizon sine wave amplitude subtly by measured latency
    const amp = Math.min(18, Math.max(9, Math.round(9 + latency / 95)));
    const yHi = 36 - amp;
    const yLo = 36 + amp;

    const line = `CRESCENTIAFOUNDATION.ME: ${esc(status)}  &#183;  EDGE ${latency}ms  &#183;  ${esc(utc)}  &#183;  PHASE 01 / 04`;

    const svg = `<svg width="1200" height="72" viewBox="0 0 1200 72" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="hud-bg" x1="0" y1="0" x2="1200" y2="72" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="${bg1}"/>
      <stop offset="100%" stop-color="${bg2}"/>
    </linearGradient>
    <linearGradient id="hud-wave" x1="932" y1="0" x2="1166" y2="0" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="${waveDim}" stop-opacity="0.22"/>
      <stop offset="48%" stop-color="${wave}" stop-opacity="0.96"/>
      <stop offset="100%" stop-color="${waveDim}" stop-opacity="0.30"/>
    </linearGradient>
  </defs>
  <rect x="0.75" y="0.75" width="1198.5" height="70.5" rx="14" fill="url(#hud-bg)" stroke="${border}" stroke-opacity="${isDark ? '0.26' : '0.42'}" stroke-width="1.5"/>
  <circle cx="34" cy="36" r="8" fill="${statusColor}" fill-opacity="0.18">
    <animate attributeName="r" values="6;11;6" dur="2.2s" repeatCount="indefinite"/>
    <animate attributeName="fill-opacity" values="0.26;0.05;0.26" dur="2.2s" repeatCount="indefinite"/>
  </circle>
  <circle cx="34" cy="36" r="4.2" fill="${statusColor}"/>
  <text x="54" y="40.5" fill="${ink}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="12.5" font-weight="500" letter-spacing="1.35">${line}</text>
  <line x1="876" y1="18" x2="876" y2="54" stroke="${border}" stroke-opacity="${isDark ? '0.20' : '0.32'}" stroke-width="1"/>
  <text x="896" y="40" fill="${muted}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="10.5" letter-spacing="1.3">LIVE</text>
  <path d="M938 36 Q952 ${yHi} 966 36 T994 36 T1022 36 T1050 36 T1078 36 T1106 36 T1134 36 T1162 36"
        stroke="url(#hud-wave)" stroke-width="1.75" fill="none" stroke-linecap="round" stroke-dasharray="16 8">
    <animate attributeName="stroke-dashoffset" from="0" to="-48" dur="1.35s" repeatCount="indefinite"/>
  </path>
  <path d="M938 36 Q952 ${yLo} 966 36 T994 36 T1022 36 T1050 36 T1078 36 T1106 36 T1134 36 T1162 36"
        stroke="${waveDim}" stroke-opacity="0.30" stroke-width="1" fill="none"/>
</svg>`;

    return new Response(svg, {
      status: 200,
      headers: {
        'Content-Type': 'image/svg+xml; charset=utf-8',
        'Cache-Control': 'no-cache, no-store, must-revalidate, max-age=0',
        Pragma: 'no-cache',
        Expires: '0',
      },
    });
  },
};
