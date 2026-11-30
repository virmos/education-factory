"""Authored development observations, never represented as teacher labels or held-out data."""
import argparse,json
from datetime import datetime,timezone
from pathlib import Path
from khtn.ai.relevance_model import file_hash

EXAMPLES={
'volume':[
'Khi đổi 750 mL ra lít, em giữ nguyên số 750.',
'Em viết 2 L bằng 2000 mL và giải thích hệ số chuyển đổi.',
'Bài yêu cầu đổi cm³ sang mL; em chưa chọn được đơn vị tương ứng.',
'Trong phiếu đo dung dịch, em ghi 500 cm³ bằng 0,5 L.',
'Em hỏi vì sao từ mililít sang lít phải chia một nghìn.'],
'ratio':[
'Em tăng đại lượng thứ nhất gấp đôi nhưng giữ nguyên đại lượng còn lại trong tỉ lệ đã cho.',
'Khi pha theo tỉ lệ 2 phần với 3 phần, em lập được hai đại lượng tương ứng.',
'Em dùng hệ số ba để chuyển cả hai giá trị trong bảng tỉ lệ.',
'Em chưa tìm được lượng thứ hai từ cặp tỉ lệ 4 trên 5.',
'Em giải thích hai số trong cặp phải cùng nhân một hệ số.'],
'chemistry':[
'Nhìn phương trình đã cân bằng, em nhầm chỉ số dưới với hệ số đứng trước chất.',
'Em đọc được hệ số 2 trước chất phản ứng trong phương trình cho sẵn.',
'Em chỉ ra tỉ lệ các hệ số của hai chất từ phương trình đã viết.',
'Khi nhìn công thức có số nhỏ bên dưới, em dùng số đó thay cho hệ số phương trình.',
'Em chưa xác định hệ số bằng một khi trước công thức không ghi số.'],
'steps':[
'Em có đáp án nhưng chưa ghi phép tính trung gian vào lời giải.',
'Bài làm nêu đại lượng cần tìm, phép tính và đơn vị ở từng bước.',
'Em chỉ viết một con số cuối cùng, chưa diễn giải cách tính.',
'Giáo viên yêu cầu em bổ sung dòng xác định đại lượng trước phép thế số.',
'Em trình bày lần lượt dữ kiện, công thức và bước thay giá trị.'],
'fractions':[
'Ở phép cộng hai phân số, em cộng cả hai mẫu với nhau.',
'Em quy đồng mẫu số trước khi cộng một phần ba với một phần tư.',
'Em chia hai phân số nhưng chưa đảo phân số thứ hai.',
'Em rút gọn phân số bằng cách chia tử và mẫu cho cùng ước.',
'Trong phép nhân phân số, em nhân tử với tử và mẫu với mẫu.'],
'decimal':[
'Em đặt lệch dấu phẩy khi cộng hai số thập phân.',
'Em tính 0,4 nhân 0,5 và ghi được 0,20.',
'Em chưa xác định vị trí dấu phẩy của tích hai số thập phân.',
'Khi trừ 3,2 và 0,75, em viết thêm chữ số không ở hàng phần trăm.',
'Em so sánh sai 0,8 và 0,75 vì đếm số chữ số.'],
'units':[
'Em ghi đơn vị khối lượng vào chỗ yêu cầu thể tích.',
'Em phân biệt tên đại lượng độ dài và đơn vị mét.',
'Bài yêu cầu đọc kí hiệu đơn vị, em chưa nhận ra gam.',
'Em ghép đúng khối lượng với kg và thời gian với giây.',
'Em chưa nêu được đơn vị của đại lượng đang đo.'],
'calculation':[
'Em thế số mol và hệ số đã cho để tính lượng chất trong phương trình.',
'Em chưa chọn được phép tính lượng sản phẩm từ lượng chất phản ứng.',
'Từ tỉ lệ phương trình đã cung cấp, em tính được số mol chất cần tìm.',
'Em dùng dữ kiện khối lượng để tính theo phương trình nhưng bỏ bước đổi sang số mol.',
'Em giải thích trình tự đổi dữ kiện rồi áp dụng quan hệ lượng chất.']}
NO_MATCH=[
('user-book-1:p3','Em tìm điều kiện xác định của một phân thức chứa biến.'),
('user-book-1:p3','Em phân biệt tử thức và mẫu thức của biểu thức đại số.'),
('user-book-1:p4','Em tìm giá trị nguyên của biến để một phân thức nhận giá trị nguyên.'),
('user-book-1:p4','Em chứng minh hai phân thức đại số bằng nhau bằng phép nhân chéo.'),
('user-book-1:p5','Em xác định nhân tử đa thức chung để rút gọn phân thức.'),
('user-book-1:p5','Em quy đồng mẫu thức hai biểu thức chứa biến x.'),
(None,'Em đọc lịch kiểm tra tuần tới và ghi ngày vào sổ.'),
(None,'Em chuẩn bị giấy nháp trước giờ học.'),
(None,'Em hỏi vị trí phòng thí nghiệm.'),
(None,'Em trình bày đặc điểm của một nhân vật trong truyện.'),
(None,'Em tô màu biểu tượng trong phiếu hoạt động.'),
(None,'Em xác định tên thủ đô trên bản đồ.')]
AMBIGUOUS=[('volume','decimal','Em đổi lít sang mililít nhưng phép nhân số thập phân còn sai dấu phẩy.'),
('ratio','chemistry','Em đọc hệ số phương trình rồi chưa lập được cặp đại lượng theo tỉ lệ đó.'),
('fractions','steps','Em quy đồng hai phân số nhưng chưa viết bước tính vào lời giải.'),
('units','volume','Em nhầm đơn vị khối lượng với thể tích và chưa đổi mL sang L.'),
('calculation','steps','Em tính lượng chất theo phương trình và cần ghi rõ từng bước thay số.'),
('decimal','ratio','Em lập được tỉ lệ nhưng đặt sai dấu phẩy khi nhân các số thập phân.')]


def prepare(output):
    content=json.loads(Path('demo/mvc-v1/content.json').read_text());ids={c['id'] for c in content['concepts']}
    if set(EXAMPLES)!=ids:raise ValueError('Development concept vocabulary changed; revise authored examples explicitly')
    now=datetime.now(timezone.utc).isoformat();rows=[]
    def add(text,labels,page=None,noisy=False,origin=None):
        ident=f'experimental-observation-{len(rows)+1:03d}'
        rows.append({'id':ident,'text':text,'labels':{c:int(c in labels) for c in sorted(ids)},'content_version':content['id'],
            'rights_id':'book-rights-unverified' if page else 'original-generated-development',
            'author_id':'codex-generated-not-teacher','source_family':page.split(':')[0] if page else 'original-development-author',
            'scenario_family':origin or ident,'paraphrase_origin':origin or ident,'source_pages':[page] if page else [],
            'ambiguous':len(labels)>1,'no_match':not labels,'noisy':noisy,'generated':True,'split':'train','authored_at':now,'reviews':[]})
    for concept,texts in EXAMPLES.items():
        for text in texts:add(text,[concept])
    for page,text in NO_MATCH:add(text,[],page)
    for a,b,text in AMBIGUOUS:add(text,[a,b])
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x') as f:
        for row in rows:f.write(json.dumps(row,ensure_ascii=False)+'\n')
    meta={'status':'EXPERIMENTAL_GENERATED_ONLY','examples':len(rows),'independent_teacher_reviews':0,'held_out_observations':0,
        'selection':'All examples train-only because one generated author cannot form independent author-held-out splits.',
        'book_use':'Six out-of-scope observations authored after inspecting algebraic-fraction pages; no copied exercises or answer keys.',
        'source_intake_sha256':file_hash('ml/source_intake.json'),'dataset_sha256':file_hash(output),'A1':'UNMET'}
    output.with_suffix('.manifest.json').write_text(json.dumps(meta,ensure_ascii=False,indent=2)+'\n')
    return meta


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path,required=True);print(json.dumps(prepare(p.parse_args().output),ensure_ascii=False))
