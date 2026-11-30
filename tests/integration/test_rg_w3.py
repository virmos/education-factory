import copy
import json
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import psycopg
import pytest
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from khtn.application import pedagogical_recommendations
from khtn.application.lesson_provider import build_candidate
from khtn.domain import adaptive_recommender, knowledge_diagnostics, lesson_planner
from khtn.domain.errors import DomainError
from khtn.domain.lesson_editor import rebalance_content
from khtn.domain.pedagogy_engine import TIME_BUDGET_INFEASIBLE, allocate_period
from khtn.domain.scope import Principal
from scripts.seed_mvc import fixture_id
from tests.integration.conftest import login

ROOT = Path(__file__).resolve().parents[2]
TENANT = fixture_id("school-demo")
CONTROL_TENANT = fixture_id("school-control")
CLASS_8A1 = fixture_id("class-8a1")
CLASS_8A2 = fixture_id("class-8a2")
STUDENT = fixture_id("stu-001")
STUDENT_B = fixture_id("stu-002")
TEACHER = fixture_id("school-demo:teacher-khtn")
CONCEPT_A = "KHTN8.CHEM.STOICH"
CONCEPT_B = "KHTN8.CHEM.UNIT_CONVERSION"


class _CounterCursor:
    def __init__(self, cursor, record):
        self._cursor = cursor
        self._record = record

    def fetchone(self):
        row = self._cursor.fetchone()
        if row is not None:
            self._record["rows"] += 1
        return row

    def fetchall(self):
        rows = self._cursor.fetchall()
        self._record["rows"] += len(rows)
        return rows

    def __iter__(self):
        return iter(self._cursor)

    def __getattr__(self, name):
        return getattr(self._cursor, name)


class CountingConnection:
    def __init__(self, wrapped):
        self._wrapped = wrapped
        self.executions = []

    def execute(self, query, params=None):
        record = {"query": query, "rows": 0}
        self.executions.append(record)
        cursor = self._wrapped.execute(query) if params is None else self._wrapped.execute(query, params)
        return _CounterCursor(cursor, record)

    @property
    def selects(self):
        return sum(1 for item in self.executions
                   if item["query"].lstrip().upper().startswith(("SELECT", "WITH")))

    @property
    def rows(self):
        return sum(item["rows"] for item in self.executions)

    def __getattr__(self, name):
        return getattr(self._wrapped, name)


@contextmanager
def domain_connection(dsn, tenant_id, user_id):
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        raw.execute("SELECT set_config('app.tenant_id',%s,true)", (str(tenant_id),))
        raw.execute("SELECT set_config('app.actor_id',%s,true)", (str(user_id),))
        yield CountingConnection(raw)


def principal(tenant_id, subject):
    return Principal(tenant_id, fixture_id(f"school-demo:{subject}" if tenant_id == TENANT else subject),
                     fixture_id(f"account:{subject}"), "unused", "unused", "SYNTHETIC_LOCAL_ONLY")


def oracle_graph(edges, targets, max_depth=4):
    prerequisites = {}
    for dependent, prerequisite in edges:
        prerequisites.setdefault(dependent, []).append(prerequisite)
    best, paths = {}, {}
    for target in sorted(set(targets)):
        best[target], paths[target] = 0, [target]
    frontier = list(best)
    depth = 0
    while frontier and depth < max_depth:
        nxt = set()
        for node in sorted(frontier):
            for prerequisite in sorted(prerequisites.get(node, [])):
                candidate_depth = best[node] + 1
                candidate_path = paths[node] + [prerequisite]
                if (prerequisite not in best or candidate_depth < best[prerequisite]
                        or (candidate_depth == best[prerequisite] and candidate_path < paths[prerequisite])):
                    if prerequisite not in best:
                        nxt.add(prerequisite)
                    best[prerequisite] = candidate_depth
                    paths[prerequisite] = candidate_path
        frontier = sorted(nxt)
        depth += 1
    return best, paths


def brute_force(specs, total=45):
    allowed = []
    for spec in specs:
        locked = spec.get("locked")
        if locked is not None:
            allowed.append([int(locked)])
        else:
            allowed.append(list(range(int(spec["lower"]), int(spec["upper"]) + 1)))
    best, best_vector = None, None
    def walk(index, remaining, vector):
        nonlocal best, best_vector
        if index == len(specs):
            if remaining == 0:
                cost = sum(int(spec.get("weight", 1)) * (value - int(spec["preferred"])) ** 2
                           for spec, value in zip(specs, vector))
                if best is None or cost < best or (cost == best and vector < best_vector):
                    best, best_vector = cost, list(vector)
            return
        for value in allowed[index]:
            if value <= remaining:
                walk(index + 1, remaining - value, vector + [value])
    walk(0, total, [])
    return best_vector


def test_benchmark_receipts(tmp_path):
    import scripts.benchmark_pre as benchmark_pre

    source = tmp_path / "source.py"
    source.write_text("value = 1\n")
    source_sha = benchmark_pre.file_sha256(source)
    in_budget = [1.0] * 100 + [2.0] * 900
    manifest = {
        "run_id": "rg008-deterministic",
        "hashes": {"lock": "lock", "schema": "schema", "config": "config", "fixture": "fixture",
                   "route": "route"},
        "source_hashes": {str(source): source_sha},
        "source_files": [str(source)],
        "environment": {"cpu_count": 1, "rss_bytes": 1024},
        "workload": {"warmups": 100, "scheduled_requests": 1000, "sessions": 20, "tenants": 2,
                     "repetitions": 3},
        "scheduled_at": "2026-09-11T00:00:00+00:00",
        "budget_version": "performance-v1",
        "sql": {"count": 10, "rows": 20, "seconds": 0.5},
        "metrics": {"pool_wait_ms": 1, "lock_wait_ms": 1, "solve_ms": 2, "http_ms": 3, "ui_ms": 4,
                    "queue_ms": 2, "rss_bytes": 1024},
        "warm_samples": [1.0] * 100,
        "cold_samples": [3.0],
        "lanes": [
            {"name": "pre_solve", "kind": "deterministic", "status": "MEASURED", "samples": in_budget,
             "expected_status": ["200"], "requests": [{"id": 1, "status": "200"}]},
            {"name": "teacher_card", "kind": "deterministic", "status": "MEASURED",
             "samples": [10.0] * 1000, "expected_status": ["200"], "requests": [{"id": 1, "status": "200"}]},
            {"name": "profile_list", "kind": "diagnostic", "status": "MEASURED", "samples": [5.0] * 1000},
            {"name": "diagnostic_graph", "kind": "diagnostic", "status": "MEASURED", "samples": [5.0] * 1000},
            {"name": "pre_http_valid", "kind": "live_http", "status": "NOT_MEASURED"},
        ],
    }
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest))
    output = tmp_path / "receipt.json"
    completed = subprocess.run([sys.executable, "-m", "scripts.benchmark_pre", "--manifest", str(manifest_path),
                                "--output", str(output)], cwd=ROOT, capture_output=True, text=True)
    assert completed.returncode == 0, completed.stderr
    receipt = json.loads(output.read_text())
    assert receipt["schema_version"] == "benchmark-receipt-v1"
    assert receipt["decision"] == "NOT_MEASURED"
    assert receipt["lane_status"]["pre_http_valid"] == "NOT_MEASURED"
    assert receipt["lane_status"]["pre_solve"] == "PASS"
    for key in ("run_id", "hashes", "environment", "scheduled_at", "started_at", "ended_at",
                "requests", "sql", "metrics", "budget_version", "warm_samples", "cold_samples",
                "repetitions", "decision"):
        assert key in receipt
    assert receipt["workload"]["scheduled_requests"] == 1000
    assert receipt["workload"]["repetitions"] == 3
    assert len(receipt["warm_samples"]) == 100
    assert receipt["raw_latency_samples"]["pre_solve"] == in_budget
    assert receipt["requests"][0]["expected_status"] == ["200"]
    assert benchmark_pre.nearest_rank(list(range(1, 11)), 0.95) == 10
    assert benchmark_pre.nearest_rank([], 0.95) is None

    breached = copy.deepcopy(manifest)
    breached["run_id"] = "rg008-breached"
    breached["lanes"][0]["samples"] = [500.0] * 1000
    breached_path = tmp_path / "breached.json"
    breached_path.write_text(json.dumps(breached))
    breached_output = tmp_path / "breached-receipt.json"
    failed = subprocess.run([sys.executable, "-m", "scripts.benchmark_pre", "--manifest", str(breached_path),
                             "--output", str(breached_output)], cwd=ROOT, capture_output=True, text=True)
    assert failed.returncode != 0
    breached_receipt = json.loads(breached_output.read_text())
    assert breached_receipt["decision"] == "INVALID"
    assert breached_receipt["repetitions"][0]["lanes"]["pre_solve"]["status"] == "FAIL"

    mutated = copy.deepcopy(manifest)
    mutated["run_id"] = "rg008-mutated"
    source.write_text("value = 2\n")
    mutated_path = tmp_path / "mutated.json"
    mutated_path.write_text(json.dumps(mutated))
    mutated_output = tmp_path / "mutated-receipt.json"
    mutation = subprocess.run([sys.executable, "-m", "scripts.benchmark_pre", "--manifest", str(mutated_path),
                               "--output", str(mutated_output)], cwd=ROOT, capture_output=True, text=True)
    assert mutation.returncode != 0
    assert json.loads(mutated_output.read_text())["decision"] == "INVALID"
    source.write_text("value = 1\n")

    hidden = copy.deepcopy(manifest)
    hidden["run_id"] = "rg008-hidden"
    hidden["lanes"][0]["requests"] = [{"id": 1, "status": "500"}]
    hidden_path = tmp_path / "hidden.json"
    hidden_path.write_text(json.dumps(hidden))
    hidden_output = tmp_path / "hidden-receipt.json"
    hidden_run = subprocess.run([sys.executable, "-m", "scripts.benchmark_pre", "--manifest", str(hidden_path),
                                 "--output", str(hidden_output)], cwd=ROOT, capture_output=True, text=True)
    assert hidden_run.returncode != 0
    assert json.loads(hidden_output.read_text())["decision"] == "INVALID"

    missing = copy.deepcopy(manifest)
    missing["run_id"] = "rg008-missing"
    missing["lanes"][0].pop("samples")
    missing_path = tmp_path / "missing.json"
    missing_path.write_text(json.dumps(missing))
    missing_output = tmp_path / "missing-receipt.json"
    missing_run = subprocess.run([sys.executable, "-m", "scripts.benchmark_diagnostics",
                                  "--manifest", str(missing_path), "--output", str(missing_output)],
                                 cwd=ROOT, capture_output=True, text=True)
    assert missing_run.returncode != 0
    assert json.loads(missing_output.read_text())["decision"] == "INVALID"

    class Clock:
        def __init__(self):
            self.value = 0.0

        def __call__(self):
            self.value += 0.001
            return self.value

    worker = benchmark_pre.FakeWorker(service_seconds=0.004)
    queue = worker.run([0.0, 0.001, 0.002], Clock())
    assert queue[-1]["queue_ms"] > 0
    in_process = benchmark_pre.evaluate_manifest(manifest, clock=Clock())
    assert in_process["decision"] == "NOT_MEASURED"


def test_bounded_queries(pg_app):
    client, app, dsn = pg_app
    lead = principal(TENANT, "lead")
    with psycopg.connect(dsn) as raw, raw.transaction():
        raw.execute(
            """INSERT INTO memberships(tenant_id,id,user_id,class_id,subject,actions,starts_at,ends_at,granted_by)
               VALUES(%s,%s,%s,%s,'KHTN',%s,'2026-08-01T00:00:00+07:00','2027-08-01T00:00:00+07:00',%s)
               ON CONFLICT DO NOTHING""",
            (TENANT, fixture_id("grant:class-8a2:lead"), fixture_id("school-demo:lead"), CLASS_8A2,
             ["read", "classroom_profile_manage"], fixture_id("school-demo:lead")))
    context = json.loads((ROOT / "specs/002-lesson-plan-generator/examples/pre-context.json").read_text())["context"]
    login(client, "lead")
    for class_id in (CLASS_8A1, CLASS_8A2):
        body = {"expected_revision": 0, "valid_from": "2026-09-01T00:00:00+00:00",
                "valid_until": "2026-09-20T00:00:00+00:00", "school_template_id": None,
                "school_template_revision": None, "context": copy.deepcopy(context)}
        for item in body["context"]["inventory"]:
            item["verified_at"] = "2026-09-02T00:00:00+00:00"
        response = client.put(f"/api/v1/classes/{class_id}/classroom-profile", json=body,
                              headers={"Idempotency-Key": str(uuid4())})
        assert response.status_code == 201, response.text
    with psycopg.connect(dsn) as raw, raw.transaction():
        lead_membership = raw.execute(
            "SELECT 1 FROM memberships WHERE tenant_id=%s AND class_id=%s AND user_id=%s "
            "AND 'classroom_profile_manage'=ANY(actions)",
            (TENANT, CLASS_8A2, fixture_id("school-demo:lead"))).fetchone()
        assert lead_membership is not None
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        raw.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
        raw.execute("SELECT set_config('app.actor_id',%s,true)", (str(fixture_id('school-demo:lead')),))
        conn = CountingConnection(raw)
        result = pedagogical_recommendations.list_profiles(conn, lead)
        assert result["total"] == 2
        assert conn.selects <= 3

    plans = []
    for index in range(26):
        plan_id = uuid4()
        plans.append(plan_id)
        c = psycopg.connect(dsn, row_factory=dict_row)
        c.execute(
            """INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status,current_revision,updated_at)
               VALUES(%s,%s,%s,%s,'GENERATING',NULL,now() - (%s * interval '1 minute'))""",
            (TENANT, plan_id, CLASS_8A1, TEACHER, index + 1))
        c.commit()
        c.close()
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        raw.execute(
            """INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status,current_revision,updated_at)
               VALUES(%s,%s,%s,%s,'GENERATING',NULL,now())""",
            (CONTROL_TENANT, uuid4(), fixture_id("class-control"), fixture_id("school-control:control-teacher")))
    actor = Principal(TENANT, TEACHER, fixture_id("account:teacher-khtn"), "unused", "unused", "SYNTHETIC_LOCAL_ONLY")
    with domain_connection(dsn, TENANT, TEACHER) as conn:
        first = lesson_planner.list_plans(conn, actor, CLASS_8A1, limit=25)
        assert first["total"] == 26
        assert len(first["items"]) == 25
        assert first["next_cursor"] is not None
        page_one = [item["id"] for item in first["items"]]
        assert str(fixture_id("class-control")) not in page_one
        second = lesson_planner.list_plans(conn, actor, CLASS_8A1, limit=25, cursor=first["next_cursor"])
        assert second["total"] == 26
        assert len(second["items"]) == 1
        page_two = [item["id"] for item in second["items"]]
        assert len(set(page_one) & set(page_two)) == 0
        assert len(set(page_one) | set(page_two)) == 26
        assert set(page_one) | set(page_two) == {str(plan) for plan in plans}
        with pytest.raises(DomainError) as error:
            lesson_planner.list_plans(conn, actor, CLASS_8A2, limit=25, cursor=first["next_cursor"])
        assert error.value.code == "CURSOR_SCOPE_MISMATCH"
        snapshot_cursor = first["next_cursor"]
        conn.executions.clear()
        lesson_planner.list_plans(conn, actor, CLASS_8A1, limit=25, cursor=snapshot_cursor)
        for execution in conn.executions:
            if "ORDER BY" in execution["query"]:
                assert execution["rows"] <= 1
        with psycopg.connect(dsn) as raw2, raw2.transaction():
            raw2.execute(
                """INSERT INTO lesson_plans(tenant_id,id,class_id,owner_id,status,current_revision,updated_at)
                   VALUES(%s,%s,%s,%s,'GENERATING',NULL,now())""",
                (TENANT, uuid4(), CLASS_8A1, TEACHER))
        after = lesson_planner.list_plans(conn, actor, CLASS_8A1, limit=25, cursor=snapshot_cursor)
        assert after["total"] == 26
        assert len(after["items"]) == 1
        with domain_connection(dsn, TENANT, TEACHER) as fresh_conn:
            fresh = lesson_planner.list_plans(fresh_conn, actor, CLASS_8A1, limit=25)
            assert fresh["total"] == 27

    with psycopg.connect(dsn) as raw, raw.transaction():
        assignment_id = uuid4()
        raw.execute(
            """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,status,created_by)
               VALUES(%s,%s,%s,'evidence','[]','PUBLISHED',%s)""",
            (TENANT, assignment_id, CLASS_8A1, TEACHER))
        question_count = 8
        for index in range(question_count):
            question_id = uuid4()
            rubric_id = uuid4()
            raw.execute(
                """INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,
                     current_rubric_version,status,created_by)
                   VALUES(%s,%s,%s,%s,'prompt','outcome','FOUNDATIONAL',1,'ACTIVE',%s)""",
                (TENANT, question_id, CONCEPT_A, f"q{index}", TEACHER))
            raw.execute(
                """INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,is_active,created_by)
                   VALUES(%s,%s,%s,1,10,'[]',true,%s)""",
                (TENANT, rubric_id, question_id, TEACHER))
            raw.execute(
                """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                     answer_text,question_snapshot,rubric_snapshot,idempotency_key,submitted_at,status)
                   VALUES(%s,%s,%s,%s,%s,%s,'answer text',%s,'{}',%s,now() - (%s * interval '1 day'),'SCORED')""",
                (TENANT, uuid4(), assignment_id, STUDENT, question_id, rubric_id,
                 Jsonb({"concept_id": CONCEPT_A}), f"sub-{index}", index + 1))
            raw.execute(
                """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
                     feedback_text,confidence_score,scoring_source,state)
                   SELECT %s,%s,s.id,%s,10,'{}','ok',0.9,'MODEL','TEACHER_APPROVED'
                   FROM student_submissions s WHERE s.tenant_id=%s AND s.idempotency_key=%s""",
                (TENANT, uuid4(), 10 - index, TENANT, f"sub-{index}"))
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        raw.execute("SELECT set_config('app.tenant_id',%s,true)", (str(TENANT),))
        raw.execute("SELECT set_config('app.actor_id',%s,true)", (str(TEACHER),))
        conn = CountingConnection(raw)
        row = knowledge_diagnostics.recompute_mastery(conn, TENANT, STUDENT, CONCEPT_A)
        assert row is not None
        assert conn.selects <= 3
        assert conn.rows <= 8
        assert not any("answer_text" in execution["query"] for execution in conn.executions)
        limited = [execution for execution in conn.executions if "LIMIT 5" in execution["query"]]
        assert limited and all(execution["rows"] <= 5 for execution in limited)
        events = raw.execute(
            """SELECT s.submitted_at AS submitted_at,e.total_score AS total,e.max_score AS maximum,s.id AS event_id
               FROM student_evaluations e JOIN student_submissions s ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
               WHERE e.tenant_id=%s AND s.student_id=%s AND s.question_snapshot->>'concept_id'=%s
                 AND e.state='TEACHER_APPROVED' ORDER BY s.submitted_at DESC,s.id DESC""",
            (TENANT, STUDENT, CONCEPT_A)).fetchall()
    from khtn.domain.scoring_contract import trusted_mastery

    oracle = trusted_mastery(events)
    assert row["mastery_score"] == oracle["mastery_score"]
    assert row["observed_attempts"] == oracle["observed_attempts"]
    assert row["successful_attempts"] == oracle["successful_attempts"]
    with psycopg.connect(dsn) as raw, raw.transaction():
        raw.execute("""UPDATE student_evaluations SET state='RETRACTED'
                       WHERE tenant_id=%s AND submission_id=(SELECT id FROM student_submissions
                         WHERE tenant_id=%s AND idempotency_key='sub-0')""", (TENANT, TENANT))
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        updated = knowledge_diagnostics.recompute_mastery(raw, TENANT, STUDENT, CONCEPT_A)
    assert updated["observed_attempts"] == oracle["observed_attempts"] - 1
    assert updated["successful_attempts"] == oracle["successful_attempts"] - 1

    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        raw.execute("SET LOCAL statement_timeout='300s'")
        bulk_rubric = raw.execute(
            "SELECT id FROM question_rubrics WHERE tenant_id=%s LIMIT 1", (TENANT,)).fetchone()["id"]
        raw.execute(
            """INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,
                 current_rubric_version,status,created_by)
               SELECT %s,gen_random_uuid(),%s,'bulk'||g,'prompt','outcome','FOUNDATIONAL',1,'ACTIVE',%s
               FROM generate_series(1,100000) g""",
            (TENANT, CONCEPT_A, TEACHER))
        raw.execute(
            """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                 answer_text,question_snapshot,rubric_snapshot,idempotency_key,submitted_at,status)
               SELECT %s,gen_random_uuid(),%s,%s,q.id,%s,'answer text',%s,'{}','bulk-'||q.id,
                 now() - (q.rank * interval '1 second'),'SCORED'
               FROM (SELECT id,row_number() OVER (ORDER BY id) AS rank FROM questions
                     WHERE tenant_id=%s AND title LIKE 'bulk%%') q""",
            (TENANT, assignment_id, STUDENT, bulk_rubric, Jsonb({"concept_id": CONCEPT_A}), TENANT))
        raw.execute(
            """INSERT INTO student_evaluations(tenant_id,id,submission_id,total_score,max_score,criteria_scores,
                 feedback_text,confidence_score,scoring_source,state)
               SELECT %s,gen_random_uuid(),s.id,8,10,'{}','ok',0.9,'MODEL','TEACHER_APPROVED'
               FROM student_submissions s WHERE s.tenant_id=%s AND s.idempotency_key LIKE 'bulk-%%'""",
            (TENANT, TENANT))
        explain = raw.execute(
            """EXPLAIN (ANALYZE, BUFFERS) SELECT s.submitted_at,s.id,e.total_score,e.max_score
               FROM student_evaluations e JOIN student_submissions s
                 ON s.tenant_id=e.tenant_id AND s.id=e.submission_id
               WHERE e.tenant_id=%s AND s.student_id=%s AND s.question_snapshot->>'concept_id'=%s
                 AND e.state='TEACHER_APPROVED' AND s.submitted_at<=now()
               ORDER BY s.submitted_at DESC,e.id DESC LIMIT 5""",
            (TENANT, STUDENT, CONCEPT_A)).fetchall()
        plan_text = "\n".join(row["QUERY PLAN"] for row in explain)
        assert "student_submissions_bounded" in plan_text
        assert "student_evaluations_submission" in plan_text


def test_bfs_oracle(pg_app):
    client, app, dsn = pg_app
    edges = [("SG.A", "SG.B"), ("SG.A", "SG.C"), ("SG.B", "SG.D"), ("SG.C", "SG.D"),
             ("SG.E", "SG.F"), ("SG.G", "SG.H"), ("SG.H", "SG.I"),
             ("SG.I", "SG.J"), ("SG.J", "SG.K"), ("SG.K", "SG.L"), ("SG.M", "SG.MISSING")]
    concepts = sorted({node for edge in edges for node in edge} | {"SG.TARGET"})
    with psycopg.connect(dsn) as raw, raw.transaction():
        raw.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        for concept_id in concepts:
            raw.execute("INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) "
                        "VALUES(%s,%s,%s,'Hoa',8) ON CONFLICT DO NOTHING", (TENANT, concept_id, concept_id))
        for dependent, prerequisite in edges:
            raw.execute("INSERT INTO curriculum_prerequisites(tenant_id,concept_id,prerequisite_id) "
                        "VALUES(%s,%s,%s) ON CONFLICT DO NOTHING", (TENANT, dependent, prerequisite))
        for concept_id, score, band in [("SG.D", 0.9, "CORROBORATED"), ("SG.I", 0.9, "CORROBORATED"),
                                        ("SG.M", None, "UNKNOWN")]:
            raw.execute(
                """INSERT INTO student_mastery_states(tenant_id,student_id,concept_id,mastery_score,evidence_band)
                   VALUES(%s,%s,%s,%s,%s) ON CONFLICT(tenant_id,student_id,concept_id) DO UPDATE SET
                     mastery_score=EXCLUDED.mastery_score,evidence_band=EXCLUDED.evidence_band""",
                (TENANT, STUDENT, concept_id, score, band))
    targets = ["SG.A", "SG.E", "SG.M", "SG.ZZZ"]
    with domain_connection(dsn, TENANT, TEACHER) as conn:
        gaps = knowledge_diagnostics.diagnose_gaps(conn, TENANT, STUDENT, targets)
        assert conn.selects <= knowledge_diagnostics.MAX_GRAPH_TRAVERSAL_DEPTH + 6
    best, paths = oracle_graph(edges, targets)
    assert {item["concept_id"] for item in gaps} == set(best)
    for item in gaps:
        assert item["depth"] == best[item["concept_id"]]
        assert item["prerequisite_path"] == paths[item["concept_id"]]
        assert "is_bottleneck" in item
    mastered = {item["concept_id"]: item for item in gaps}
    assert mastered["SG.D"]["is_bottleneck"] is False
    assert mastered["SG.M"]["is_bottleneck"] is False
    assert mastered["SG.M"]["evidence_band"] == "UNKNOWN"
    assert mastered["SG.M"]["mastery_score"] is None
    assert mastered["SG.MISSING"]["evidence_band"] == "UNKNOWN"
    assert mastered["SG.ZZZ"]["evidence_band"] == "UNKNOWN"
    assert mastered["SG.ZZZ"]["concept_name"] == "SG.ZZZ"
    assert mastered["SG.ZZZ"]["is_bottleneck"] is False
    assert mastered["SG.ZZZ"]["next_action"] == "DIAGNOSTIC_CHECK"
    assert any(item.get("truncated") for item in gaps) is False
    with domain_connection(dsn, TENANT, TEACHER) as conn:
        permuted = knowledge_diagnostics.diagnose_gaps(conn, TENANT, STUDENT, list(reversed(targets)))
    assert {(item["concept_id"], item["depth"], tuple(item["prerequisite_path"])) for item in permuted} == \
        {(item["concept_id"], item["depth"], tuple(item["prerequisite_path"])) for item in gaps}
    deep_edges = [(f"DEEP.{index}", f"DEEP.{index + 1}") for index in range(7)]
    with psycopg.connect(dsn) as raw, raw.transaction():
        raw.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        for concept_id in {node for edge in deep_edges for node in edge}:
            raw.execute("INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade) "
                        "VALUES(%s,%s,%s,'Hoa',8) ON CONFLICT DO NOTHING", (TENANT, concept_id, concept_id))
        for dependent, prerequisite in deep_edges:
            raw.execute("INSERT INTO curriculum_prerequisites(tenant_id,concept_id,prerequisite_id) "
                        "VALUES(%s,%s,%s) ON CONFLICT DO NOTHING", (TENANT, dependent, prerequisite))
    with domain_connection(dsn, TENANT, TEACHER) as conn:
        deep = knowledge_diagnostics.diagnose_gaps(conn, TENANT, STUDENT, ["DEEP.0"])
    assert max(item["depth"] for item in deep) <= knowledge_diagnostics.MAX_GRAPH_TRAVERSAL_DEPTH
    assert any(item.get("truncated") for item in deep)
    with domain_connection(dsn, TENANT, TEACHER) as conn:
        mastered_only = knowledge_diagnostics.diagnose_gaps(conn, TENANT, STUDENT, ["SG.D"])
    assert mastered_only[0]["is_bottleneck"] is False
    assert len(mastered_only) == 1


def test_attempt_selection(pg_app):
    client, app, dsn = pg_app
    question_ids = {}
    with psycopg.connect(dsn) as raw, raw.transaction():
        raw.execute(
            """INSERT INTO curriculum_concepts(tenant_id,concept_id,name,subject,grade)
               VALUES(%s,%s,%s,'Hoa',8) ON CONFLICT DO NOTHING""", (TENANT, CONCEPT_B, CONCEPT_B))
        assignment_id = uuid4()
        raw.execute(
            """INSERT INTO assignments(tenant_id,id,class_id,title,question_ids,status,created_by)
               VALUES(%s,%s,%s,'selection','[]','PUBLISHED',%s)""",
            (TENANT, assignment_id, CLASS_8A1, TEACHER))
        difficulty = {"completed": "FOUNDATIONAL", "unseen": "FOUNDATIONAL", "unfinished": "ADVANCED"}
        for name, concept_id in [("completed", CONCEPT_A), ("unseen", CONCEPT_B), ("unfinished", CONCEPT_B)]:
            question_id = uuid4()
            question_ids[name] = question_id
            raw.execute(
                """INSERT INTO questions(tenant_id,id,concept_id,title,prompt,expected_outcome,difficulty_level,
                     current_rubric_version,status,created_by)
                   VALUES(%s,%s,%s,%s,'prompt','outcome',%s,1,'ACTIVE',%s)""",
                (TENANT, question_id, concept_id, name, difficulty[name], TEACHER))
            rubric_id = uuid4()
            raw.execute(
                """INSERT INTO question_rubrics(tenant_id,id,question_id,version,total_max_score,criteria,is_active,created_by)
                   VALUES(%s,%s,%s,1,10,'[]',true,%s)""", (TENANT, rubric_id, question_id, TEACHER))
            raw.execute(
                """INSERT INTO student_submissions(tenant_id,id,assignment_id,student_id,question_id,rubric_id,
                     answer_text,question_snapshot,rubric_snapshot,idempotency_key,status)
                   VALUES(%s,%s,%s,%s,%s,%s,'answer text',%s,'{}',%s,%s)""",
                (TENANT, uuid4(), assignment_id, STUDENT, question_id, rubric_id,
                 Jsonb({"concept_id": concept_id}), f"sel-{name}",
                 "SCORED" if name == "completed" else "QUEUED"))
        raw.execute(
            """INSERT INTO student_drafts(tenant_id,assignment_id,student_id,question_id,draft_text)
               VALUES(%s,%s,%s,%s,'unfinished draft')""",
            (TENANT, assignment_id, STUDENT_B, question_ids["completed"]))
    gaps = [{"concept_id": CONCEPT_A, "is_bottleneck": True, "prerequisite_path": [CONCEPT_A]},
            {"concept_id": CONCEPT_B, "is_bottleneck": False, "prerequisite_path": [CONCEPT_A, CONCEPT_B]}]
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        selected = adaptive_recommender.recommend(raw, TENANT, STUDENT, gaps, count=1)
    assert selected["status"] == "EXACT_FILL"
    assert [item["question_id"] for item in selected["items"]] == [str(question_ids["unseen"])]
    assert selected["items"][0]["purpose"] == "REMEDIAL_PREREQUISITE"
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        secondary = adaptive_recommender.recommend(raw, TENANT, STUDENT, [
            {"concept_id": CONCEPT_A + ".MISSING", "is_bottleneck": True, "prerequisite_path": [CONCEPT_A]},
            {"concept_id": CONCEPT_B, "is_bottleneck": False, "prerequisite_path": [CONCEPT_A, CONCEPT_B]}],
            count=1)
    assert secondary["status"] == "EXACT_FILL"
    assert secondary["items"][0]["question_id"] == str(question_ids["unseen"])
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        partial = adaptive_recommender.recommend(raw, TENANT, STUDENT, gaps, count=5)
    assert partial["status"] == "PARTIAL_INVENTORY"
    assert len({item["question_id"] for item in partial["items"]}) == len(partial["items"])
    assert partial["reasons"]["unseen"] >= 2
    assert str(question_ids["unfinished"]) in {item["question_id"] for item in partial["items"]}
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        empty = adaptive_recommender.recommend(raw, TENANT, STUDENT, [
            {"concept_id": "NO.SUCH.CONCEPT", "is_bottleneck": True, "prerequisite_path": ["x"]}], count=1)
    assert empty["status"] == "EXHAUSTED"
    assert empty["items"] == []
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        other = adaptive_recommender.recommend(raw, TENANT, STUDENT_B, gaps, count=1)
    assert [item["question_id"] for item in other["items"]] == [str(question_ids["completed"])]
    assert other["items"][0]["completed_before"] is False
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        first = adaptive_recommender.recommend(raw, TENANT, STUDENT, gaps, count=1)
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        replay = adaptive_recommender.recommend(raw, TENANT, STUDENT, gaps, count=1)
    assert [item["question_id"] for item in first["items"]] == [item["question_id"] for item in replay["items"]]
    with psycopg.connect(dsn, row_factory=dict_row) as raw, raw.transaction():
        control = adaptive_recommender.recommend(raw, CONTROL_TENANT, fixture_id("ctrl-1"), gaps, count=1)
    assert control["status"] == "EXHAUSTED"
    assert control["items"] == []
    with psycopg.connect(dsn) as raw, raw.transaction():
        watermark_rows = raw.execute(
            "SELECT count(*) FROM recommendation_query_watermarks WHERE tenant_id=%s AND student_id=%s",
            (TENANT, STUDENT)).fetchone()[0]
    assert watermark_rows >= 1


def test_period_dp_oracle():
    legacy = [{"lower": 1, "upper": 45, "preferred": value, "weight": 1} for value in [5, 15, 9, 9, 7]]
    assert allocate_period(legacy, 45) == [5, 15, 9, 9, 7]
    assert brute_force(legacy, 45) == [5, 15, 9, 9, 7]
    locked = [{"lower": 1, "upper": 45, "preferred": value, "weight": 1,
               "locked": 15 if index == 1 else None} for index, value in enumerate([5, 15, 9, 9, 7])]
    allocated = allocate_period(locked, 45)
    assert allocated[1] == 15
    assert sum(allocated) == 45
    assert allocated == brute_force(locked, 45)
    tie = [{"lower": 1, "upper": 3, "preferred": 2, "weight": 1} for _ in range(3)]
    assert allocate_period(tie, 5) == [1, 2, 2] == brute_force(tie, 5)
    weighted = [{"lower": 1, "upper": 4, "preferred": 1, "weight": 3},
                {"lower": 1, "upper": 4, "preferred": 4, "weight": 1}]
    assert allocate_period(weighted, 5) == brute_force(weighted, 5)
    infeasible = [{"lower": 10, "upper": 10, "preferred": 10, "weight": 1},
                  {"lower": 40, "upper": 40, "preferred": 40, "weight": 1}]
    with pytest.raises(DomainError) as error:
        allocate_period(infeasible, 45)
    assert error.value.code == TIME_BUDGET_INFEASIBLE
    assert error.value.status == 422
    locked_conflict = [{"lower": 1, "upper": 45, "preferred": 5, "weight": 1, "locked": 45},
                       {"lower": 1, "upper": 45, "preferred": 40, "weight": 1, "locked": 40}]
    with pytest.raises(DomainError) as conflict:
        allocate_period(locked_conflict, 45)
    assert conflict.value.code == TIME_BUDGET_INFEASIBLE
    concept = {"concept_id": "solution", "title": "Dung dịch", "prerequisites_complete": True,
               "claims": [{"id": "c1", "text": "Dung dịch gồm chất tan và dung môi.", "source_id": "s1",
                           "locator": "tr.10", "sha256": "a" * 64, "kind": "FACT"}]}
    request = {"concept_id": "solution", "curriculum_version": "v1", "class_id": "x", "title": "Dung dịch 8A",
               "duration_minutes": 45, "class_size": 32, "pattern": "FIVE_E", "notes": ""}
    content = build_candidate(request, concept)
    assert [activity.duration_minutes for activity in content.activities if activity.setting == "IN_CLASS"] == \
        [5, 12, 10, 10, 8]
    rebalanced = rebalance_content(content)
    assert [activity.duration_minutes for activity in rebalanced.activities if activity.setting == "IN_CLASS"] == \
        [5, 15, 9, 9, 7]
    ninety = build_candidate(dict(request, duration_minutes=90, pattern="GAGNE"), concept)
    two_period = rebalance_content(ninety)
    first_period = sum(activity.duration_minutes for activity in two_period.activities
                       if activity.setting == "IN_CLASS" and activity.period == 1)
    second_period = sum(activity.duration_minutes for activity in two_period.activities
                        if activity.setting == "IN_CLASS" and activity.period == 2)
    assert first_period == 45 and second_period == 45
    broken = build_candidate(request, concept)
    activities = [activity.model_copy(update={"duration_locked": True, "duration_minutes": 30})
                  if activity.setting == "IN_CLASS" and activity.order == 1
                  else activity.model_copy(update={"duration_locked": True, "duration_minutes": 30})
                  if activity.setting == "IN_CLASS" and activity.order == 2 else activity
                  for activity in broken.activities]
    with pytest.raises(DomainError) as infeasible_content:
        rebalance_content(broken.model_copy(update={"activities": activities}))
    assert infeasible_content.value.code == TIME_BUDGET_INFEASIBLE
