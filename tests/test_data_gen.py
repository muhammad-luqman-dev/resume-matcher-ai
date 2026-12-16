from matcher.data_gen import generate_dataset


def test_same_seed_gives_identical_data():
    run1 = generate_dataset(seed=42)
    run2 = generate_dataset(seed=42)
    assert run1 == run2


def test_different_seed_gives_different_data():
    assert generate_dataset(seed=42) != generate_dataset(seed=7)


def test_dataset_sizes():
    data = generate_dataset(seed=42)
    assert len(data["candidates"]) == 300
    assert len(data["jobs"]) == 60
    assert len(data["outcomes"]) == 1200


def test_outcome_pairs_are_unique():
    outcomes = generate_dataset(seed=42)["outcomes"]
    pairs = {(o["candidate_id"], o["job_id"]) for o in outcomes}
    assert len(pairs) == 1200
    