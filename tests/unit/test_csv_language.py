import csv
from pathlib import Path
from khtn.domain.imports import VI_HEADERS, resolve_vietnamese_outcome


def test_template_headers_and_unambiguous_outcome_mapping():
    assert list(csv.reader(Path('web/result-template.csv').read_text(encoding='utf-8-sig').splitlines()))==[VI_HEADERS]
    q={'outcomes':{'school-a':{'direction':'UNDERSTANDS'},'school-b':{'direction':'DIFFICULTY'}}}
    assert resolve_vietnamese_outcome('Đã làm được',q)=='school-a'
    assert resolve_vietnamese_outcome('Chưa làm được',q)=='school-b'
    assert resolve_vietnamese_outcome('school-a',q)=='school-a'
    assert resolve_vietnamese_outcome('Chưa đủ thông tin',q) is None
    q['outcomes']['ambiguous-alias']={'direction':'UNDERSTANDS'}
    assert resolve_vietnamese_outcome('Đã làm được',q) is None
