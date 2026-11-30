import pytest


def test_vietnamese_candidate_refuses_non_dev_rows(tmp_path):
    from scripts.evaluate_vietnamese_embedding import _rows

    path = tmp_path / "rows.jsonl"
    path.write_text('{"id":"x","split":"test"}\n')
    with pytest.raises(ValueError, match="development-only"):
        _rows(path)


def test_vietnamese_candidate_can_record_raw_text_contract_without_segmentation():
    from scripts.evaluate_vietnamese_embedding import _segment

    texts = ["Phản ứng hóa học tạo ra chất mới."]
    assert _segment(texts, "none") == texts


def test_vietnamese_candidate_conformal_report_keeps_oos_denominator():
    from scripts.evaluate_vietnamese_embedding import _conformal_report

    rows = [
        {"id": "in", "labels": {"x": 1, "y": 0}},
        {"id": "oos", "labels": {"x": 0, "y": 0}},
    ]
    report = _conformal_report(
        rows,
        {"in": {"x": 0.9, "y": 0.1}, "oos": {"x": 0.2, "y": 0.1}},
        {"effective_threshold": 0.5, "max_set_size": 1},
    )
    assert report["set_coverage"] == {"numerator": 1, "denominator": 1, "estimate": 1.0}
    assert report["oos_false_suggestion"] == {"numerator": 0, "denominator": 1, "estimate": 0.0}


def test_vietnamese_candidate_weight_format_is_explicit_and_fail_closed(tmp_path):
    from scripts.evaluate_vietnamese_embedding import _weight_format

    (tmp_path / "model.safetensors").write_bytes(b"x")
    assert _weight_format(tmp_path, "auto") == "safetensors"
    assert _weight_format(tmp_path, "safetensors") == "safetensors"
    with pytest.raises(ValueError, match="pytorch_model.bin"):
        _weight_format(tmp_path, "pytorch")
