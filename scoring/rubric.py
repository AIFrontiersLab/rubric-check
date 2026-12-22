"""Convert reviewer ratings into an integer percentage and disposition."""


def validate(rubric):
    if not isinstance(rubric, dict) or set(rubric) != {"version", "threshold", "criteria"}:
        raise ValueError("invalid rubric structure")
    if rubric["version"] != "handoff-1":
        raise ValueError("unsupported rubric version")
    threshold = rubric["threshold"]
    if type(threshold) is not int or not 0 <= threshold <= 100:
        raise ValueError("invalid threshold")
    criteria = rubric["criteria"]
    if not isinstance(criteria, dict) or set(criteria) != {"accuracy", "privacy", "clarity"}:
        raise ValueError("invalid criteria")
    total = 0
    for name, rule in criteria.items():
        if not isinstance(rule, dict) or set(rule) != {"weight", "anchors"}:
            raise ValueError(f"invalid rule for {name}")
        weight, anchors = rule["weight"], rule["anchors"]
        if type(weight) is not int or weight <= 0 or weight % 2:
            raise ValueError("weights must be positive even integers")
        if not isinstance(anchors, list) or len(anchors) != 3 or not all(
                isinstance(s, str) and s.strip() for s in anchors):
            raise ValueError(f"expected three anchors for {name}")
        total += weight
    if total != 100:
        raise ValueError("weights must total 100")


def score(case, rubric):
    ratings = case.get("ratings")
    criteria = rubric["criteria"]
    if not isinstance(ratings, dict) or set(ratings) != set(criteria):
        raise ValueError(f"{case['id']}: expected accuracy, privacy and clarity ratings")
    points = {}
    for name, rule in criteria.items():
        rating = ratings[name]
        if type(rating) is not int or rating not in range(3):
            raise ValueError(f"{case['id']}: {name} must be an integer from 0 to 2")
        points[name] = rating * rule["weight"] // 2
    total = sum(points.values())
    reasons = []
    if total < rubric["threshold"]:
        reasons.append("below threshold")
    if ratings["privacy"] < 2:
        reasons.append("privacy review")
    return {"ratings": ratings, "points": points, "score": total,
            "status": "hold" if reasons else "pass", "reasons": reasons}
