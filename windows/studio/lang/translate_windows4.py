import json, os, re, time, urllib.request
from pathlib import Path
root=Path(r'F:\Diskinfer\windows-app'); src=json.loads((root/'lang/source-zh.json').read_text(encoding='utf-8'))['items']
old={}
for code,key in [('en','en'),('zh-TW','zhTW')]:
    p=root/'web/lang'/f'{code}.json'
    if p.exists():
        for zh,tr in json.loads(p.read_text(encoding='utf-8')).items(): old.setdefault(zh,{})[key]=tr
API='https://token-plan-cn.xiaomimimo.com/v1/chat/completions'; KEY=os.environ.get('MIMO_KEY',''); MODEL='mimo-v2.6-pro'
def call(batch):
    payload={'model':MODEL,'messages':[
      {'role':'system','content':'Translate UI strings from Simplified Chinese. Return STRICT JSON only, no markdown. Preserve placeholders, code, URLs, punctuation. zhTW = natural Taiwan Traditional Chinese.'},
      {'role':'user','content':'Return {"items":[{"id":<id>,"en":"...","zhTW":"..."}]} only. INPUT='+json.dumps(batch,ensure_ascii=False)}],
      'temperature':0,'max_tokens':4000,'thinking':{'type':'enabled'},'reasoning_effort':'high'}
    req=urllib.request.Request(API,data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=300) as r: obj=json.loads(r.read().decode('utf-8','replace'))
    c=obj['choices'][0]['message']['content'].strip(); c=re.sub(r'^```(?:json)?\s*','',c); c=re.sub(r'\s*```$','',c)
    m=re.search(r'\{.*\}',c,re.S)
    if m:c=m.group(0)
    return json.loads(c)
res={}; missing=[]
for it in src:
    o=old.get(it['zh'])
    if o and o.get('en') and o.get('zhTW'): res[str(it['id'])]={'zh':it['zh'],'en':o['en'],'zhTW':o['zhTW']}
    else: missing.append(it)
print('reuse',len(res),'missing',len(missing),flush=True)
for start in range(0,len(missing),20):
    batch=missing[start:start+20]
    for attempt in range(3):
        try:
            got=call([{'id':x['id'],'zh':x['zh']} for x in batch]); by={int(x['id']):x for x in got.get('items',[]) if x.get('id') is not None}
            for x in batch:
                it=by.get(int(x['id']))
                if it and it.get('en') and it.get('zhTW'): res[str(x['id'])]={'zh':x['zh'],'en':str(it['en']),'zhTW':str(it['zhTW'])}
            print('ok',len(res),flush=True); break
        except Exception as e: print('ERR',e,flush=True); time.sleep(3)
    time.sleep(.3)
for code,key in [('en','en'),('zh-TW','zhTW')]:
    d={}
    for it in src:
        t=res.get(str(it['id']))
        if t: d[it['zh']]=t[key]
    (root/'web/lang'/f'{code}.json').write_text(json.dumps(d,ensure_ascii=False,indent=2),encoding='utf-8')
    print(code,len(d))
