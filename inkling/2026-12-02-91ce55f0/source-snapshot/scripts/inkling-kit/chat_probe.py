"""Inkling adapter: render the checkpoint's actual Jinja, not generic chat fields."""
import copy
import json
from pathlib import Path
from jinja2 import Environment, StrictUndefined

root=Path(__file__).resolve().parents[2]
env=Environment(undefined=StrictUndefined)
env.filters['tojson']=lambda value,**kw: json.dumps(value,ensure_ascii=False,**kw)
def fail(message):
    raise ValueError(message)
env.globals['raise_exception']=fail
source=(root/'downloads/inkling-template.jinja').read_text()
source=source.replace('{%- generation -%}','').replace('{%- endgeneration -%}','')
template=env.from_string(source)

def normalize(messages):
    result=copy.deepcopy(messages)
    for m in result:
        m.setdefault('content',None)
        # Supply optional properties that the template expects as undefined/falsy.
        for key in ('tool_calls','reasoning_content','name','tool_call_id'):
            m.setdefault(key,None)
        for c in m.get('tool_calls') or []:
            args=c['function'].get('arguments')
            if isinstance(args,str):
                c['function']['arguments']=json.loads(args)
    return result

def simulate(chat,messages,tools=None,gen=False,enable_thinking=None,reasoning_effort=None):
    # Loom's toggle is an SDK extension: false selects the template's effort "none".
    if reasoning_effort is None and enable_thinking is False:
        reasoning_effort='none'
    return template.render(messages=normalize(messages),tools=tools or [],reasoning_effort=reasoning_effort)

def render_calls(chat,calls):
    out=''
    for c in calls:
        fn=c['function']; args=fn.get('arguments') or {}
        if isinstance(args,str): args=json.loads(args)
        args=dict(sorted(args.items()))
        payload='{"name":'+json.dumps(fn['name'],ensure_ascii=False)+',"args":'+json.dumps(args,ensure_ascii=False,separators=(',',':'))+'}'
        out+='<|message_model|>'+fn['name']+'<|content_invoke_tool_json|>'+payload+'<|end_message|>'
    return out

def raw_from_chat(chat,message,finished,thinking=None,prompt=None):
    out=''; reason=message.get('reasoning_content'); content=message.get('content') or ''; calls=message.get('tool_calls') or []
    if reason:
        out+='<|message_model|><|content_thinking|>'+reason
        if content or calls or finished: out+='<|end_message|>'
    if content:
        out+='<|message_model|><|content_text|>'+content
        if calls or finished: out+='<|end_message|>'
    out+=render_calls(chat,calls)
    if finished: out+='<|content_model_end_sampling|>'
    return out
