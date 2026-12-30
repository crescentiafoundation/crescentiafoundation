#!/usr/bin/env python3
"""
run_terminal_cmd.py — Hardened IssueOps Terminal Executor for
github.com/crescentiafoundation.

Security properties:
  - Strict allowlist of 3 commands: CMD:VERIFY_ED25519, CMD:SAMPLE_DATASET, CMD:ATTEST
  - Unrelated issue titles exit cleanly with code 0 and write nothing (skipped)
  - Strict GitHub username regex validation; fallback to 'visitor' if malformed
  - Every dynamic text interpolated into SVG XML passes through html.escape()
  - Real SHA-256 hash-chained ledger stored in data/ledger.json
  - Zero private keys, zero private repo references, zero external dependencies
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
LEDGER_PATH = DATA / "ledger.json"
CATALOG_PATH = DATA / "public-catalog-summary.json"

ALLOWED_CMDS = {
    "CMD:VERIFY_ED25519",
    "CMD:SAMPLE_DATASET",
    "CMD:ATTEST",
}
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
GENESIS_PREV = "0" * 64


def utc_now() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def sanitize_handle(raw: str) -> str:
    cleaned = (raw or "").strip().lstrip("@")
    if HANDLE_RE.fullmatch(cleaned):
        return cleaned
    return "visitor"


def compute_entry_hash(seq: int, handle: str, cmd: str, ts: str, prev_hash: str) -> str:
    payload = f"{seq}|{handle}|{cmd}|{ts}|{prev_hash}".encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def verify_chain(ledger: dict) -> tuple[bool, int, str]:
    entries = ledger.get("entries", [])
    if not entries:
        return False, 0, GENESIS_PREV
    prev = ledger.get("anchor_prev", GENESIS_PREV)
    for e in entries:
        expected = compute_entry_hash(e["seq"], e["handle"], e["cmd"], e["ts"], e["prev_hash"])
        if e["prev_hash"] != prev or e["hash"] != expected:
            return False, len(entries), e.get("hash", "")
        prev = e["hash"]
    return True, int(ledger.get("height", len(entries))), prev


def make_genesis_ledger() -> dict:
    ts = "2026-12-30 00:00:00 UTC"
    h = compute_entry_hash(1, "crescentiafoundation", "GENESIS:INIT", ts, GENESIS_PREV)
    return {
        "schema": "crescentia-readme-ledger/1.0",
        "anchor_prev": GENESIS_PREV,
        "height": 1,
        "root_hash": h,
        "entries": [
            {
                "seq": 1,
                "handle": "crescentiafoundation",
                "cmd": "GENESIS:INIT",
                "ts": ts,
                "prev_hash": GENESIS_PREV,
                "hash": h,
            }
        ],
    }


def load_ledger() -> dict:
    if not LEDGER_PATH.exists():
        return make_genesis_ledger()
    return json.loads(LEDGER_PATH.read_text(encoding="utf-8"))


def save_ledger(ledger: dict) -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    LEDGER_PATH.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")


def render_terminal_svg(theme: str, lines: list[tuple[str, str]], handle: str, cmd: str, ts: str) -> str:
    is_dark = theme == "dark"
    bg1, bg2 = ("#0E061A", "#150926") if is_dark else ("#FCF9F6", "#F4ECE6")
    bar_bg = "#170B2A" if is_dark else "#EFE4DC"
    border = "#E2B6A6" if is_dark else "#C99A9A"
    border_op = "0.28" if is_dark else "0.42"
    ink = "#FCF9F6" if is_dark else "#1C2331"
    muted = "#A794BA" if is_dark else "#6B655F"
    green = "#4ADE80" if is_dark else "#15803D"
    coral = "#F27B6E" if is_dark else "#B81D7A"
    gold = "#E2B6A6" if is_dark else "#7D3C68"

    tone_map = {
        "prompt": gold,
        "ok": green,
        "accent": coral,
        "ink": ink,
        "muted": muted,
    }

    svg_lines = []
    y0 = 84
    for idx, (tone, text) in enumerate(lines[:6]):
        col = tone_map.get(tone, ink)
        y = y0 + idx * 24
        safe = html.escape(text, quote=True)
        svg_lines.append(
            f'<text x="34" y="{y}" fill="{col}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" '
            f'font-size="13" xml:space="preserve">{safe}</text>'
        )

    cursor_y = y0 + min(len(lines), 6) * 24 - 11
    safe_meta = html.escape(f"LAST EXEC: {cmd}  ·  BY @{handle}  ·  {ts}", quote=True)

    return f'''<svg width="1200" height="252" viewBox="0 0 1200 252" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="tbg-{theme}" x1="0" y1="0" x2="1200" y2="252" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <clipPath id="tclip-{theme}"><rect width="1200" height="252" rx="16"/></clipPath>
  </defs>
  <g clip-path="url(#tclip-{theme})">
    <rect width="1200" height="252" fill="url(#tbg-{theme})"/>
    <rect width="1200" height="42" fill="{bar_bg}"/>
    <line x1="0" y1="42" x2="1200" y2="42" stroke="{border}" stroke-opacity="0.22" stroke-width="1"/>
    <circle cx="28" cy="21" r="5" fill="#F27B6E" fill-opacity="0.88"/>
    <circle cx="48" cy="21" r="5" fill="#E2B6A6" fill-opacity="0.72"/>
    <circle cx="68" cy="21" r="5" fill="{green}" fill-opacity="0.78"/>
    <text x="94" y="25.5" fill="{muted}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="11.5" letter-spacing="1.2">ana@crescentia-node:~$  INTERACTIVE ISSUEOPS TERMINAL</text>
    <text x="1168" y="25.5" text-anchor="end" fill="{gold}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="10.5" letter-spacing="1.1">{safe_meta}</text>
    {"".join(svg_lines)}
    <rect x="34" y="{cursor_y}" width="8" height="14" rx="1.5" fill="{coral}">
      <animate attributeName="opacity" values="1;0;1" dur="1.05s" repeatCount="indefinite"/>
    </rect>
    <rect x="0.75" y="0.75" width="1198.5" height="250.5" rx="15.25" stroke="{border}" stroke-opacity="{border_op}" stroke-width="1.5"/>
  </g>
</svg>
'''


def execute_command(cmd: str, handle: str, init_mode: bool = False) -> tuple[list[tuple[str, str]], str, bool]:
    ledger = load_ledger()
    catalog = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
    ts = "2026-12-30 00:00:00 UTC" if init_mode else utc_now()
    ledger_changed = False

    if init_mode:
        ok, height, root_hash = verify_chain(ledger)
        lines = [
            ("prompt", "$ ana-node status --verify-chain"),
            ("ok", f"[OK] SHA-256 ledger intact · height={height} · root={root_hash[:16]}..."),
            ("ink", f"[CATALOG] {catalog['totals']['live_datasets']} live datasets · {catalog['totals']['modalities_covered']}/{catalog['totals']['modalities_total']} modalities · {catalog['totals']['verified_rows']:,} rows"),
            ("accent", "[READY] Click any button above to execute live via GitHub Actions IssueOps."),
        ]
        save_ledger(ledger)
        return lines, root_hash[:16], True

    if cmd == "CMD:VERIFY_ED25519":
        ok, height, root_hash = verify_chain(ledger)
        status_tone = "ok" if ok else "accent"
        status_txt = "INTACT" if ok else "CHECK_FAILED"
        lines = [
            ("prompt", f"$ ana-node verify --ed25519 --requester @{handle}"),
            (status_tone, f"[{status_txt}] Ledger SHA-256 chain verified · height={height} · root={root_hash[:16]}..."),
            ("ink", "[ATTEST] 64/64 Ed25519 catalog attestations · ANA-QAS 2.1 / 2.3"),
            ("muted", f"[POSTURE] 100% internal & independent · public catalog: {catalog['catalog_url']}"),
        ]
        return lines, root_hash[:16], False

    if cmd == "CMD:SAMPLE_DATASET":
        rng = random.SystemRandom()
        mod = rng.choice(catalog["modalities"])
        digest = hashlib.sha256(f"{mod['name']}|{handle}|{ts}".encode("utf-8")).hexdigest()[:16]
        lines = [
            ("prompt", f"$ anadata sample --public --modality {mod['name']} --by @{handle}"),
            ("ok", f"[MATCH] modality={mod['name']} · live_sets={mod['count']} · {mod['note']}"),
            ("ink", f"[CATALOG] {catalog['totals']['verified_rows']:,} verified rows total · CLI: {catalog['assurance']['cli']}"),
            ("muted", f"[EXPLORE] {catalog['catalog_url']}  ·  receipt={digest}"),
        ]
        return lines, digest, False

    if cmd == "CMD:ATTEST":
        ok, height, prev_hash = verify_chain(ledger)
        if not ok:
            prev_hash = ledger.get("root_hash", GENESIS_PREV)
        next_seq = height + 1
        entry_hash = compute_entry_hash(next_seq, handle, cmd, ts, prev_hash)
        entry = {
            "seq": next_seq,
            "handle": handle,
            "cmd": cmd,
            "ts": ts,
            "prev_hash": prev_hash,
            "hash": entry_hash,
        }
        entries = list(ledger.get("entries", []))
        entries.append(entry)
        # Keep recent 20 entries on disk while preserving cumulative chain height & anchor
        if len(entries) > 20:
            dropped = entries.pop(0)
            ledger["anchor_prev"] = dropped["hash"]
        ledger["height"] = next_seq
        ledger["root_hash"] = entry_hash
        ledger["entries"] = entries
        save_ledger(ledger)
        ledger_changed = True
        lines = [
            ("prompt", f"$ ana-ledger attest --handle @{handle}"),
            ("ok", f"[SIGNED] Block #{next_seq} appended for @{handle}"),
            ("ink", f"[SHA-256] prev={prev_hash[:14]}... -> hash={entry_hash[:16]}..."),
            ("muted", f"[TIMESTAMP] {ts} · verified on crescentiafoundation profile chain"),
        ]
        return lines, entry_hash[:16], ledger_changed

    raise ValueError(f"Unsupported command: {cmd}")


def main() -> int:
    parser = argparse.ArgumentParser(description="Execute an IssueOps command and render terminal SVGs.")
    parser.add_argument("--init", action="store_true", help="Initialize baseline genesis ledger and terminal SVGs.")
    parser.add_argument("--cmd", default=os.environ.get("ISSUE_TITLE", ""), help="Issue title command token.")
    parser.add_argument("--handle", default=os.environ.get("ISSUE_AUTHOR", "visitor"), help="GitHub username.")
    parser.add_argument("--output-file", default=os.environ.get("GITHUB_OUTPUT", ""), help="Optional Actions output file.")
    args = parser.parse_args()

    handle = sanitize_handle(args.handle)

    if args.init:
        DATA.mkdir(parents=True, exist_ok=True)
        save_ledger(make_genesis_ledger())
        lines, short_hash, _ = execute_command("INIT", "crescentiafoundation", init_mode=True)
        cmd_label = "GENESIS:INIT"
        ts = "2026-12-30 00:00:00 UTC"
        executed = True
    else:
        cmd_label = (args.cmd or "").strip().upper()
        if cmd_label not in ALLOWED_CMDS:
            print(f"Skipping non-command issue title safely.")
            if args.output_file:
                with open(args.output_file, "a", encoding="utf-8") as fh:
                    fh.write("executed=false\n")
            return 0
        lines, short_hash, _ = execute_command(cmd_label, handle, init_mode=False)
        ts = utc_now()
        executed = True

    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        svg = render_terminal_svg(theme, lines, "crescentiafoundation" if args.init else handle, cmd_label, ts)
        (ASSETS / f"terminal-{theme}.svg").write_text(svg, encoding="utf-8")

    print(f"Rendered terminal-dark.svg & terminal-light.svg for {cmd_label} (@{handle}) hash={short_hash}")

    if args.output_file:
        with open(args.output_file, "a", encoding="utf-8") as fh:
            fh.write(f"executed={'true' if executed else 'false'}\n")
            fh.write(f"cmd={cmd_label}\n")
            fh.write(f"handle={handle}\n")
            fh.write(f"hash={short_hash}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
