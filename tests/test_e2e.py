import subprocess,sys,os,time,unittest,concurrent.futures,httpx,socket
class E2E(unittest.TestCase):
 def test_two_workers(self):
  ports=[];ps=[]
  for _ in range(3):
   with socket.socket() as s:s.bind(('127.0.0.1',0));ports.append(s.getsockname()[1])
  urls=[f'http://127.0.0.1:{p}' for p in ports];env={**os.environ,'MODEL_ID':'demo','WORKERS':','.join(urls[:2]),'INFERFLOW_API_KEY':'test'}
  try:
   for i,m in enumerate(['worker','worker','gateway']):ps.append(subprocess.Popen([sys.executable,'-m','uvicorn',m+':app','--port',str(ports[i])],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL))
   for _ in range(80):
    try:
     if all(httpx.get(u+'/health',timeout=.5).is_success for u in urls):break
    except httpx.HTTPError:pass
    time.sleep(.1)
   payload={'messages':[{'role':'user','content':'hello world'}]};h={'Authorization':'Bearer test'};u=urls[-1]+'/v1/chat/completions'
   self.assertEqual(httpx.post(u,json=payload).status_code,401)
   def request(_):return httpx.post(u,json=payload,headers=h,timeout=15).json()['choices'][0]['message']['content']
   with concurrent.futures.ThreadPoolExecutor(8) as pool:self.assertTrue(all('hello world' in x for x in pool.map(request,range(8))))
   r=httpx.post(u,json={**payload,'stream':True},headers=h);self.assertIn('[DONE]',r.text);self.assertIn('chat.completion.chunk',r.text)
   self.assertTrue(all(httpx.get(x+'/health').json()['completed']>0 for x in urls[:2]));ps[0].terminate();ps[0].wait();self.assertIn('hello world',request(0))
  finally:
   for p in ps:
    if p.poll() is None:p.terminate()
    p.wait()
if __name__=='__main__':unittest.main()
