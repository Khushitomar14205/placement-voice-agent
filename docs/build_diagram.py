"""Render docs/architecture-diagram.png from the ARCHITECTURE.md logic.

No external diagram tool needed: plain matplotlib boxes + arrows.
Run: python3 docs/build_diagram.py  (from the repo root)
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

OUT = Path(__file__).resolve().parent / "architecture-diagram.png"

FIG_W, FIG_H = 14.0, 8.6
fig, ax = plt.subplots(figsize=(FIG_W, FIG_H))
ax.set_xlim(0, 14)
ax.set_ylim(0, 8.6)
ax.axis("off")
fig.patch.set_facecolor("white")

TITLE = "Placement Drive Assistant — Architecture (MOCK data)"
ax.text(7.0, 8.35, TITLE, ha="center", va="center", fontsize=15,
        fontweight="bold", color="#1a1a2e")
ax.text(7.0, 8.02, "Exotel carries the call  •  FastAPI voicebot answers  •  Sarvam speaks & listens  •  SQLite logs every turn",
        ha="center", va="center", fontsize=10, color="#555555")

def box(x, y, w, h, title, body, fc="#eef4ff", ec="#2b5ea7"):
    p = FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.08,rounding_size=0.12",
                       fc=fc, ec=ec, lw=1.4)
    ax.add_patch(p)
    ax.text(x + w / 2, y + h - 0.32, title, ha="center", va="top",
            fontsize=10.5, fontweight="bold", color="#1a1a2e")
    ax.text(x + w / 2, y + h - 0.75, body, ha="center", va="top",
            fontsize=9, color="#333333", linespacing=1.45)

def arrow(x1, y1, x2, y2, label="", dashed=False, color="#2b5ea7"):
    style = "--" if dashed else "-"
    a = FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                        mutation_scale=13, lw=1.5, linestyle=style, color=color,
                        shrinkA=2, shrinkB=2)
    ax.add_patch(a)
    if label:
        ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 0.18, label, ha="center",
                va="bottom", fontsize=8.5, color=color, style="italic")

# --- Row 1: the phone call -------------------------------------------------
box(0.3, 6.3, 2.7, 1.3, "Student phone", "Verified number\n(Exotel trial)", fc="#fff7e6", ec="#b7791f")
box(3.7, 6.3, 2.7, 1.3, "Exotel Voicebot", "AgentStream WebSocket\nstreams caller audio", fc="#ffeef0", ec="#a02735")
box(7.1, 6.3, 2.4, 1.3, "ngrok tunnel", "Public wss URL\n→ localhost:8001", fc="#eef7ee", ec="#2e7d32")
box(10.2, 6.3, 3.5, 1.3, "FastAPI voicebot", "app/voicebot.py\n/stream (WebSocket)", fc="#eef4ff", ec="#2b5ea7")
arrow(3.0, 6.95, 3.7, 6.95, "call")
ax.text(6.55, 6.62, "wss", ha="center", va="top", fontsize=8.5,
        color="#2b5ea7", style="italic")
arrow(6.4, 6.95, 7.1, 6.95)
arrow(9.5, 6.95, 10.2, 6.95, "audio")

# --- Row 2: the brain ------------------------------------------------------
box(10.2, 4.3, 3.5, 1.3, "Dialogue engine", "app/dialogue.py — rule-based\n<0.1 ms in-process", fc="#eef4ff", ec="#2b5ea7")
box(6.4, 4.3, 3.1, 1.3, "Mock data", "34 students • 6 drives • 12 FAQs\nstudents.csv / drives.csv / faq.json", fc="#f3efff", ec="#6a4fa3")
box(2.9, 4.3, 2.8, 1.3, "Sarvam STT (Saaras v4)", "transcribes each utterance\n~0.5–0.9 s on live calls", fc="#f7f7f7", ec="#777777")
arrow(10.6, 6.3, 10.6, 5.6)
ax.text(10.38, 5.95, "text", ha="right", va="center", fontsize=8.5,
        color="#2b5ea7", style="italic")
arrow(10.2, 4.95, 9.5, 4.95, "lookup")
arrow(5.7, 4.95, 6.4, 4.95, "text", dashed=True)

# --- Row 3: the voice back + the log ---------------------------------------
box(10.2, 2.3, 3.5, 1.3, "Sarvam Bulbul TTS", "app/speech.py — greetings pre-cached\n~1.2–2.9 s on live calls\nPCM audio → Exotel (via voicebot)", fc="#eef7ee", ec="#2e7d32")
box(6.4, 2.3, 3.1, 1.3, "DTMF fallback", "Exotel <Gather> keypad flow\nsame dialogue engine\nif speech is unavailable", fc="#fff7e6", ec="#b7791f")
box(2.9, 2.3, 2.8, 1.3, "SQLite call log", "calls / turns / jobs\nID • timestamps • transcript\nlatency per turn", fc="#f3efff", ec="#6a4fa3")
arrow(13.1, 4.3, 13.1, 3.6)
ax.text(12.88, 3.95, "reply text", ha="right", va="center", fontsize=8.5,
        color="#2b5ea7", style="italic")
arrow(10.2, 2.95, 9.5, 2.95, "speech unavailable", dashed=True, color="#b7791f")

# --- Row 4: outbound + simulator ------------------------------------------
box(0.3, 0.35, 4.0, 1.3, "Outbound trigger", "POST /exotel/outbound\nor data/outbound_list.csv",
    fc="#ffeef0", ec="#a02735")
box(4.9, 0.35, 4.3, 1.3, "Outbound worker", "app/exotel.py — Semaphore(5)\nmax 5 parallel • dedup • retries ×2 (5 s, 15 s)\ndials Exotel (top row) via Calls/connect",
    fc="#ffeef0", ec="#a02735")
box(9.8, 0.35, 3.9, 1.3, "Simulator (no phone)", "static/simulator.html → POST /api/simulate/turn\nsame dialogue code path",
    fc="#f7f7f7", ec="#777777")
arrow(4.3, 1.0, 4.9, 1.0, "jobs")
# simulator up to FastAPI: clear vertical lane at x=9.9 (right of the
# row-2/row-3 boxes, which end at x=9.5), then a short jog into FastAPI.
arrow(9.9, 1.65, 9.9, 6.95, "", dashed=True, color="#777777")
arrow(9.9, 6.95, 10.2, 6.95, "", dashed=True, color="#777777")
ax.text(10.02, 4.3, "HTTP", ha="left", va="center", fontsize=8.5,
        color="#777777", style="italic", rotation=90)

ax.text(7.0, 0.02, "Limitations (honest): Exotel trial — verified numbers only  •  Mock data only  •  Gemini not used in v1 (rule-based only)  •  Twilio path kept as fallback code",
        ha="center", va="bottom", fontsize=8.5, color="#666666")

plt.tight_layout(pad=0.3)
plt.savefig(OUT, dpi=200, bbox_inches="tight")
print(f"Wrote {OUT} ({OUT.stat().st_size} bytes)")
