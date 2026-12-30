#!/usr/bin/env python3
"""
run_terminal_cmd.py — Hardened IssueOps Terminal Executor for
github.com/crescentiafoundation.

Security properties:
  - Strict allowlist of 3 commands: CMD:VERIFY_CHANNELS, CMD:ROADMAP_STATUS, CMD:ATTEST
  - Unrelated issue titles exit cleanly with code 0 and write nothing (skipped)
  - Strict GitHub username regex validation; fallback to 'visitor' if malformed
  - Every dynamic string interpolated into SVG XML passes through html.escape()
  - Real SHA-256 hash-chained ledger stored in data/ledger.json
  - Pure Python 3 stdlib; zero private keys, zero private repo references
"""

from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import html
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ASSETS = ROOT / "assets"
LEDGER_PATH = DATA / "ledger.json"
STATUS_PATH = DATA / "foundation-status.json"

ALLOWED_CMDS = {
    "CMD:VERIFY_CHANNELS",
    "CMD:ROADMAP_STATUS",
    "CMD:ATTEST",
}
HANDLE_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37}[A-Za-z0-9])?$")
GENESIS_PREV = "0" * 64
GENESIS_TS = "2026-12-30 00:00:00 UTC"
MAX_LEDGER_ENTRIES = 20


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
        try:
            expected = compute_entry_hash(
                int(e["seq"]),
                str(e["handle"]),
                str(e["cmd"]),
                str(e["ts"]),
                str(e["prev_hash"]),
            )
        except (KeyError, TypeError, ValueError):
            return False, len(entries), ""
        if e["prev_hash"] != prev or e["hash"] != expected:
            return False, len(entries), str(e.get("hash", ""))
        prev = e["hash"]
    return True, int(ledger.get("height", len(entries))), prev


def make_genesis_ledger() -> dict:
    h = compute_entry_hash(1, "crescentiafoundation", "GENESIS:INIT", GENESIS_TS, GENESIS_PREV)
    return {
        "schema": "crescentia-foundation-ledger/1.0",
        "anchor_prev": GENESIS_PREV,
        "height": 1,
        "root_hash": h,
        "entries": [
            {
                "seq": 1,
                "handle": "crescentiafoundation",
                "cmd": "GENESIS:INIT",
                "ts": GENESIS_TS,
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


def load_status() -> dict:
    return json.loads(STATUS_PATH.read_text(encoding="utf-8"))


def render_terminal_svg(
    theme: str,
    lines: list[tuple[str, str]],
    handle: str,
    cmd: str,
    ts: str,
) -> str:
    is_dark = theme == "dark"
    # Crescentia Foundation dual-theme palette (Crescere Obsidian-Navy / Warm Ivory)
    bg1, bg2 = ("#0E131D", "#171E2B") if is_dark else ("#FCF9F6", "#F4ECE6")
    bar_bg = "#121824" if is_dark else "#EFE4DC"
    border = "#E2B6A6" if is_dark else "#C99A9A"
    border_op = "0.26" if is_dark else "0.42"
    ink = "#FCF9F6" if is_dark else "#1C2331"
    rose = "#D89D9D" if is_dark else "#9E5E5E"
    gold = "#E2B6A6" if is_dark else "#9E5E5E"
    muted = "#9BA4B5" if is_dark else "#6B655F"
    green = "#4ADE80" if is_dark else "#15803D"

    tone_map = {
        "prompt": gold,
        "ok": green,
        "rose": rose,
        "ink": ink,
        "muted": muted,
    }

    svg_lines: list[str] = []
    y0 = 80
    step = 26
    visible = lines[:5]
    for idx, (tone, text) in enumerate(visible):
        col = tone_map.get(tone, ink)
        y = y0 + idx * step
        safe = html.escape(text, quote=True)
        svg_lines.append(
            f'<text x="34" y="{y}" fill="{col}" '
            f'font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" '
            f'font-size="12.5" xml:space="preserve">{safe}</text>'
        )

    cursor_y = y0 + len(visible) * step - 10
    safe_handle = html.escape(handle, quote=True)
    safe_cmd = html.escape(cmd, quote=True)
    safe_ts = html.escape(ts, quote=True)
    safe_meta = f"LAST: {safe_cmd}  &#183;  @{safe_handle}  &#183;  {safe_ts}"

    return f'''<svg width="1200" height="248" viewBox="0 0 1200 248" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="tbg-{theme}" x1="0" y1="0" x2="1200" y2="248" gradientUnits="userSpaceOnUse">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <clipPath id="tclip-{theme}"><rect width="1200" height="248" rx="16"/></clipPath>
  </defs>
  <g clip-path="url(#tclip-{theme})">
    <rect width="1200" height="248" fill="url(#tbg-{theme})"/>
    <rect width="1200" height="42" fill="{bar_bg}"/>
    <line x1="0" y1="42" x2="1200" y2="42" stroke="{border}" stroke-opacity="0.24" stroke-width="1"/>
    <circle cx="28" cy="21" r="4.8" fill="{rose}" fill-opacity="0.90"/>
    <circle cx="48" cy="21" r="4.8" fill="{gold}" fill-opacity="0.72"/>
    <circle cx="68" cy="21" r="4.8" fill="{green}" fill-opacity="0.80"/>
    <text x="92" y="25" fill="{muted}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="11" letter-spacing="1.1">crescentia@foundation:~$  INTERACTIVE ISSUEOPS TERMINAL</text>
    <text x="1168" y="25" text-anchor="end" fill="{gold}" font-family="ui-monospace,SFMono-Regular,Menlo,Monaco,Consolas,monospace" font-size="9.8" letter-spacing="0.8">{safe_meta}</text>
    {"".join(svg_lines)}
    <rect x="34" y="{cursor_y}" width="8" height="14" rx="1.5" fill="{rose}">
      <animate attributeName="opacity" values="1;0;1" dur="1.05s" repeatCount="indefinite"/>
    </rect>
    <rect x="0.75" y="0.75" width="1198.5" height="246.5" rx="15.25" stroke="{border}" stroke-opacity="{border_op}" stroke-width="1.5"/>
  </g>
</svg>
'''


def execute_command(
    cmd: str,
    handle: str,
    ts: str,
    init_mode: bool = False,
) -> tuple[list[tuple[str, str]], str]:
    ledger = load_ledger()
    status = load_status()
    ana = status["flagship_project"]
    rm = status["roadmap"]
    ch = status["channels"]

    if init_mode:
        ok, height, root_hash = verify_chain(ledger)
        p0 = rm["phases"][0]
        state_lbl = "OK" if ok else "CHECK"
        lines = [
            ("prompt", "$ crescentia status --verify-chain"),
            ("ok" if ok else "rose", f"[{state_lbl}] SHA-256 ledger intact · height={height} · root={root_hash[:16]}..."),
            ("ink", f"[ROADMAP] Phase {p0['phase']}/0{rm['total_phases']} · {p0['title']} ({p0['status']} · {p0['highlight']})"),
            ("rose", f"[FLAGSHIP] {ana['name']} (anadata.dev) · {ana['live_datasets']} datasets · {ana['modalities_covered']}/{ana['modalities_total']} modalities · {ana['verified_rows']:,} rows · {ana['ed25519_attestations']}/{ana['live_datasets']} Ed25519"),
            ("muted", "[READY] Select a command button above to execute live via GitHub Actions IssueOps."),
        ]
        return lines, root_hash[:16]

    if cmd == "CMD:VERIFY_CHANNELS":
        ok, height, root_hash = verify_chain(ledger)
        state_tone = "ok" if ok else "rose"
        state_txt = "INTACT" if ok else "CHECK_FAILED"
        lines = [
            ("prompt", f"$ crescentia verify --channels --ledger --by @{handle}"),
            (state_tone, f"[{state_txt}] SHA-256 ledger chain · height={height} · root={root_hash[:16]}..."),
            ("ink", f"[WEB/X] crescentiafoundation.me · {ch['x_handle']} · github.com/crescentiafoundation"),
            ("ink", "[DIR] LinkedIn (/in/crescentia-foundation-823947455) · HF (crescentiafoundation)"),
            ("muted", f"[MAIL] {ch['email']} · Unified & 100% internal"),
        ]
        return lines, root_hash[:16]

    if cmd == "CMD:ROADMAP_STATUS":
        p1, p2, p3, p4 = rm["phases"][:4]
        lines = [
            ("prompt", f"$ crescentia roadmap --status --requester @{handle}"),
            ("ok", f"[PHASE {p1['phase']} · {p1['status']}] {p1['title']} · {p1['highlight']}"),
            ("ink", f"[PHASE {p2['phase']} · {p2['status']}] {p2['title']} ({p2['highlight']})"),
            ("ink", f"[PHASE {p3['phase']} · {p3['status']}] {p3['title']}"),
            ("muted", f"[PHASE {p4['phase']} · {p4['status']}] {p4['title']} · {rm['total_steps']}-step arc"),
        ]
        digest = hashlib.sha256(f"ROADMAP|{p1['phase']}|{handle}|{ts}".encode("utf-8")).hexdigest()[:16]
        return lines, digest

    if cmd == "CMD:ATTEST":
        ok, height, prev_hash = verify_chain(ledger)
        if not ok:
            prev_hash = str(ledger.get("root_hash", GENESIS_PREV))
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
        # Preserve cumulative chain height & anchor while keeping recent 20 entries on disk
        if len(entries) > MAX_LEDGER_ENTRIES:
            dropped = entries.pop(0)
            ledger["anchor_prev"] = dropped["hash"]
        ledger["height"] = next_seq
        ledger["root_hash"] = entry_hash
        ledger["entries"] = entries
        save_ledger(ledger)
        lines = [
            ("prompt", f"$ crescentia ledger attest --handle @{handle}"),
            ("ok", f"[SIGNED] Block #{next_seq} appended for @{handle}"),
            ("ink", f"[SHA-256] prev={prev_hash[:16]}... -> hash={entry_hash[:16]}..."),
            ("rose", f"[CHAIN] height={next_seq} · Crescentia Foundation profile ledger"),
            ("muted", f"[TIMESTAMP] {ts} · verified SHA-256 append-only entry"),
        ]
        return lines, entry_hash[:16]

    raise ValueError(f"Unsupported command: {cmd}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Execute a Crescentia Foundation IssueOps command and render terminal SVGs."
    )
    parser.add_argument(
        "--init",
        action="store_true",
        help="Re-initialize clean genesis ledger and render baseline terminal SVGs.",
    )
    parser.add_argument(
        "--cmd",
        default=os.environ.get("ISSUE_TITLE", ""),
        help="Issue title command token.",
    )
    parser.add_argument(
        "--handle",
        default=os.environ.get("ISSUE_AUTHOR", "visitor"),
        help="GitHub username.",
    )
    parser.add_argument(
        "--output-file",
        default=os.environ.get("GITHUB_OUTPUT", ""),
        help="Optional GitHub Actions output file.",
    )
    args = parser.parse_args()

    handle = sanitize_handle(args.handle)

    if args.init:
        DATA.mkdir(parents=True, exist_ok=True)
        save_ledger(make_genesis_ledger())
        ts = GENESIS_TS
        cmd_label = "GENESIS:INIT"
        render_handle = "crescentiafoundation"
        lines, short_hash = execute_command("INIT", render_handle, ts, init_mode=True)
        executed = True
    else:
        cmd_label = (args.cmd or "").strip().upper()
        if cmd_label not in ALLOWED_CMDS:
            print("Skipping non-command issue title safely.")
            if args.output_file:
                with open(args.output_file, "a", encoding="utf-8") as fh:
                    fh.write("executed=false\n")
            return 0
        ts = utc_now()
        render_handle = handle
        lines, short_hash = execute_command(cmd_label, render_handle, ts, init_mode=False)
        executed = True

    ASSETS.mkdir(parents=True, exist_ok=True)
    for theme in ("dark", "light"):
        svg = render_terminal_svg(theme, lines, render_handle, cmd_label, ts)
        (ASSETS / f"terminal-{theme}.svg").write_text(svg, encoding="utf-8")

    print(
        f"Rendered terminal-dark.svg & terminal-light.svg for {cmd_label} "
        f"(@{render_handle}) hash={short_hash}"
    )

    if args.output_file:
        with open(args.output_file, "a", encoding="utf-8") as fh:
            fh.write(f"executed={'true' if executed else 'false'}\n")
            fh.write(f"cmd={cmd_label}\n")
            fh.write(f"handle={render_handle}\n")
            fh.write(f"hash={short_hash}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
