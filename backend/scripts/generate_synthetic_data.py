"""Generate fictional patients (fixed random seed, so output is reproducible).

All names, phones and emails are invented. Phones use the 555 block and emails use example.com.
"""
import json
import random
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data" / "synthetic" / "patients.json"
FIRST_F = ["Malee", "Siriporn", "Kanya", "Ploy", "Naree", "Dara", "Arisa", "Benjamas", "Chalida", "Jintana"]
FIRST_M = ["Somsak", "Anan", "Chatchai", "Niran", "Prasert", "Kittisak", "Wichai", "Thawat", "Ekkachai", "Pakorn"]
LAST = ["Saetang", "Rungroj", "Thongdee", "Suwan", "Jaidee", "Phromma", "Nakhon", "Sukjai", "Kaewkla", "Limthong",
        "Chanthra", "Bunnag", "Yindee", "Sangthong", "Maneerat"]
REASONS = ["Follow-up visit", "Annual health check", "Skin check appointment", "Knee clinic visit", "Child vaccination",
           "Diabetes clinic visit", "New patient consultation", "Requested specialist consultation"]


def main() -> None:
    rng = random.Random(10)
    patients = []
    for i in range(1, 101):
        female = rng.random() < 0.5
        patients.append({
            "full_name": f"{rng.choice(FIRST_F if female else FIRST_M)} {rng.choice(LAST)}",
            "date_of_birth": (date(1945, 1, 1) + timedelta(days=rng.randint(0, 27000))).isoformat(),
            "gender": "female" if female else "male", "phone": f"08{rng.randint(0, 9)}555{i:04d}",
            "email": f"patient{i:03d}@example.com", "preferred_language": rng.choice(["th", "th", "en"]),
            "reason_for_visit": rng.choice(REASONS), "department_index": rng.randint(0, 4)})
    OUT.write_text(json.dumps(patients, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {len(patients)} patients to {OUT}")


if __name__ == "__main__":
    main()
