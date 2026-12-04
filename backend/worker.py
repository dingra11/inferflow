import asyncio,os,json,time,queue,threading
from contextlib import asynccontextmanager
from fastapi import FastAPI,HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel,Field

class Request(BaseModel):
    prompt:str=Field(min_length=1,max_length=12000)
    max_tokens:int=Field(default=64,ge=1,le=256)

class Engine:
    def __init__(self):
        self.model_id=os.getenv('MODEL_ID','demo'); self.device=os.getenv('MODEL_DEVICE','cpu')
        if self.model_id!='demo':
            import torch
            from transformers import AutoTokenizer,AutoModelForCausalLM
            self.torch=torch;self.tokenizer=AutoTokenizer.from_pretrained(self.model_id);self.tokenizer.padding_side='left';self.tokenizer.pad_token=self.tokenizer.pad_token or self.tokenizer.eos_token
            self.model=AutoModelForCausalLM.from_pretrained(self.model_id).to(self.device).eval()
    def generate(self,batch,emit):
        if self.model_id=='demo':
            texts=[('Demo mode (no trained model): '+r.prompt).split(' ')[:r.max_tokens] for r in batch]
            for i in range(max(map(len,texts))):
                for j,words in enumerate(texts):
                    if i<len(words):emit(j,(' ' if i else '')+words[i])
                time.sleep(.01)
            return
        # Batched autoregressive greedy decoding, shared prefill and KV cache.
        t=self.torch; tok=self.tokenizer; inputs=tok([r.prompt for r in batch],return_tensors='pt',padding=True,truncation=True,max_length=512).to(self.device)
        mask=inputs.attention_mask; ids=inputs.input_ids; cache=None; done=[False]*len(batch); generated=[[] for _ in batch]; emitted=['']*len(batch)
        with t.inference_mode():
            for step in range(max(r.max_tokens for r in batch)):
                positions=mask.long().cumsum(-1)-1; positions.masked_fill_(mask==0,0)
                output=self.model(input_ids=ids,attention_mask=mask,position_ids=positions[:,-ids.shape[1]:],past_key_values=cache,use_cache=True)
                cache=output.past_key_values; nxt=output.logits[:,-1,:].argmax(-1)
                for i,r in enumerate(batch):
                    n=int(nxt[i]);
                    if done[i]:continue
                    if n==tok.eos_token_id:done[i]=True;continue
                    generated[i].append(n)
                    text=tok.decode(generated[i],skip_special_tokens=True,clean_up_tokenization_spaces=False)
                    # Hold incomplete Unicode suffix until a subsequent step.
                    text=text.rstrip('\ufffd')
                    if text.startswith(emitted[i]):emit(i,text[len(emitted[i]):]);emitted[i]=text
                    if step+1>=r.max_tokens:done[i]=True
                if all(done):break
                ids=nxt[:,None];mask=t.cat([mask,t.ones((len(batch),1),device=self.device,dtype=mask.dtype)],dim=1)

class Scheduler:
    def __init__(self):
        self.engine=Engine();self.q=queue.Queue(maxsize=32);self.active=0;self.batches=0;self.completed=0;self.lock=threading.Lock();threading.Thread(target=self.run,daemon=True).start()
    def run(self):
        while True:
            batch=[self.q.get()];time.sleep(.025)
            while len(batch)<4:
                try:batch.append(self.q.get_nowait())
                except queue.Empty:break
            with self.lock:self.active=len(batch);self.batches+=1
            try:self.engine.generate([x[0] for x in batch],lambda i,s:batch[i][1].put({'token':s}) if s else None)
            except Exception as e:
                for _,out in batch:out.put({'error':str(e)})
            finally:
                for _,out in batch:out.put(None)
                with self.lock:self.completed+=len(batch);self.active=0
    def status(self):return {'model':self.engine.model_id,'queued':self.q.qsize(),'active':self.active,'batches':self.batches,'completed':self.completed}
@asynccontextmanager
async def lifespan(app):app.state.scheduler=Scheduler();yield
app=FastAPI(title='InferFlow worker',lifespan=lifespan)
@app.get('/health')
def health():return app.state.scheduler.status()
@app.post('/generate')
async def generate(r:Request):
    out=queue.Queue();s=app.state.scheduler
    try:s.q.put_nowait((r,out))
    except queue.Full:raise HTTPException(429,'worker queue full')
    async def stream():
        while True:
            try:item=await asyncio.to_thread(out.get,True,1)
            except queue.Empty:continue
            if item is None:break
            yield json.dumps(item)+'\n'
    return StreamingResponse(stream(),media_type='application/x-ndjson')
