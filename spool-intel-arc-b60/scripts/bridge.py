# Multiplexed loopback-only bridge between WSL and Windows.
# The controlling Windows PowerShell process starts this Windows script hidden.
import os, struct, subprocess, sys, threading, time

allowed=(18400,18401,18402)
header=struct.Struct("!BII")

def read_exact(f,n):
 data=bytearray()
 while len(data)<n:
  part=f.read(n-len(data))
  if not part: raise EOFError()
  data.extend(part)
 return bytes(data)

live_bridge_tasks=set()
def spawn(coro):
 task=__import__("asyncio").create_task(coro)
 live_bridge_tasks.add(task)
 task.add_done_callback(live_bridge_tasks.discard)
 return task

async def unused(): pass

def relay(loopback_server):
 import socket, select, queue
 # asyncio is available on both platforms.
 import asyncio
 async def run():
  loop=asyncio.get_running_loop()
  inp=sys.stdin.buffer
  out=sys.stdout.buffer
  incoming=asyncio.Queue()
  outgoing=queue.Queue()
  conns={}
  counter=[0]

  def reader():
   try:
    while True:
     kind,cid,n=header.unpack(read_exact(inp,header.size))
     if n>1024*1024: raise ValueError("Oversized bridge frame")
     data=read_exact(inp,n)
     loop.call_soon_threadsafe(incoming.put_nowait,(kind,cid,data))
   except Exception:
    loop.call_soon_threadsafe(incoming.put_nowait,None)

  def writer():
   try:
    while True:
     item=outgoing.get()
     if item is None:return
     out.write(item);out.flush()
   except Exception:
    os._exit(1)

  def send(kind,cid,data=b""):
   outgoing.put(header.pack(kind,cid,len(data))+data)

  threading.Thread(target=reader,daemon=True).start()
  threading.Thread(target=writer,daemon=True).start()

  async def pump(cid,r,w):
   try:
    while True:
     data=await r.read(65536)
     if not data:break
     # Avoid unbounded buffering if the other side is slower.
     while outgoing.qsize()>256: await asyncio.sleep(.005)
     send(2,cid,data)
   except Exception:
    pass
   finally:
    send(3,cid)
    conns.pop(cid,None)
    try:w.close()
    except Exception:pass

  async def accept(r,w,port):
   counter[0]+=1;cid=counter[0]
   conns[cid]=(r,w,asyncio.Queue())
   send(1,cid,struct.pack("!I",port))
   start_writer(cid,w)
   spawn(pump(cid,r,w))

  def start_writer(cid,w):
   q=conns[cid][2]
   async def write():
    try:
     while True:
      data=await q.get()
      if data is None:break
      w.write(data);await w.drain()
    except Exception:pass
    finally:
     try:w.close()
     except Exception:pass
   spawn(write())

  servers=[]
  done=asyncio.Event()

  async def dispatch():
   while True:
    item=await incoming.get()
    if item is None:
     done.set();return
    kind,cid,data=item
    if kind==1 and not loopback_server:
     port=struct.unpack("!I",data)[0]
     if port not in allowed:raise ValueError("Disallowed port")
     q=asyncio.Queue()
     conns[cid]=(None,None,q)
     async def connect(cid=cid,port=port,q=q):
      try:
       r,w=await asyncio.open_connection("127.0.0.1",port)
       if cid not in conns:
        w.close();return
       conns[cid]=(r,w,q)
       start_writer(cid,w)
       spawn(pump(cid,r,w))
      except Exception:
       conns.pop(cid,None);send(3,cid)
     spawn(connect())
    elif kind==2:
     if cid in conns:conns[cid][2].put_nowait(data)
    elif kind==3:
     c=conns.pop(cid,None)
     if c:c[2].put_nowait(None)

  if loopback_server:
   for port in allowed:
    async def handler(r,w,port=port):await accept(r,w,port)
    servers.append(await asyncio.start_server(handler,"127.0.0.1",port+10,backlog=512))
  send(4,0,b"ready")
  task=asyncio.create_task(dispatch())
  await done.wait()
  for s in servers:s.close()
  task.cancel()
 asyncio.run(run())

if __name__=="__main__":
 if len(sys.argv)>1 and sys.argv[1]=="linux":
  relay(True)
 elif len(sys.argv)>1 and sys.argv[1]=="windows":
  # Proxy frames through this single Windows-launched process tree.
  base=subprocess.check_output(["wsl.exe","-d","Ubuntu","--exec","wslpath","-a",os.path.dirname(os.path.abspath(__file__))],text=True).strip()
  args=["wsl.exe","-d","Ubuntu","--exec",base+"/venv/bin/python","-u",base+"/bridge.py","linux"]
  child=subprocess.Popen(args,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=sys.stderr,
                         creationflags=getattr(subprocess,"CREATE_NO_WINDOW",0),bufsize=0)
  # Replace the stdio relay's streams by duplicating OS descriptors.
  os.dup2(child.stdout.fileno(),0)
  os.dup2(child.stdin.fileno(),1)
  import io
  sys.stdin=io.TextIOWrapper(io.FileIO(0,"r",closefd=False),encoding="utf-8")
  sys.stdout=io.TextIOWrapper(io.FileIO(1,"w",closefd=False),encoding="utf-8")
  try:relay(False)
  finally:
   if child.poll() is None:child.terminate()
 else:
  raise SystemExit("Use windows or linux")
