from core.functional_age import calculate_test_age, calculate_functional_age


def test_pushups_male_average():
    age = calculate_test_age("pushups", 20, "male")
    assert 40.0 <= age <= 55.0


def test_pushups_male_below_average():
    age = calculate_test_age("pushups", 5, "male")
    assert age >= 60.0


def test_pushups_male_excellent():
    age = calculate_test_age("pushups", 40, "male")
    assert age <= 25.0


def test_pushups_female_average():
    age = calculate_test_age("pushups", 16, "female")
    assert 25.0 <= age <= 45.0


def test_sit_rise_male_perfect():
    age = calculate_test_age("sit_rise", 10.0, "male")
    assert age <= 20.0


def test_whtr_male_healthy():
    age = calculate_test_age("whtr", 0.48, "male")
    assert 29.0 <= age <= 40.0


def test_grip_male_average():
    age = calculate_test_age("grip_strength", 100, "male")
    assert 45.0 <= age <= 55.0


def test_sit_reach_female_average():
    age = calculate_test_age("sit_and_reach", 10, "female")
    assert 55.0 <= age <= 65.0


def test_one_leg_stand_male_average():
    age = calculate_test_age("one_leg_stand", 10, "male")
    assert 45.0 <= age <= 60.0


def test_reaction_time_male_average():
    age = calculate_test_age("reaction_time", 0.25, "male")
    assert 35.0 <= age <= 50.0


def test_invalid_test_name():
    import pytest
    with pytest.raises(ValueError):
        calculate_test_age("nonexistent", 10, "male")


def test_invalid_sex():
    import pytest
    with pytest.raises(ValueError):
        calculate_test_age("pushups", 10, "other")


def test_functional_age_composite():
    result = calculate_functional_age({
        "pushups": 20,
        "sit_rise": 8.5,
        "whtr": 0.50,
        "grip_strength": 100,
        "sit_and_reach": 17,
        "one_leg_stand": 10,
        "reaction_time": 0.25,
    }, "male")
    assert "functional_age" in result
    assert result["test_count"] == 7
    for key in ("pushups", "sit_rise", "whtr", "grip_strength", "sit_and_reach", "one_leg_stand", "reaction_time"):
        assert key in result
        assert "raw" in result[key]
        assert "test_age" in result[key]


def test_functional_age_missing_tests():
    result = calculate_functional_age({
        "pushups": 20,
    }, "male")
    assert result["test_count"] == 1
    assert 40 <= result["functional_age"] <= 60


def test_score_above_max_returns_peak_age():
    age = calculate_test_age("pushups", 100, "male")
    assert age <= 22.0


def test_score_below_min_returns_85():
    age = calculate_test_age("pushups", 0, "male")
    assert age == 85.0


def test_exact_match_on_median():
    age = calculate_test_age("pushups", 19, "male")
    assert 40.0 <= age <= 60.0


def test_zero_reaction_time():
    age = calculate_test_age("reaction_time", 0.05, "male")
    assert age <= 22.0


def test_sit_rise_zero():
    age = calculate_test_age("sit_rise", 0, "male")
    assert age == 85.0


def test_functional_age_all_zeros():
    result = calculate_functional_age({
        "pushups": 0, "sit_rise": 0, "whtr": 1.0,
        "grip_strength": 0, "sit_and_reach": 0,
        "one_leg_stand": 0, "reaction_time": 1.0,
    }, "male")
    assert result["functional_age"] > 60


def test_female_lookup():
    age = calculate_test_age("pushups", 13, "female")
    assert 35.0 <= age <= 55.0