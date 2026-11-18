import copy
from dataclasses import replace
import json
from unittest.mock import patch

import pytest
from core.config import Settings
from core.checks import quality_problems, validate_script, script_warnings
from core import pipeline
from ai import brain


SETTINGS = replace(Settings(), render_mode='cream', tts_engine='vieneu')


def good_script():
    return {
        'render_mode':'cream','mascot':'none',
        'title':{'text':'Giữ nhịp học mỗi ngày','duration':2},'outro':{'text':'Cùng bắt đầu nhé','duration':2},
        'caption':'Một cách học nhẹ nhàng cho ngày bận rộn.','hashtags':['#hoctap'],
        'scenes':[
            {'layout':'question','question':'Mở sách rồi lại cầm điện thoại?','answer':'Bắt đầu thật nhỏ.', 'mascot_pose':'idea_question',
             'voice_text':'Tối muộn, bạn mở sách rồi lại cầm điện thoại. Trang đầu vẫn chưa đọc, nhưng đã thấy mệt và muốn để ngày mai.'},
            {'layout':'steps','steps':['Cất điện thoại','Mở trang cần đọc','Đọc một đoạn'],'mascot_pose':'teach_explain',
             'voice_text':'Hãy cất điện thoại khỏi bàn, mở đúng trang cần đọc và chọn một đoạn ngắn. Bắt đầu nhỏ giúp việc học bớt nặng nề.'},
            {'layout':'card','card':{'author':'Cú','text':'Chọn bước đầu thật nhỏ.','footer':'Theo nhịp riêng của bạn'},'mascot_pose':'idea_bulb',
             'voice_text':'Bạn không cần làm hết mọi thứ ngay. Khi hoàn thành đoạn đầu, hãy tự quyết định đọc tiếp hay nghỉ, tùy sức hôm nay.'},
            {'layout':'quote','quote':'Đều đặn mỗi ngày giúp bạn giữ nhịp.','who':'Cú','mascot_pose':'react_confident',
             'voice_text':'Đều đặn mỗi ngày giúp bạn giữ nhịp. Điều quan trọng là một bước có thể lặp lại, thay vì kế hoạch khiến bạn ngại bắt đầu.'},
            {'layout':'bubble','text':'Tối nay, cất điện thoại và đọc một đoạn.','mascot_pose':'idea_thumbs',
             'voice_text':'Tối nay, trước khi ngủ, hãy cất điện thoại và đọc một đoạn ngắn. Sau đó ghi lại điều mình nhớ để sáng mai xem lại.'}
        ]}


def test_good_script_has_no_quality_warnings_and_is_pure():
    cfg=good_script(); original=copy.deepcopy(cfg)
    assert quality_problems(cfg,SETTINGS)==[]
    assert cfg==original
    assert not validate_script(copy.deepcopy(cfg),SETTINGS)


@pytest.mark.parametrize('case,needle',[
    ('opening','Cảnh 1'),('missing_quote','đúng một'),('two_quotes','đúng một'),
    ('long_quote','12 từ'),('unspoken_quote','nguyên văn'),('cta','Cảnh cuối'),
    ('poses','3 cảnh'),('numbers','chú thích'),('sensitive','nhạy cảm'),
    ('long','vượt 60'),('short','dưới 30')])
def test_quality_warning_rules(case,needle):
    cfg=good_script()
    if case=='opening':cfg['scenes'][0].update(layout='bars',bars=[['A',2]],caption='Gợi ý')
    elif case=='missing_quote':cfg['scenes'][3].update(layout='bubble',text='Một lời nhắc')
    elif case=='two_quotes':cfg['scenes'][1].update(layout='highlight',text='Bắt đầu nhỏ.',mark='nhỏ',voice_text='Bắt đầu nhỏ. '+cfg['scenes'][1]['voice_text'])
    elif case=='long_quote':
        cfg['scenes'][3]['quote']=' '.join(['từ']*13)
        cfg['scenes'][3]['voice_text'] += ' '+cfg['scenes'][3]['quote']
    elif case=='unspoken_quote':cfg['scenes'][3]['quote']='Một câu không được đọc.'
    elif case=='cta':cfg['scenes'][-1]['voice_text']='Bạn có nghĩ rằng điều này quen thuộc với mình không? Hãy bình luận để chia sẻ những suy nghĩ của bạn cùng mọi người nhé.'
    elif case=='poses':
        for sc in cfg['scenes'][:4]:sc['mascot_pose']='talk_normal'
    elif case=='numbers':cfg['scenes'][1].update(layout='progress',value=50)
    elif case=='sensitive':cfg['caption']='Lo âu kéo dài ảnh hưởng tới thói quen học.'
    elif case=='long':cfg['scenes'][1]['voice_text']+=' đọc'*150
    elif case=='short':
        for sc in cfg['scenes']:sc['voice_text']='Hôm nay, thử ghi.'
        cfg['scenes'][3]['quote']='Hôm nay, thử ghi.'
    warnings=quality_problems(cfg,SETTINGS)
    assert any(needle in warning for warning in warnings)
    assert set(warnings)<=set(script_warnings(cfg,SETTINGS))


def test_annotated_numbers_and_sensitive_card_pass():
    cfg=good_script();cfg['scenes'][1].update(layout='progress',value=50)
    cfg['caption']='Gợi ý, không phải số liệu nghiên cứu. Lo âu kéo dài cần được quan tâm.'
    cfg['scenes'][2]['card']['footer']='Tìm người tin cậy hoặc chuyên gia để được hỗ trợ an toàn.'
    assert quality_problems(cfg,SETTINGS)==[]


@pytest.mark.parametrize('kind',['four','middle','multiple','unsupported','start'])
@pytest.mark.parametrize('mode',['cream','visual'])
def test_emotion_tag_errors_block_only_supported_engine(kind,mode):
    cfg=good_script()
    cfg['render_mode']=mode
    if mode=='visual':
        for sc in cfg['scenes']:sc.update(visual={'emoji':'📚'},keywords=['HỌC'])
    if kind=='four':
        for scene in cfg['scenes'][:4]:scene['voice_text']='[cười] '+scene['voice_text']
    elif kind=='middle':cfg['scenes'][0]['voice_text']='Tối muộn [cười] '+cfg['scenes'][0]['voice_text']
    elif kind=='multiple':cfg['scenes'][0]['voice_text']='[cười] [thở dài] '+cfg['scenes'][0]['voice_text']
    elif kind=='unsupported':cfg['scenes'][0]['voice_text']='[khóc] '+cfg['scenes'][0]['voice_text']
    else:cfg['scenes'][0]['voice_text']='[cười] '+cfg['scenes'][0]['voice_text']
    errors=validate_script(copy.deepcopy(cfg),SETTINGS)
    assert bool(errors)==(kind!='start')
    edge=replace(SETTINGS,tts_engine='edge')
    assert not validate_script(copy.deepcopy(cfg),edge)
    assert any('gỡ thẻ' in warning for warning in quality_problems(cfg,edge))


def test_pipeline_rewrites_with_feedback_and_keeps_state(tmp_path):
    first=good_script();first['scenes'][-1]['voice_text']='Bạn nghĩ sao về những điều vừa nghe? Hãy bình luận cùng mọi người để chia sẻ thêm trải nghiệm của bạn khi đang học nhé.'
    (tmp_path/'state.json').write_text(json.dumps({'script':'draft','render':'pending'}))
    with patch.object(pipeline,'write_script',side_effect=[first,good_script()]) as write,patch.object(pipeline,'review_script',return_value={'ok':True,'score':8,'issues':[]}):
        result=pipeline.step_write_script({},tmp_path,SETTINGS)
    assert write.call_count==2
    assert 'Cảnh cuối' in write.call_args_list[1].args[1]
    assert not result.get('quality_warnings')
    state=json.loads((tmp_path/'state.json').read_text())
    assert state['render']=='pending' and state['quality_warnings']==[]
    events=[json.loads(line) for line in (tmp_path/'log.jsonl').read_text(encoding='utf-8').splitlines()]
    assert events[0]['quality_warnings'] and not events[-1]['quality_warnings']


def test_last_attempt_saves_warnings_without_blocking_render(tmp_path):
    cfg=good_script();cfg['scenes'][3].update(layout='bubble',text='Một lời nhắc')
    settings=replace(SETTINGS,max_attempts=2)
    with patch.object(pipeline,'write_script',side_effect=lambda *args,**kwargs:copy.deepcopy(cfg)) as write,patch.object(pipeline,'review_script',return_value={'ok':True,'score':8,'issues':[]}):
        result=pipeline.step_write_script({},tmp_path,settings)
    assert write.call_count==2
    assert result['quality_warnings']
    assert not result.get('needs_review')
    assert not validate_script(result,settings,strict_scene_count=False,strict_duration=False)


def test_prompts_follow_engine_without_exposing_secrets():
    settings=replace(SETTINGS,openai_api_key='DO-NOT-INCLUDE-SECRET')
    with patch.object(brain,'ask_json',return_value={}) as ask:
        brain.write_script({},settings=settings)
    system=ask.call_args.args[0]
    assert 'Nguyên tắc nội dung' in system and '40–50' in system
    assert 'DO-NOT-INCLUDE-SECRET' not in system


def test_quality_warnings_do_not_block_legacy_script():
    cfg=good_script()
    for sc in cfg['scenes']:sc['mascot_pose']='talk_normal'
    assert quality_problems(cfg,SETTINGS)
    assert not validate_script(cfg,SETTINGS,strict_scene_count=False,strict_duration=False)


def test_edge_render_strips_tags_only_in_working_copy(tmp_path):
    cfg=good_script();cfg['scenes'][0]['voice_text']='Giữa câu [cười] vẫn còn lời thoại.'
    original=copy.deepcopy(cfg)
    class StopAtTTS(Exception):pass
    captured=[]
    def synthesize(scenes,*args,**kwargs):
        captured.extend(scene['voice_text'] for scene in scenes)
        raise StopAtTTS()
    with patch.object(pipeline.audio,'ensure_sfx'),patch.object(pipeline.audio,'synthesize',side_effect=synthesize):
        with pytest.raises(StopAtTTS):
            pipeline.step_render_video(cfg,tmp_path,replace(SETTINGS,tts_engine='edge'))
    assert captured and not any('[' in text for text in captured)
    assert cfg==original
