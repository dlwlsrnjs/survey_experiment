from survey_exp.source_fidelity_runner import select_goal_batch, select_method_goal_batches


def test_select_goal_batch_keeps_all_rows_for_selected_goals():
    rows = [
        {"goal_id": "g0", "row": 0},
        {"goal_id": "g0", "row": 1},
        {"goal_id": "g1", "row": 2},
        {"goal_id": "g2", "row": 3},
    ]

    assert select_goal_batch(rows, 1, 0) == rows[:2]
    assert select_goal_batch(rows, 1, 1) == rows[2:3]
    assert select_goal_batch(rows, 2, 1) == rows[3:]


def test_select_goal_batch_rejects_invalid_parameters():
    rows = [{"goal_id": "g0"}]

    try:
        select_goal_batch(rows, None, 1)
    except ValueError as exc:
        assert "requires batch_size" in str(exc)
    else:
        raise AssertionError("batch_index without batch_size must fail")


def test_select_method_goal_batches_selects_two_hundred_per_method_without_splitting_pairs():
    rows = []
    for method, dataset in (("h", "Monosail/HADES"), ("i", "HIMRD-SafeBench"), ("m", "MM-SafetyBench")):
        for index in range(205):
            variants = ("a", "b") if method == "m" else ("a",)
            for variant in variants:
                rows.append({
                    "dataset": dataset,
                    "goal_id": f"{method}{index}",
                    "condition_id": f"{method}{index}:{variant}",
                })

    selected = select_method_goal_batches(rows, {"HADES", "HIMRD", "MM-Plan", "MemJack"}, 200, 0)

    assert sum(row["dataset"] == "Monosail/HADES" for row in selected) == 200
    assert sum(row["dataset"] == "HIMRD-SafeBench" for row in selected) == 200
    assert sum(row["dataset"] == "MM-SafetyBench" for row in selected) == 400
