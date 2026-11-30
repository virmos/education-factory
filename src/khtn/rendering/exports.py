import csv,io,hashlib
from openpyxl import Workbook
from khtn.domain.errors import require

HEADERS=['student_external_id','student_name','class','period_start','period_end','comment','comment_revision_id']
PROFILE='internal-example-progress-v1'


def render(rows):
    table=[HEADERS]
    for row in rows:
        values=[str(row[k]) for k in HEADERS]
        for value in values:
            require(not value.lstrip().startswith(('=','+','-','@')) and not any(ord(c)<32 for c in value),
                    'EXPORT_UNSAFE_TEXT','Trường xuất chứa công thức hoặc ký tự điều khiển. Cần sửa nguồn.')
            require(len(value)<=2000,'EXPORT_LENGTH','Trường xuất quá dài theo hồ sơ ví dụ.')
        table.append(values)
    stream=io.StringIO(newline='');csv.writer(stream).writerows(table);csv_bytes=stream.getvalue().encode('utf-8-sig')
    wb=Workbook();ws=wb.active;ws.title='Nhan xet'
    for row in table:
        ws.append(row)
        for cell in ws[ws.max_row]:cell.data_type='s';cell.number_format='@'
    output=io.BytesIO();wb.save(output)
    return csv_bytes,output.getvalue()
