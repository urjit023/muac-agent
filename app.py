import os
import re
import json
import time
from dotenv import load_dotenv
from flask import Flask, jsonify, request, render_template
from google import genai
from google.genai import types
from PIL import Image

load_dotenv()

app = Flask(__name__)

# Gemini client
_gemini_client = genai.Client(api_key=os.getenv("GEMINI_API_KEY"))

# Path to WHO grounding reference
REFERENCE_FILE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    '.agents', 'skills', 'who-muac-grounding', 'reference.md'
)

UPLOADS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'uploads')
ALLOWED_EXTENSIONS = {'.jpg', '.jpeg', '.png'}
MAX_FILE_BYTES = 10 * 1024 * 1024  # 10 MB


# ─────────────────────────────────────────────────────────────
# GROUNDING: Read WHO thresholds from reference.md
# ─────────────────────────────────────────────────────────────

def get_who_thresholds(subject: str = 'child'):
    if subject.lower() == 'adult':
        defaults = (19.0, 22.0)
        sam_pattern = r'MUAC_ADULT_SAM_THRESHOLD_CM\s*=\s*([0-9.]+)'
        mam_pattern = r'MUAC_ADULT_MAM_THRESHOLD_CM\s*=\s*([0-9.]+)'
    else:
        defaults = (11.5, 12.5)
        sam_pattern = r'MUAC_SAM_THRESHOLD_CM\s*=\s*([0-9.]+)'
        mam_pattern = r'MUAC_MAM_THRESHOLD_CM\s*=\s*([0-9.]+)'

    if not os.path.exists(REFERENCE_FILE_PATH):
        return defaults

    try:
        with open(REFERENCE_FILE_PATH, 'r', encoding='utf-8') as f:
            content = f.read()
        sam_match = re.search(sam_pattern, content, re.IGNORECASE)
        mam_match = re.search(mam_pattern, content, re.IGNORECASE)
        sam = float(sam_match.group(1)) if sam_match else defaults[0]
        mam = float(mam_match.group(1)) if mam_match else defaults[1]
        return (sam, mam)
    except Exception as e:
        app.logger.error(f"Error reading reference.md: {e}")
        return defaults


# ─────────────────────────────────────────────────────────────
# NODE 1: Vision Screen
# ─────────────────────────────────────────────────────────────

def vision_screen(image_path: str, subject: str = 'child'):
    try:
        img = Image.open(image_path)
    except Exception as e:
        app.logger.error(f"vision_screen: cannot open image '{image_path}': {e}")
        return None, 'unknown', 0.0, 'Could not open image file.'

    subject_label = 'child under 5' if subject == 'child' else 'adult (pregnant/lactating woman)'

    prompt = (
        f"You are a MUAC (Mid-Upper Arm Circumference) malnutrition screening assistant. "
        f"You are analyzing a photo of the upper arm of a {subject_label}.\n\n"
        "Your task:\n"
        "1. If a MUAC measuring tape is visible on the arm, read the measurement in centimeters "
        "   AND identify the color zone at the measurement point (red, yellow, or green).\n"
        "2. If no MUAC tape is visible, estimate nutritional status from visual cues "
        "   (arm thinness, muscle wasting, skin condition) and report color_zone only.\n"
        "3. If the image is not of a human arm or is completely unusable, set invalid to true.\n\n"
        "Respond ONLY with a valid JSON object in this exact format:\n"
        '{"muac_cm": <number or null>, "color_zone": "red|yellow|green|unknown", '
        '"confidence": <0.0-1.0>, "tape_visible": <true|false>, '
        '"invalid": <true|false>, "notes": "<brief observation>"}\n\n'
        "Confidence reflects: image clarity + whether tape is visible + certainty of reading. "
        "Set invalid=true only if the image is clearly not an arm photo."
    )

    try:
        response = _gemini_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[prompt, img],
            config=types.GenerateContentConfig(temperature=0),
        )
        raw_text = response.text.strip()
    except Exception as e:
        app.logger.error(f"vision_screen: Gemini API call failed: {e}")
        return None, 'unknown', 0.0, f'API error: {str(e)}'

    try:
        cleaned = re.sub(r'^```[a-zA-Z]*\n?', '', raw_text)
        cleaned = re.sub(r'\n?```$', '', cleaned).strip()
        data = json.loads(cleaned)

        muac_cm = float(data['muac_cm']) if data.get('muac_cm') is not None else None
        color_zone = str(data.get('color_zone', 'unknown')).lower()
        confidence = float(data.get('confidence', 0.0))
        confidence = max(0.0, min(1.0, confidence))
        invalid = bool(data.get('invalid', False))
        notes = str(data.get('notes', ''))

        if invalid:
            return None, 'unknown', 0.0, notes

        return muac_cm, color_zone, confidence, notes

    except Exception as e:
        app.logger.error(f"vision_screen: could not parse response '{raw_text}': {e}")
        return None, 'unknown', 0.0, 'Could not parse AI response.'


# ─────────────────────────────────────────────────────────────
# NODE 2: Risk Reasoner
# ─────────────────────────────────────────────────────────────

def risk_reasoner(muac_cm, color_zone: str, subject: str = 'child'):
    sam_threshold, mam_threshold = get_who_thresholds(subject)

    if muac_cm is not None:
        if muac_cm < 5.0 or muac_cm > 50.0:
            return 'INVALID', f"MUAC reading of {muac_cm:.1f} cm is outside plausible range (5–50 cm).", 0.95

        if muac_cm < sam_threshold:
            verdict = 'SAM'
            explanation = (
                f"MUAC of {muac_cm:.1f} cm is below the WHO SAM threshold of {sam_threshold:.1f} cm. "
                f"This indicates Severe Acute Malnutrition. Immediate medical referral is required."
            )
            risk_confidence = 0.97 if abs(muac_cm - sam_threshold) > 0.5 else 0.85
        elif muac_cm < mam_threshold:
            verdict = 'MAM'
            explanation = (
                f"MUAC of {muac_cm:.1f} cm is between {sam_threshold:.1f} cm and {mam_threshold:.1f} cm. "
                f"This indicates Moderate Acute Malnutrition. Nutritional support is recommended."
            )
            risk_confidence = 0.97 if abs(muac_cm - mam_threshold) > 0.3 else 0.82
        else:
            verdict = 'NORMAL'
            explanation = (
                f"MUAC of {muac_cm:.1f} cm meets or exceeds the WHO normal threshold of {mam_threshold:.1f} cm. "
                f"The individual appears well-nourished."
            )
            risk_confidence = 0.95 if muac_cm > mam_threshold + 0.5 else 0.83

        return verdict, explanation, risk_confidence

    color_map = {
        'red': ('SAM', f"Red color zone on MUAC tape indicates Severe Acute Malnutrition (< {sam_threshold} cm). Immediate referral needed.", 0.75),
        'yellow': ('MAM', f"Yellow color zone on MUAC tape indicates Moderate Acute Malnutrition ({sam_threshold}–{mam_threshold} cm). Nutritional support recommended.", 0.75),
        'green': ('NORMAL', f"Green color zone on MUAC tape indicates normal nutritional status (≥ {mam_threshold} cm).", 0.75),
    }

    if color_zone in color_map:
        return color_map[color_zone]

    return 'INVALID', "Unable to determine nutritional status. Image may be unclear, not an arm photo, or no MUAC tape visible with insufficient visual cues.", 0.90


# ─────────────────────────────────────────────────────────────
# NODE 3: Route Decision (Human-in-the-loop)
# ─────────────────────────────────────────────────────────────

def route_decision(vision_confidence: float, risk_confidence: float, threshold: float = 0.75):
    reasons = []
    if vision_confidence < threshold:
        reasons.append(
            f"Vision confidence ({vision_confidence:.2f}) below threshold ({threshold:.2f}) — "
            "image may be blurry, arm not clearly visible, or MUAC tape absent"
        )
    if risk_confidence < threshold:
        reasons.append(
            f"Risk assessment confidence ({risk_confidence:.2f}) below threshold ({threshold:.2f}) — "
            "reading is borderline or ambiguous"
        )

    if reasons:
        return True, " | ".join(reasons)
    return False, "Confidence levels acceptable. Assessment auto-approved."


# ─────────────────────────────────────────────────────────────
# ROUTES
# ─────────────────────────────────────────────────────────────

@app.route('/')
def index():
    return render_template('index.html')


@app.route('/api/analyze', methods=['POST'])
def analyze():
    subject = request.form.get('subject', 'child').strip().lower()
    threshold = float(request.form.get('threshold', 0.75))

    if subject not in ('child', 'adult'):
        return jsonify({'error': "Invalid subject. Must be 'child' or 'adult'."}), 400

    photo_file = request.files.get('photo')
    if not photo_file or photo_file.filename == '':
        return jsonify({'error': 'An arm photo is required (field name: photo).'}), 400

    _, ext = os.path.splitext(photo_file.filename.lower())
    if ext not in ALLOWED_EXTENSIONS:
        return jsonify({'error': f"Unsupported file type '{ext}'. Only .jpg and .png accepted."}), 400

    file_bytes = photo_file.read()
    if len(file_bytes) > MAX_FILE_BYTES:
        return jsonify({'error': "File exceeds 10 MB limit."}), 400

    os.makedirs(UPLOADS_DIR, exist_ok=True)
    safe_name = os.path.basename(photo_file.filename)
    timestamped_name = f"{int(time.time() * 1000)}_{safe_name}"
    save_path = os.path.join(UPLOADS_DIR, timestamped_name)
    with open(save_path, 'wb') as f:
        f.write(file_bytes)

    muac_cm, color_zone, vision_confidence, vision_notes = vision_screen(save_path, subject)
    sam_threshold, mam_threshold = get_who_thresholds(subject)
    verdict, explanation, risk_confidence = risk_reasoner(muac_cm, color_zone, subject)
    escalate, route_reason = route_decision(vision_confidence, risk_confidence, threshold)

    if verdict == 'INVALID':
        final_status = 'INVALID — Please retake photo'
        escalate = True
        route_reason = 'Image invalid or unreadable. Human review required.'
    elif escalate:
        final_status = 'ESCALATED TO HEALTH WORKER REVIEW'
    else:
        final_status = verdict

    color_map = {'SAM': 'red', 'MAM': 'yellow', 'NORMAL': 'green', 'INVALID': 'gray'}
    result_color = color_map.get(verdict, 'gray')

    return jsonify({
        'input': {'subject': subject, 'threshold': threshold, 'photo_saved': timestamped_name},
        'vision_screen': {
            'muac_cm': muac_cm,
            'color_zone': color_zone,
            'tape_visible': muac_cm is not None,
            'confidence': vision_confidence,
            'notes': vision_notes
        },
        'risk_reasoner': {
            'sam_threshold_cm': sam_threshold,
            'mam_threshold_cm': mam_threshold,
            'verdict': verdict,
            'explanation': explanation,
            'confidence': risk_confidence
        },
        'routing': {
            'escalate': escalate,
            'reason': route_reason,
            'final_status': final_status
        },
        'ui': {'result_color': result_color, 'final_status': final_status}
    })


@app.route('/api/reference', methods=['GET'])
def reference_api():
    content = ''
    if os.path.exists(REFERENCE_FILE_PATH):
        try:
            with open(REFERENCE_FILE_PATH, 'r', encoding='utf-8') as f:
                content = f.read()
        except Exception as e:
            return jsonify({'error': str(e)}), 500

    child_thresholds = get_who_thresholds('child')
    adult_thresholds = get_who_thresholds('adult')

    return jsonify({
        'content': content,
        'thresholds': {
            'child': {'sam_cm': child_thresholds[0], 'mam_cm': child_thresholds[1]},
            'adult': {'sam_cm': adult_thresholds[0], 'mam_cm': adult_thresholds[1]}
        }
    })


if __name__ == '__main__':
    app.run(debug=True, port=5000)
