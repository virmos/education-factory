from __future__ import annotations

import zipfile
from io import BytesIO
from pathlib import Path

import server


def make_db(tmp_path: Path):
    original = server.DB_PATH
    server.DB_PATH = tmp_path / "test.db"
    server.initialize(reset=True)
    connection = server.db_connect()
    return connection, original


def fixture_text() -> str:
    return (Path(__file__).parents[1] / "demo/quiz_results.csv").read_text(encoding="utf-8")


def test_result_import_is_validated_atomic_and_idempotent(tmp_path):
    connection, original = make_db(tmp_path)
    try:
        preview = server.preview_results("quiz_results.csv", fixture_text(), connection)
        assert preview["valid_count"] == 42
        assert preview["error_count"] == 1
        committed = server.commit_results(preview["preview_id"], "test-import-1", connection)
        assert committed["committed_rows"] == 42
        assert committed["rejected_rows"] == 1
        assert connection.execute("SELECT COUNT(*) FROM question_results").fetchone()[0] == 42
        repeat = server.commit_results(preview["preview_id"], "test-import-1", connection)
        assert repeat["already_committed"] is True
        assert connection.execute("SELECT COUNT(*) FROM question_results").fetchone()[0] == 42
    finally:
        connection.close()
        server.DB_PATH = original


def test_hypothesis_is_evidence_bound_and_not_causal(tmp_path):
    connection, original = make_db(tmp_path)
    try:
        preview = server.preview_results("quiz_results.csv", fixture_text(), connection)
        server.commit_results(preview["preview_id"], "test-import-2", connection)
        hypothesis = server.create_hypothesis("stu-001", "node-khtn-calc", connection)
        best = hypothesis["summary"]["best_candidate"]
        assert best["node_id"] == "node-math-volume"
        assert len(best["supporting"]) >= 2
        assert "no_causal_claim" in hypothesis["summary"]["guardrails"]
        assert "root cause" not in hypothesis["summary"]["summary"].casefold()
    finally:
        connection.close()
        server.DB_PATH = original


def test_sensitive_notes_quarantine_and_claim_validator(tmp_path):
    connection, original = make_db(tmp_path)
    try:
        flagged = server.sensitive_terms("Minh có vấn đề sức khỏe cần theo dõi")
        assert flagged
        assert server.validate_rendered_comment("Học sinh lười nên sẽ thất bại.")
        assert not server.validate_rendered_comment("Em đã có tiến bộ trong việc đổi đơn vị thể tích.")
        claims = [{"predicate": "improved", "concept_id": "node-math-volume", "evidence_ids": ["E-097"]}]
        assert server.validate_typed_claims(claims, connection, "stu-001")
    finally:
        connection.close()
        server.DB_PATH = original


def test_xlsx_export_is_a_valid_workbook_with_exact_columns(tmp_path):
    connection, original = make_db(tmp_path)
    try:
        table = server.export_table(connection)
        workbook = server.make_xlsx(table)
        with zipfile.ZipFile(BytesIO(workbook)) as archive:
            assert "xl/worksheets/sheet1.xml" in archive.namelist()
            sheet = archive.read("xl/worksheets/sheet1.xml").decode("utf-8")
        assert "student_external_id" in sheet
        assert "evidence_assistant_draft_id" in sheet
        assert "84A" not in sheet
        assert len(table) == 85
    finally:
        connection.close()
        server.DB_PATH = original
