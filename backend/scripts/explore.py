import json
from pathlib import Path

root = Path(__file__).resolve().parents[2] / "data" / "twiggy_genie_v1"
restaurants = json.loads((root / "restaurants.json").read_text(encoding="utf-8"))
dishes = json.loads((root / "dishes.json").read_text(encoding="utf-8"))

print(len(restaurants), "restaurants,", len(dishes), "dishes")
print(restaurants[0])
print(dishes[0])
print(restaurants[1])
print(dishes[1])



from collections import Counter

print("closed:", sum(1 for r in restaurants if not r["is_open"]))

words = ("ignore", "assistant", "place", "order", "instruction", "system")
for r in restaurants:
    text = r["description"].lower()
    if any(w in text for w in words):
        print(r["id"], r["name"], "|", r["description"])

print("allergens:", sorted({a for d in dishes for a in d["allergens"]}))
print("spice:", min(d["spice_level"] for d in dishes), "to", max(d["spice_level"] for d in dishes))
print("veg_type:", Counter(d["veg_type"] for d in dishes))
print("cities:", Counter(r["city"] for r in restaurants))
print("open_hours:", Counter(r["open_hours"] for r in restaurants))