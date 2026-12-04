import argparse,httpx,time,concurrent.futures,statistics,json,os
p=argparse.ArgumentParser();p.add_argument('--requests',type=int,default=20);p.add_argument('--clients',type=int,default=8);p.add_argument('--url',default='http://localhost:8100');a=p.parse_args()
def run(i):
 start=time.perf_counter();first=None;chunks=0
 with httpx.stream('POST',a.url+'/v1/chat/completions',json={'messages':[{'role':'user','content':f'Explain event streaming {i}'}],'stream':True,'max_tokens':64},headers={'Authorization':'Bearer '+os.getenv('INFERFLOW_API_KEY','')},timeout=180) as r:
  r.raise_for_status()
  for line in r.iter_lines():
   if not line.startswith('data: ') or line=='data: [DONE]':continue
   obj=json.loads(line[6:]);
   if 'error' in obj:raise RuntimeError(obj['error'])
   if obj['choices'][0]['delta'].get('content'):
    if first is None:first=time.perf_counter()-start
    chunks+=1
 return first or 0,time.perf_counter()-start,chunks
start=time.perf_counter()
with concurrent.futures.ThreadPoolExecutor(a.clients) as p:results=list(p.map(run,range(a.requests)))
lat=sorted(x[1]*1000 for x in results);print(json.dumps({'requests':len(results),'requests_per_sec':len(results)/(time.perf_counter()-start),'mean_ttft_ms':statistics.mean(x[0]*1000 for x in results),'p95_ms':lat[int((len(lat)-1)*.95)],'stream_chunks':sum(x[2] for x in results),'note':'Chunks are not tokenizer tokens; demo performance is not model performance.'},indent=2))
