"""
Quick test for the MUAC agent pipeline.
Usage: python quick_test.py path/to/arm_photo.jpg
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import vision_screen, risk_reasoner, route_decision, get_who_thresholds

def run_test(image_path: str, subject: str = 'child', threshold: float = 0.75):
    print(f"\n{'='*60}")
    print(f"MUAC Malnutrition Scanner — Quick Test")
    print(f"{'='*60}")
    print(f"Image  : {image_path}")
    print(f"Subject: {subject}")
    print(f"Threshold: {threshold}")
    print()

    # Node 1
    print("[Node 1] Running vision screen...")
    muac_cm, color_zone, vision_conf, notes = vision_screen(image_path, subject)
    print(f"  MUAC reading  : {muac_cm} cm")
    print(f"  Color zone    : {color_zone}")
    print(f"  Confidence    : {vision_conf:.2f}")
    print(f"  Notes         : {notes}")
    print()

    # Node 2
    print("[Node 2] Running risk reasoner...")
    sam_threshold, mam_threshold = get_who_thresholds(subject)
    verdict, explanation, risk_conf = risk_reasoner(muac_cm, color_zone, subject)
    print(f"  SAM threshold : {sam_threshold} cm")
    print(f"  MAM threshold : {mam_threshold} cm")
    print(f"  Verdict       : {verdict}")
    print(f"  Explanation   : {explanation}")
    print(f"  Confidence    : {risk_conf:.2f}")
    print()

    # Node 3
    print("[Node 3] Running route decision...")
    escalate, reason = route_decision(vision_conf, risk_conf, threshold)
    final_status = "ESCALATED TO HUMAN REVIEW" if escalate else verdict
    print(f"  Escalate      : {escalate}")
    print(f"  Reason        : {reason}")
    print(f"  Final Status  : {final_status}")
    print(f"\n{'='*60}")
    print(f"RESULT: {final_status}")
    print(f"{'='*60}\n")

if __name__ == '__main__':
    if len(sys.argv) < 2:
        print("Usage: python quick_test.py <image_path> [child|adult] [threshold]")
        sys.exit(1)

    image_path = sys.argv[1]
    subject = sys.argv[2] if len(sys.argv) > 2 else 'child'
    threshold = float(sys.argv[3]) if len(sys.argv) > 3 else 0.75

    run_test(image_path, subject, threshold)
