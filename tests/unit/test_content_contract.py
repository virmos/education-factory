import copy,json
from pathlib import Path
import pytest
from khtn.domain.content import validate_content
from khtn.domain.errors import DomainError


def draft():return json.loads(Path('demo/mvc-v1/content.json').read_text())


def test_internal_draft_is_valid_without_claiming_review():
    value=validate_content(draft());assert value['status']=='INTERNAL_DRAFT' and value['reviewers']==[]


@pytest.mark.parametrize('case',['duplicate_edge','duplicate_template','duplicate_item','missing_exit_key','wrong_criterion','wrong_direction','missing_worked_example','missing_node_source'])
def test_malformed_curriculum_is_rejected(case):
    value=draft()
    if case=='duplicate_edge':value['edges'][1]['id']=value['edges'][0]['id']
    if case=='duplicate_template':value['templates'][1]['id']=value['templates'][0]['id']
    if case=='duplicate_item':value['templates'][0]['items'][1]['id']=value['templates'][0]['items'][0]['id']
    if case=='missing_exit_key':value['templates'][0]['follow_up']['answer_key']=''
    if case=='wrong_criterion':value['templates'][0]['items'][0]['criterion']='invented'
    if case=='wrong_direction':value['assessment']['questions'][0]['outcomes']['UNDERSTOOD']['direction']='DIFFICULTY'
    if case=='missing_worked_example':value['templates'][1]['worked_example']=None
    if case=='missing_node_source':del value['concepts'][0]['source']
    with pytest.raises(DomainError):validate_content(value)
