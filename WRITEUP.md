# MUAC Malnutrition Scanner — Project Writeup

## Problem Statement

Acute malnutrition affects approximately 45 million children under five worldwide. MUAC (Mid-Upper Arm Circumference) screening is the WHO's recommended tool for rapid field detection — it's cheap, fast, and doesn't require weight or age data. However, it still requires physical presence, a MUAC tape, and a trained health worker.

This project explores whether an AI agent can extend that accessibility by analyzing an arm photo and providing a preliminary nutritional screening — grounded in the same WHO thresholds used in the field.

---

## Agent Architecture

### Overview

The agent uses a 3-node pipeline modeled on agentic design principles:

```
[Photo Upload] → [Node 1: Vision Screen] → [Node 2: Risk Reasoner] → [Node 3: Route Decision] → [Result]
```

### Node 1 — Vision Screen

**Tool:** Claude Vision API (`claude-sonnet-4-6`)

The vision node receives a base64-encoded arm photo and a structured prompt. It attempts to:
- Read a numeric MUAC measurement from a visible measuring tape
- Identify the color zone (red/yellow/green) on the tape
- Fall back to visual estimation (arm thinness, muscle wasting) if no tape is visible
- Return `invalid=true` if the image is clearly not an arm photo

Output: `(muac_cm, color_zone, confidence, notes)`

### Node 2 — Risk Reasoner

**Grounding:** `.agents/skills/who-muac-grounding/reference.md`

Thresholds are read from an external reference file (not hardcoded), following grounding best practices. The reasoner:
- Compares the MUAC reading against WHO thresholds for the subject type (child/adult)
- Returns a verdict: `SAM` / `MAM` / `NORMAL` / `INVALID`
- Returns a confidence score (lower for borderline readings)

### Node 3 — Route Decision

If either the vision confidence OR risk confidence falls below the user-configured threshold (default 0.75), the result is **escalated to human review** rather than auto-approved. This is the human-in-the-loop mechanism.

---

## WHO Grounding

| Metric | Child (< 5 years) | Adult (pregnant/lactating) |
|--------|-------------------|---------------------------|
| SAM threshold | < 11.5 cm | < 19.0 cm |
| MAM threshold | 11.5–12.5 cm | 19.0–22.0 cm |
| Normal | ≥ 12.5 cm | ≥ 22.0 cm |

Source: WHO Management of Severe Acute Malnutrition (2013), UNICEF MUAC guidelines.

---

## Results

The agent handles three scenarios:

1. **Tape visible + clear image** → Reads cm directly, high confidence, auto-approved.
2. **No tape, arm visible** → Falls back to color zone estimation, moderate confidence, may escalate.
3. **Blurry / not an arm** → Returns `INVALID`, always escalated.

---

## Limitations

- Accuracy of MUAC reading depends heavily on tape visibility and photo quality.
- Visual estimation without a tape is approximate and should always be escalated.
- Not validated against clinical outcomes — this is a proof-of-concept.
- Field deployment would require calibration against a labeled MUAC dataset.

---

## Impact Potential

If deployed as a mobile-first tool for community health workers:
- No physical MUAC tape required for initial triage
- Works offline-capable (if model hosted locally)
- Provides a standardized, auditable screening record
- Could flag children needing urgent referral in areas with limited health worker access

---

## Tech Stack

- Python + Flask (backend)
- Anthropic Claude Vision API (claude-sonnet-4-6)
- Vanilla HTML/CSS/JS (frontend)
- WHO grounding via local reference.md (agent skill)
