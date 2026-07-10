LB_TO_KG = 0.453592
IN_TO_CM = 2.54
SEC_TO_MS = 1000.0

UNIT_SYSTEMS = {
    "metric": {
        "label": "Metric",
        "grip_strength": "kg",
        "sit_and_reach": "cm",
        "reaction_time": "ms",
    },
    "imperial": {
        "label": "Imperial",
        "grip_strength": "lbs",
        "sit_and_reach": "in",
        "reaction_time": "sec",
    },
}

TESTS = {
    "pushups": {
        "higher_is_better": True,
        "male": [(18, 42), (25, 33), (35, 27), (45, 21), (55, 15), (65, 11), (75, 8)],
        "female": [(18, 20), (25, 18), (35, 14), (45, 11), (55, 9), (65, 7)],
    },
    "sit_rise": {
        "higher_is_better": True,
        "male": [(18, 10.0), (25, 10.0), (35, 9.5), (45, 8.5), (55, 7.5), (65, 6.0), (75, 4.0)],
        "female": [(18, 10.0), (25, 10.0), (35, 9.5), (45, 9.0), (55, 7.5), (65, 5.5), (75, 3.5)],
    },
    "whtr": {
        "higher_is_better": False,
        "male": [(18, 0.44), (25, 0.46), (35, 0.50), (45, 0.53), (55, 0.55), (65, 0.57), (75, 0.59)],
        "female": [(18, 0.43), (25, 0.45), (35, 0.48), (45, 0.51), (55, 0.54), (65, 0.57), (75, 0.59)],
    },
    "grip_strength": {
        "higher_is_better": True,
        "male": [(18, 56), (25, 54), (35, 52.5), (45, 52), (55, 48.63), (65, 44), (75, 38)],
        "female": [(18, 31), (25, 31), (35, 31), (45, 30), (55, 28), (65, 25), (75, 22)],
    },
    "sit_and_reach": {
        "higher_is_better": True,
        "male": [(18, 9.7), (25, 9.7), (35, 9.5), (45, 9.2), (55, 8.7), (65, 8.2), (75, 7.5)],
        "female": [(18, 11.4), (25, 11.3), (35, 11.0), (45, 10.7), (55, 10.3), (65, 9.8), (75, 9.3)],
    },
    "one_leg_stand": {
        "higher_is_better": True,
        "male": [(18, 20.0), (25, 18.0), (35, 15.0), (45, 10.0), (55, 6.0), (65, 4.0), (75, 2.0)],
        "female": [(18, 22.0), (25, 20.0), (35, 16.0), (45, 11.0), (55, 7.0), (65, 4.0), (75, 2.0)],
    },
    "reaction_time": {
        "higher_is_better": False,
        "male": [(18, 0.21), (25, 0.22), (35, 0.24), (45, 0.27), (55, 0.30), (65, 0.34), (75, 0.40)],
        "female": [(18, 0.22), (25, 0.24), (35, 0.26), (45, 0.29), (55, 0.32), (65, 0.36), (75, 0.42)],
    },
}


def to_internal(test_name: str, value: float, unit_system: str) -> float:
    if unit_system == "metric":
        if test_name == "grip_strength":
            return value
        if test_name == "sit_and_reach":
            return value / IN_TO_CM
        if test_name == "reaction_time":
            return value / SEC_TO_MS
    elif test_name == "grip_strength":
        return value * LB_TO_KG
    return value


def from_internal(test_name: str, value: float, unit_system: str) -> float:
    if unit_system == "metric":
        if test_name == "grip_strength":
            return value
        if test_name == "sit_and_reach":
            return value * IN_TO_CM
        if test_name == "reaction_time":
            return value * SEC_TO_MS
    elif test_name == "grip_strength":
        return value / LB_TO_KG
    return value


def unit_label(test_name: str, unit_system: str) -> str:
    units = UNIT_SYSTEMS.get(unit_system, UNIT_SYSTEMS["metric"])
    return units.get(test_name, "")


def calculate_test_age(test_name: str, value: float, sex: str) -> float:
    if test_name not in TESTS:
        raise ValueError(f"Unknown test: {test_name}")
    config = TESTS[test_name]
    if sex not in ("male", "female"):
        raise ValueError(f"Unknown sex: {sex}")
    points = config[sex]
    higher_is_better = config["higher_is_better"]

    if higher_is_better:
        if value >= points[0][1]:
            return points[0][0]
        if value <= points[-1][1]:
            return 85.0
        for i in range(len(points) - 1):
            upper_age, upper_val = points[i]
            lower_age, lower_val = points[i + 1]
            if lower_val <= value < upper_val:
                fraction = (value - lower_val) / (upper_val - lower_val)
                return lower_age + fraction * (upper_age - lower_age)
    else:
        if value <= points[0][1]:
            return points[0][0]
        if value >= points[-1][1]:
            return 85.0
        for i in range(len(points) - 1):
            upper_age, upper_val = points[i]
            lower_age, lower_val = points[i + 1]
            if upper_val <= value < lower_val:
                fraction = (value - upper_val) / (lower_val - upper_val)
                return upper_age + fraction * (lower_age - upper_age)
    return 55.0


def calculate_functional_age(test_values: dict, sex: str, unit_system: str = "metric") -> dict:
    result = {}
    ages = []
    for test_name, value in test_values.items():
        internal_value = to_internal(test_name, value, unit_system)
        test_age = calculate_test_age(test_name, internal_value, sex)
        raw_display = from_internal(test_name, internal_value, unit_system)
        result[test_name] = {"raw": round(raw_display, 2), "test_age": test_age}
        ages.append(test_age)
    result["functional_age"] = sum(ages) / len(ages) if ages else 0.0
    result["test_count"] = len(ages)
    result["unit_system"] = unit_system
    return result
