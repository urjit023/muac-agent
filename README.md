# MUAC Malnutrition Scanner 💪

An AI agent that screens for acute malnutrition by analyzing arm photos using MUAC (Mid-Upper Arm Circumference) methodology — grounded in real WHO standards, with human-in-the-loop escalation for low-confidence results.

Built for the **Agents for Good** track.

---

## The Problem

Acute malnutrition affects 45 million children worldwide, yet frontline health workers in remote areas lack fast, accessible screening tools. MUAC screening is the WHO gold standard — but it requires a physical tape measure and trained personnel. This agent brings AI-assisted MUAC screening to any device with a camera.

---

## How It Works

A 3-node agentic pipeline:

1. **`vision_screen`** — Claude Vision (claude-sonnet-4-6) analyzes the uploaded arm photo, reads the MUAC tape measurement in cm and color zone (red/yellow/green), or estimates nutritional status from visual cues if no tape is visible.

2. **`risk_reasoner`** — Compares the reading against WHO-derived thresholds (grounded in `.agents/skills/who-muac-grounding/reference.md`), classifies as SAM / MAM / Normal, and returns a confidence score.

3. **`route_decision`** — If either vision or risk confidence falls below the threshold (default 0.75), the result is escalated to human review instead of being auto-approved.

---

## Classification (WHO Standards)

| MUAC | Color Zone | Status |
|------|------------|--------|
| < 11.5 cm | 🔴 Red | Severe Acute Malnutrition (SAM) |
| 11.5 – 12.5 cm | 🟡 Yellow | Moderate Acute Malnutrition (MAM) |
| ≥ 12.5 cm | 🟢 Green | Normal / Well-nourished |

Adult thresholds (pregnant/lactating): SAM < 19.0 cm, MAM < 22.0 cm.

---

## Tech Stack

- **Flask** (Python backend)
- **Claude Vision API** (claude-sonnet-4-6) — Anthropic
- **Agent Skills** (WHO MUAC grounding reference)
- **Vanilla JS + HTML** (frontend)

---

## Setup

```bash
pip install -r requirements.txt
```

Create a `.env` file:
```
ANTHROPIC_API_KEY=your_key_here
```

Run:
```bash
python app.py
```

Visit `http://localhost:5000`

---

## Project Structure

```
muac-agent/
├── .agents/skills/who-muac-grounding/reference.md   # WHO thresholds (grounding)
├── templates/index.html                              # Web UI
├── app.py                                            # Agent pipeline
├── requirements.txt
└── README.md
```

---

## Documentation

- [DECISIONS.md](DECISIONS.md) — Design decisions and rationale
- [WRITEUP.md](WRITEUP.md) — Full project writeup

---

## Known Limitations

- MUAC measurement from photos depends on tape being clearly visible; AI estimation without a tape is approximate.
- Not validated as a clinical diagnostic tool — for screening support only.
- SAM results should always be confirmed by a qualified health professional.
- Not deployed to live infrastructure — demonstrated via local execution.

---

## Disclaimer

This tool is for screening support only. All results must be interpreted and confirmed by a qualified health professional. Do not use as a substitute for clinical diagnosis.
