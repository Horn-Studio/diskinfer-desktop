import json, os, re, sys, time, urllib.request
from pathlib import Path
SRC=Path(r'F:\Diskinfer\windows-app\lang\source-zh.json'); OUT=SRC.parent
API='https://token-plan-cn.xiaomimimo.com/v1/chat/completions'; KEY=os.environ.get('MIMO_KEY',''); MODEL='mimo-v2.6-pro'
def call(batch):
    payload={'model':MODEL,'messages':[
      {'role':'system','content':'You are a professional UI localization engine. Translate UI strings from Simplified Chinese. Return STRICT JSON only, no markdown. Preserve exactly placeholders ${...}, {{...}}, %s, %d, {name}, HTML tags, numbers and emoji. Do not translate protocol words, API paths, file names, URLs or code. Use concise UI wording. zhTW means natural Traditional Chinese used in Taiwan.'},
      {'role':'user','content':'Translate each item. Return {"items":[{"id":<id>,"en":"<English>","zhTW":"<Traditional Chinese>"}]} only.\nINPUT='+json.dumps(batch,ensure_ascii=False)}],
      'temperature':0,'max_tokens':6000,'thinking':{'type':'enabled'},'reasoning_effort':'high'}
    req=urllib.request.Request(API,data=json.dumps(payload,ensure_ascii=False).encode(),headers={'Authorization':'Bearer '+KEY,'Content-Type':'application/json'},method='POST')
    with urllib.request.urlopen(req,timeout=300) as r: obj=json.loads(r.read().decode('utf-8','replace'))
    content=obj['choices'][0]['message']['content'].strip(); content=re.sub(r'^```(?:json)?\s*','',content); content=re.sub(r'\s*```$','',content)
    m=re.search(r'\{.*\}',content,re.S)
    if m: content=m.group(0)
    return json.loads(content)
src=json.loads(SRC.read_text(encoding='utf-8'))['items']; out=OUT/'translations.json'; res={}
if out.exists():
    try: res=json.loads(out.read_text(encoding='utf-8'))
    except: res={}
missing=[x for x in src if str(x['id']) not in res]; print('remaining',len(missing),flush=True)
for start in range(0,len(missing),20):
    batch=missing[start:start+20]
    for attempt in range(3):
        try:
            got=call([{'id':x['id'],'zh':x['zh']} for x in batch]); by={int(x['id']):x for x in got.get('items',[]) if x.get('id') is not None}
            for x in batch:
                it=by.get(int(x['id']))
                if it and it.get('en') and it.get('zhTW'): res[str(x['id'])]={'zh':x['zh'],'en':str(it['en']),'zhTW':str(it['zhTW'])}
            out.write_text(json.dumps(res,ensure_ascii=False,indent=2),encoding='utf-8'); print('ok',len(res),flush=True); break
        except Exception as e: print('ERR',e,flush=True); time.sleep(3)
    time.sleep(.4)
print('done',len(res))
