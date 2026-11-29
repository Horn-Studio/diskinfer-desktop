import json, os, re, time, urllib.request
from pathlib import Path
srcpath=Path(r'F:\Diskinfer\windows-app\lang\source-zh.json'); out=srcpath.parent
old_src=json.loads(srcpath.read_text(encoding='utf-8'))['items']
# previous source may already overwritten; derive reuse from old en/zh-TW packs (keys are old zh)
old={}
for code,key in [('en','en'),('zh-TW','zhTW')]:
    p=out.parent/'web/lang'/f'{code}.json'
    if p.exists():
        for zh,tr in json.loads(p.read_text(encoding='utf-8')).items(): old.setdefault(zh,{})[key]=tr
items=json.loads(srcpath.read_text(encoding='utf-8'))['items']
API='https://token-plan-cn.xiaomimimo.com/v1/chat/completions'; KEY=os.environ.get('MIMO_KEY',''); MODEL='mimo-v2.6-pro'
def call(batch):
    payload={'model':MODEL,'messages':[
      {'role':'system','content':'You are a professional UI localization engine. Translate UI strings from Simplified Chinese. Return STRICT JSON only, no markdown. Preserve exactly placeholders ${...}, {{...}}, %s, %d, {name}, HTML tags, numbers and emoji. Do not translate URLs, API paths, file names, protocol commands or code identifiers. Use concise UI wording. zhTW means natural Traditional Chinese used in Taiwan.'},
      {'role':'user','content':'Translate each item. Return {"items":[{"id":<id>,"en":"<English>","zhTW":"<Traditional Chinese>"}]} only.\nINPUT='+json.dumps(batch,ensure_ascii=False)}],
      'temperature':0,'max_tokens':6000,'thinking':{'type':'enabled'},'reasoning_effort':'high'}
    req=urllib.request.Request(API,data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=300) as r: obj=json.loads(r.read().decode('utf-8','replace'))
    c=obj['choices'][0]['message']['content'].strip(); c=re.sub(r'^```(?:json)?\s*','',c); c=re.sub(r'\s*```$','',c)
    m=re.search(r'\{.*\}',c,re.S)
    if m: c=m.group(0)
    return json.loads(c)
result={}
missing=[]
for it in items:
    o=old.get(it['zh'])
    if o and o.get('en') and o.get('zhTW'): result[str(it['id'])]={'zh':it['zh'],'en':o['en'],'zhTW':o['zhTW']}
    else: missing.append(it)
print('reuse',len(result),'missing',len(missing),flush=True)
for start in range(0,len(missing),20):
    batch=missing[start:start+20]
    for attempt in range(3):
        try:
            got=call([{'id':x['id'],'zh':x['zh']} for x in batch]); by={int(x['id']):x for x in got.get('items',[]) if x.get('id') is not None}
            for x in batch:
                it=by.get(int(x['id']))
                if it and it.get('en') and it.get('zhTW'): result[str(x['id'])]={'zh':x['zh'],'en':str(it['en']),'zhTW':str(it['zhTW'])}
            print('ok',len(result),'/',len(items),flush=True); break
        except Exception as e: print('ERR',e,flush=True); time.sleep(3)
    time.sleep(.4)
(out/'translations2.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('done',len(result))
