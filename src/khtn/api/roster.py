from uuid import UUID
from fastapi import APIRouter, Request, Query
from .auth import principal
from khtn.domain.scope import authorize_class, authorize_student, allowed_classes
from khtn.governance.authorization import authorize_processing

router = APIRouter(prefix="/api/v1")


@router.get("/classes")
def classes(request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction')
        return {"items": allowed_classes(c, actor)}


@router.get("/classes/{class_id}/students")
def students(class_id: UUID, request: Request, q: str = Query("", max_length=80),
             offset: int = Query(0, ge=0, le=10000), limit: int = Query(20, ge=1, le=100)):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_class(c, actor, class_id)
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        rows = c.execute("""SELECT s.id,s.legacy_id,s.external_id,s.display_name,e.seat,count(*) OVER() AS total
          FROM students s JOIN enrollments e ON e.tenant_id=s.tenant_id AND e.student_id=s.id
          WHERE s.tenant_id=%s AND e.class_id=%s AND s.active AND e.starts_at<=now() AND now()<e.ends_at
          AND (strpos(lower(s.display_name),lower(%s))>0 OR strpos(lower(s.external_id),lower(%s))>0)
          ORDER BY e.seat,s.id LIMIT %s OFFSET %s""", (actor.tenant_id,class_id,q,q,limit,offset)).fetchall()
    total = rows[0]["total"] if rows else 0
    return {"class_id": class_id, "items": rows, "total": total, "offset": offset,
            "next_offset": offset+len(rows) if offset+len(rows)<total else None}


@router.get("/classes/{class_id}/students/{student_id}")
def student(class_id: UUID, student_id: UUID, request: Request):
    actor = principal(request)
    with request.app.state.db.transaction(actor) as c:
        authorize_processing(c,actor,request.app.state.settings,'school-instruction',class_id)
        row = authorize_student(c, actor, student_id, class_id)
    return {"student": row, "class_id": class_id}
