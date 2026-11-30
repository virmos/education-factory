import pytest


def _row(row_id, family, labels):
    return {
        "id": row_id,
        "split": "dev",
        "source_family": family,
        "labels": labels,
    }


def test_partition_keeps_source_families_together_and_oos_in_both_sides():
    from scripts.evaluate_split_policy_transfer import _partition_rows

    rows = [
        _row("a0", "page-a", {"x": 1}),
        _row("a1", "page-a", {"x": 1}),
        _row("b0", "page-b", {"x": 1}),
        _row("b1", "page-b", {"x": 1}),
        _row("o0", "synthetic-oos", {"x": 0}),
        _row("o1", "synthetic-oos", {"x": 0}),
    ]
    calibration, evaluation, metadata = _partition_rows(rows)
    assert {row["source_family"] for row in calibration if any(row["labels"].values())} == {"page-a"}
    assert {row["source_family"] for row in evaluation if any(row["labels"].values())} == {"page-b"}
    assert metadata["partition_counts"]["calibration"]["out_of_scope"] == 1
    assert metadata["partition_counts"]["evaluation"]["out_of_scope"] == 1


def test_partition_rejects_missing_oos_rows():
    from scripts.evaluate_split_policy_transfer import _partition_rows

    with pytest.raises(ValueError, match="OOS"):
        _partition_rows([_row("a0", "page-a", {"x": 1})])


def test_transfer_loader_rejects_non_dev_rows(tmp_path):
    from scripts.evaluate_split_policy_transfer import _load_rows

    path = tmp_path / "rows.jsonl"
    path.write_text('{"id":"x","split":"test","labels":{"x":1}}\n')
    with pytest.raises(ValueError, match="development-only"):
        _load_rows(path)
