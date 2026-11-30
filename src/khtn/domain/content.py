from .errors import require,DomainError


def text(value):
    return isinstance(value,str) and bool(value.strip())


def unique(rows,code):
    require(isinstance(rows,list) and all(isinstance(r,dict) and text(r.get('id')) for r in rows),code,'Thiếu mã nội dung.')
    require(len({r['id'] for r in rows})==len(rows),code,'Mã nội dung bị trùng.')


def validate_content(content):
    """Structural admission, never a substitute for independent curriculum review."""
    try:return _validate(content)
    except (KeyError,TypeError,AttributeError,IndexError):
        raise DomainError('CONTENT_SHAPE','Cấu trúc nội dung chưa đầy đủ.') from None


def validate_book_graph(payload, existing_edges=()):
    """Validate a versioned book-graph proposal before it can be staged.

    The small lesson-packet contract remains separate; this adapter is for
    larger extracted books and checks the proposed batch together with the
    already committed graph.
    """
    from .book_graph import validate_book_graph as _validate_book_graph
    return _validate_book_graph(payload, existing_edges)


def _validate(content):
    require(isinstance(content,dict) and text(content.get('id')),'CONTENT_SHAPE','Thiếu phiên bản nội dung.')
    nodes=content['concepts'];edges=content['edges'];templates=content['templates']
    unique(nodes,'CONTENT_DUPLICATE');unique(edges,'CONTENT_EDGE');unique(templates,'CONTENT_TEMPLATE')
    require(8<=len(nodes)<=12,'CONTENT_NODES','Phạm vi khái niệm chưa hợp lệ.')
    by_id={n['id']:n for n in nodes}
    require(all(all(text(n.get(k)) for k in ['title','description','source']) for n in nodes),
            'CONTENT_PROVENANCE','Khái niệm thiếu mô tả hoặc nguồn.')
    graph={n:[] for n in by_id}
    require(10<=len(edges)<=18,'CONTENT_EDGES','Phạm vi quan hệ chưa hợp lệ.')
    pairs=set()
    for edge in edges:
        pair=(edge['prerequisite'],edge['dependent'])
        require(pair not in pairs and pair[0] in graph and pair[1] in graph and text(edge.get('rationale')),
                'CONTENT_EDGE','Quan hệ trùng, thiếu nguồn hoặc khái niệm.')
        pairs.add(pair);graph[pair[0]].append(pair[1])
    from .curriculum_graph import cycle_report
    cycles = cycle_report(list(by_id), sorted(pairs))
    require(not cycles, 'CONTENT_CYCLE', 'Đồ thị có chu trình.', 422,
            [{'field': 'edges', 'code': 'cycle', **report} for report in cycles])
    require(bool(templates),'CONTENT_TEMPLATE','Thiếu mẫu kiểm tra.')
    for template in templates:
        require(template['concept_id'] in by_id and template['kind'] in {'check','practice'} and
                all(text(template.get(k)) for k in ['version','purpose','rights']),
                'CONTENT_TEMPLATE','Nội dung chưa đầy đủ.')
        require(type(template.get('estimated_minutes')) is int and 1<=template['estimated_minutes']<=60,
                'CONTENT_DURATION','Thời lượng chưa hợp lệ.')
        require(template['kind']!='practice' or text(template.get('worked_example')),
                'CONTENT_EXAMPLE','Luyện tập cần ví dụ hoàn chỉnh.')
        unique(template['items'],'CONTENT_ITEM')
        require(bool(template['items']),'CONTENT_ITEM','Thiếu câu hỏi.')
        follow=template['follow_up']
        require(follow['id'] not in {i['id'] for i in template['items']},'CONTENT_EXIT','Kiểm tra sau cần câu hỏi riêng.')
        for item in [*template['items'],follow]:
            require(all(text(item.get(k)) for k in ['id','prompt','answer_key','criterion','task_family','rubric_version']) and item['criterion'] in by_id,
                    'CONTENT_ITEM','Câu hỏi, tiêu chí hoặc đáp án chưa đầy đủ.')
    assessment=content['assessment'];require(text(assessment['id']),'CONTENT_MAPPING','Thiếu phiên bản đánh giá.')
    unique(assessment['questions'],'CONTENT_MAPPING')
    expected={'UNDERSTANDS':'demonstrated','DIFFICULTY':'not_demonstrated','NEUTRAL':'not_observed'}
    for question in assessment['questions']:
        require(question['concept_id'] in by_id and all(text(question.get(k)) for k in ['criterion_id','task_family','rubric_version']) and
                isinstance(question['allowed_units'],list) and question['allowed_units'] and all(isinstance(u,str) for u in question['allowed_units']),
                'CONTENT_MAPPING','Ánh xạ tiêu chí chưa đầy đủ.')
        outcomes=question['outcomes']
        require(isinstance(outcomes,dict) and outcomes,'CONTENT_MAPPING','Thiếu mã kết quả.')
        for code,outcome in outcomes.items():
            require(text(code) and outcome['direction'] in expected and expected[outcome['direction']]==outcome['assertion_code'],
                    'CONTENT_MAPPING','Mã kết quả không khớp ý nghĩa nhận định.')
    return content


def snapshot(c,content_id,synthetic):
    row=c.execute('SELECT * FROM content_snapshots WHERE id=%s',(content_id,)).fetchone()
    require(bool(row) and row['status']!='REVOKED','CONTENT_UNAVAILABLE','Nội dung không còn khả dụng.',409)
    require(row['status']=='PUBLISHED' or synthetic,'CONTENT_REVIEW_REQUIRED','Nội dung chưa được chuyên gia phê duyệt.',409)
    if row['status']=='PUBLISHED':
        from .content_publication import validate_attestations
        validate_attestations(row['payload'],row['reviewer_records'])
    return validate_content(row['payload'])
