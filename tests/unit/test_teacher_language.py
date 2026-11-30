import subprocess
from pathlib import Path


def test_candidates_hide_internal_codes_and_group_missing_information():
    script=Path('web/teacher-language.js').read_text()+'''
const run={lookback_days:60,items:[{id:'one',title:'Đổi đơn vị thể tích',concept_id:'volume',evidence_band:'INSUFFICIENT',path:[{id:'edge-volume-calculation',prerequisite:'volume',dependent:'calculation'}]}]};
const escape=x=>String(x).replaceAll('<','&lt;');
const empty=candidateCards(run,{concepts:[]},escape);
if(empty.includes('INSUFFICIENT')||empty.includes('edge-volume')||empty.includes('data-candidate-select'))throw Error('internal or invalid action exposed');
if(!empty.includes('Chưa ghi nhận nội dung cần ôn tập')||!empty.includes('<details'))throw Error('missing useful empty state');
run.items.push({id:'two',title:'Tỉ lệ',evidence_band:'PRELIMINARY',direct_count:1,path:[{id:'edge-ratio-calculation',prerequisite:'ratio',dependent:'calculation'}],reasons:{direct_evidence:[]}});
const html=candidateCards(run,{concepts:[{id:'ratio',title:'Tỉ lệ'},{id:'calculation',title:'Tính toán'}]},escape);
if(!html.includes('Tỉ lệ là nền tảng để học Tính toán')||html.includes('edge-ratio')||html.includes('PRELIMINARY'))throw Error('path label leak');
if((html.match(/data-candidate-select=/g)||[]).length!==1)throw Error('wrong selectable count');
'''
    result=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_review_choices_preserve_comparison_context():
    script=Path('web/teacher-language.js').read_text()+'''
const content=JSON.parse(process.argv[1]);
const choices=reviewTaskChoices(content,'volume');
if(!choices.some(x=>x.family==='volume-basic')||!choices.some(x=>x.family==='volume-assessment-basic'))throw Error('lost separate comparison families');
if(choices.some(x=>x.rubric!=='volume-v1'||x.label.includes('volume-')))throw Error('wrong rubric or leaked code');
if(reviewTaskChoices(content,'not-in-catalog').length)throw Error('invented choice');
if(!choices[0].prompt.includes('250')||!choices[0].answer.includes('0,25'))throw Error('source preview lost');
'''
    result=subprocess.run(['node','--input-type=module','-e',script,Path('demo/mvc-v1/content.json').read_text()],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_assessment_labels_are_named_without_changing_identity():
    script=Path('web/teacher-language.js').read_text()+'''
const attempt={id:'keep-id',assessment_version:'mvc-assessment-v1',administered_at:'2026-09-06T08:00:00Z'};
const label=assessmentLabel(attempt,1);
if(!label.startsWith('Bài đánh giá 2 · ')||label.includes('mvc-assessment')||attempt.id!=='keep-id')throw Error('bad label');
if(!assessmentLabel({administered_at:'bad'}).includes('Chưa có ngày'))throw Error('invalid date leaked');
'''
    result=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_result_labels_follow_mapping_not_arbitrary_code_names():
    script=Path('web/teacher-language.js').read_text()+'''
const q={outcomes:{CUSTOM_SUCCESS:{direction:'UNDERSTANDS'},DIFFICULTY:{direction:'NEUTRAL'}}};
if(outcomeLabel(q,'CUSTOM_SUCCESS')!=='Đã làm được trong lần này')throw Error('code-dependent label');
if(outcomeLabel(q,'DIFFICULTY')!=='Chưa đủ thông tin để kết luận')throw Error('ignored authoritative direction');
if(outcomeLabel(q,'missing').includes('missing')||outcomeLabel(q,'missing').includes('Đã làm được'))throw Error('unknown became result');
const content={concepts:[{id:'volume',title:'Đổi đơn vị thể tích'}],assessment:{questions:[{id:'opaque-question-code',concept_id:'volume'}]}};
if(questionLabel(content,'opaque-question-code')!=='Câu 1 · Đổi đơn vị thể tích')throw Error('question identity leak');
'''
    result=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr


def test_source_display_uses_revision_payload_and_preserves_free_text():
    script=Path('web/teacher-language.js').read_text()+'''
const content={concepts:[{id:'volume',title:'Đổi đơn vị thể tích'}],assessment:{questions:[{id:'opaque',concept_id:'volume',outcomes:{CUSTOM:{direction:'UNDERSTANDS'}}}]}};
const row={text:'opaque · CUSTOM · old',result_payload:{question_id:'opaque',outcome_code:'CUSTOM',recorded_answer:'0,25',recorded_unit:'L'}};
const shown=evidenceText(row,content);
if(!shown.includes('Câu 1')||!shown.includes('Đã làm được')||!shown.includes('0,25 L')||shown.includes('CUSTOM'))throw Error('bad structured source');
if(evidenceText({text:'Teacher wrote CUSTOM'},content)!=='Teacher wrote CUSTOM')throw Error('free text changed');
row.result_payload.recorded_answer='Synthetic teacher-reviewed response';
if(!evidenceText(row,content,true).includes('chưa có câu trả lời gốc'))throw Error('fake answer');
if(!evidenceText(row,content,false).includes('Synthetic teacher-reviewed response'))throw Error('real source hidden');
if(row.text!=='opaque · CUSTOM · old')throw Error('raw source changed');
'''
    result=subprocess.run(['node','--input-type=module','-e',script],capture_output=True,text=True)
    assert result.returncode==0,result.stderr
