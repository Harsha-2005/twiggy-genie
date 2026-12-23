import json
from pathlib import Path

root = Path(__file__).resolve().parents[2] / "data" / "twiggy_genie_v1"
restaurants = json.loads((root / "restaurants.json").read_text(encoding="utf-8"))
dishes = json.loads((root / "dishes.json").read_text(encoding="utf-8"))

print(len(restaurants), "restaurants,", len(dishes), "dishes")
print(restaurants[0])
print(dishes[0])