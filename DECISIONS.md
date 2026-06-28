# Design Decisions

## Why MUAC?

MUAC (Mid-Upper Arm Circumference) is the WHO's recommended field screening tool for acute malnutrition. It requires no scale, no height board, and minimal training — making it ideal for community health workers in low-resource settings. A MUAC tape costs under $0.10. This agent extends that accessibility further by enabling screening from a phone photo.

---

## Why Claude Vision instead of Gemini?

We chose Anthropic's `claude-sonnet-4-6` for the vision node because:
- Claude's vision model is strong at reading overlaid text and numeric values on physical objects (like measurement tapes).
- The structured JSON output from Claude is consistent and easy to parse.
- Anthropic's API supports image input via base64 with a clean, well-documented interface.

---

## Why a 3-node pipeline?

Mirroring the structure from agentic design patterns (vision → reasoning → routing):

1. **Separation of concerns** — vision extraction is kept separate from clinical reasoning. If the vision model improves, only node 1 needs updating.
2. **Independent confidence scoring** — each node produces its own confidence, so we can escalate based on either visual uncertainty OR clinical borderline cases.
3. **Human-in-the-loop** — escalation is triggered by low confidence, not just by the result verdict. A clear SAM result with low image quality still gets escalated.

---

## Why a grounding reference file?

The WHO thresholds are stored in `.agents/skills/who-muac-grounding/reference.md` (not hardcoded) because:
- It mirrors real agentic grounding patterns where domain knowledge is externalized.
- A health worker or admin can update the thresholds without touching code.
- It makes the source of truth auditable and transparent.

---

## Two subject types (child vs adult)

WHO uses different MUAC thresholds for children under 5 vs. pregnant/lactating women. Supporting both makes the tool more realistic for field deployment.

---

## Confidence threshold default: 0.75

A threshold of 0.75 (75%) was chosen as default because:
- Too high (e.g. 0.90) would escalate nearly every photo taken in field conditions.
- Too low (e.g. 0.50) would auto-approve results on blurry or ambiguous images.
- 0.75 balances field usability with appropriate caution.
- Users can adjust it via the UI slider.

---

## No database / persistence

Uploads are saved to disk temporarily (with timestamp prefixes to avoid collisions) but there is no database. This keeps the demo focused on the agent pipeline itself.
