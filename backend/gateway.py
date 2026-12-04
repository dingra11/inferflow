import asyncio,os,json,time,uuid
from contextlib import asynccontextmanager
import httpx
from fastapi import FastAPI,HTTPException,Request,Header
from fastapi.staticfiles import StaticFiles
from fastapi.responses import StreamingResponse,PlainTextResponse,HTMLResponse
from pydantic import BaseModel,Field
from typing import Literal
from pathlib import Path
WORKERS=os.getenv('WORKERS','http://127.0.0.1:8101,http://127.0.0.1:8102').split(',')
API_KEY=os.getenv('INFERFLOW_API_KEY',''); LIMIT=32
class Message(BaseModel):
 role:Literal['system','user','assistant'];content:str=Field(min_length=1,max_length=8000)
class Chat(BaseModel):
 model:str='inferflow';messages:list[Message]=Field(min_length=1,max_length=32);max_tokens:int=Field(default=64,ge=1,le=256);stream:bool=False
@asynccontextmanager
async def lifespan(app):
 app.state.http=httpx.AsyncClient(timeout=httpx.Timeout(180,connect=2));app.state.lock=asyncio.Lock();app.state.inflight={w:0 for w in WORKERS};app.state.total=0;app.state.failed=0;yield;await app.state.http.aclose()
app=FastAPI(title='InferFlow API',lifespan=lifespan)
async def statuses():
 async def probe(w):
  try:
   r=await app.state.http.get(w+'/health',timeout=2);r.raise_for_status();return w,r.json()
  except (httpx.HTTPError,ValueError):return w,None
 return dict(await asyncio.gather(*(probe(w) for w in WORKERS)))
@app.get('/health')
async def health():return {'workers':await statuses(),'inflight':app.state.inflight}
@app.get('/v1/models')
async def models():return {'object':'list','data':[{'id':'inferflow','object':'model','owned_by':'local'}]}
@app.get('/metrics',response_class=PlainTextResponse)
async def metrics():return f'inferflow_requests_total {app.state.total}\ninferflow_failed_total {app.state.failed}\ninferflow_inflight {sum(app.state.inflight.values())}\n'
@app.get('/',response_class=HTMLResponse)
def home():return (Path(__file__).resolve().parents[1]/'frontend'/'index.html').read_text()
@app.post('/v1/chat/completions')
async def chat(body:Chat,request:Request,authorization:str|None=Header(default=None)):
 if API_KEY and authorization!='Bearer '+API_KEY:raise HTTPException(401,'invalid API key')
 if body.model!='inferflow':raise HTTPException(404,'unknown model')
 prompt='\n'.join(m.role+': '+m.content for m in body.messages)+'\nassistant:'
 if len(prompt)>12000:raise HTTPException(413,'prompt too long')
 st=await statuses();live=[w for w,v in st.items() if v is not None]
 if not live:raise HTTPException(503,'no healthy workers')
 async with app.state.lock:
  if sum(app.state.inflight.values())>=LIMIT:raise HTTPException(429,'gateway capacity reached')
  w=min(live,key=lambda w:(app.state.inflight[w]+st[w]['queued']+st[w]['active'],w));app.state.inflight[w]+=1;app.state.total+=1
 id='chatcmpl-'+uuid.uuid4().hex; created=int(time.time())
 try:
  req=app.state.http.build_request('POST',w+'/generate',json={'prompt':prompt,'max_tokens':body.max_tokens});res=await app.state.http.send(req,stream=True);res.raise_for_status()
 except httpx.HTTPError as e:
  if 'res' in locals():await res.aclose()
  app.state.inflight[w]-=1;app.state.failed+=1;raise HTTPException(503,'worker unavailable') from e
 async def tokens():
  try:
   async for line in res.aiter_lines():
    if await request.is_disconnected():break
    if line:
     item=json.loads(line)
     if 'error' in item:raise RuntimeError(item['error'])
     yield item['token']
  finally:await res.aclose();app.state.inflight[w]-=1
 def chunk(delta,finish=None):return {'id':id,'object':'chat.completion.chunk','created':created,'model':'inferflow','choices':[{'index':0,'delta':delta,'finish_reason':finish}]}
 if body.stream:
  async def sse():
   try:
    yield 'data: '+json.dumps(chunk({'role':'assistant'}))+'\n\n'
    async for token in tokens():yield 'data: '+json.dumps(chunk({'content':token}))+'\n\n'
    yield 'data: '+json.dumps(chunk({},'stop'))+'\n\n'
   except Exception:
    app.state.failed+=1;yield 'data: '+json.dumps({'error':{'message':'generation failed'}})+'\n\n'
   yield 'data: [DONE]\n\n'
  return StreamingResponse(sse(),media_type='text/event-stream')
 try:text=''.join([x async for x in tokens()])
 except Exception as e:app.state.failed+=1;raise HTTPException(502,'generation failed') from e
 return {'id':id,'object':'chat.completion','created':created,'model':'inferflow','choices':[{'index':0,'message':{'role':'assistant','content':text},'finish_reason':'stop'}]}

app.mount('/assets', StaticFiles(directory=Path(__file__).resolve().parents[1]/'frontend'/'assets'), name='assets')
