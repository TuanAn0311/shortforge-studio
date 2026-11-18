import pytest
from media import cream_renderer as renderer


DATA = {
    'card': {'card': {'title':'Test','text':'Body'}},
    'pills': {'pills':['One','Two']},
    'icons': {'icons': {'left':'A','right':'B'}},
    'figure': {},
    'bignum': {'big':'42','unit':'items','caption':'Test'},
    'bars': {'bars':[['One',10],['Two',20]]},
    'steps': {'steps':['One','Two']},
    'compare': {'left':{'title':'One','items':['A']},'right':{'title':'Two','items':['B']}},
    'checklist': {'checks':['One','Two']},
    'quote': {'quote':'Test quote','who':'Studio'},
    'timeline': {'items':[{'label':'One','text':'First'},{'label':'Two','text':'Second'}]},
    'ranking': {'items':['One','Two']},
    'progress': {'value':65,'label':'Progress'},
    'grid': {'cells':[{'title':'One','text':'A'},{'title':'Two','text':'B'}]},
    'versus': {'a':'One','b':'Two'},
    'myth': {'rows':[{'myth':'One','truth':'Two'}]},
    'question': {'question':'A question?','answer':'Answer'},
    'bubble': {'text':'Test bubble'},
    'highlight': {'text':'A highlight','mark':'highlight'},
    'cycle': {'nodes':['One','Two'],'center':'Cycle'},
    'stack': {'tiers':['One','Two']},
    'calendar': {'marked':[0,2]},
    'typewriter': {'text':'Test text'},
    'chapter': {'title':'Test chapter','chapter':'PART 1'},
}


@pytest.mark.parametrize('layout', renderer.ALL_LAYOUTS)
def test_every_cream_layout_can_compose_animated_frames(layout):
    scene = dict(DATA[layout], layout=layout, voice_text='Test words', duration=3,
                 mascot='none', sfx=False)
    plan = renderer.build_plan([scene], 0)
    for instant in (.05,1.5,2.8):
        frame = renderer.compose(plan,instant)
        assert len(frame) == 1080*1920*3
