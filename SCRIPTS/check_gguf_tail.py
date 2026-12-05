"""GGUF structure + tail check (stdlib only). Parses the header, tensor table and checks that the
file ends exactly where the last tensor ends (no appended payload). Usage: python check_gguf_tail.py FILE [FILE...]"""
import struct, sys, os
# (elements per block, bytes per block) for ggml types
TS = {0:(1,4),1:(1,2),2:(32,18),3:(32,20),6:(32,22),7:(32,24),8:(32,34),9:(32,36),10:(256,84),11:(256,110),12:(256,144),
      13:(256,176),14:(256,210),15:(256,292),16:(256,66),17:(256,74),18:(256,98),19:(256,50),20:(32,18),21:(256,110),
      22:(256,82),23:(256,136),24:(1,1),25:(1,2),26:(1,4),27:(1,8),28:(1,8),29:(256,56),30:(1,2),34:(256,54),35:(256,66),39:(32,17)}   # 39 = MXFP4 (gpt-oss), added 2026-12-04
SCAL = {0:'<B',1:'<b',2:'<H',3:'<h',4:'<I',5:'<i',6:'<f',7:'<?',10:'<Q',11:'<q',12:'<d'}
def rd(f,fmt):
    n=struct.calcsize(fmt); b=f.read(n)
    if len(b)<n: raise EOFError
    return struct.unpack(fmt,b)[0]
def rstr(f):
    n=rd(f,'<Q')
    if n>1<<24: raise ValueError("string too long %d"%n)
    return f.read(n).decode('utf-8','replace')
def rval(f,t,depth=0):
    if t in SCAL: return rd(f,SCAL[t])
    if t==8: return rstr(f)
    if t==9:
        if depth>2: raise ValueError("nested arrays")
        et=rd(f,'<I'); n=rd(f,'<Q')
        if n>1<<26: raise ValueError("array too long")
        vals=[rval(f,et,depth+1) for _ in range(n)]
        return vals if n<5000 else ('<array of %d>'%n)
    raise ValueError("unknown kv type %d"%t)
def check(path):
    size=os.path.getsize(path); out={"file":path,"size":size,"ok":False,"notes":[]}
    with open(path,'rb') as f:
        if f.read(4)!=b'GGUF': out["notes"].append("NOT GGUF (bad magic)"); return out
        ver=rd(f,'<I'); nt=rd(f,'<Q'); nkv=rd(f,'<Q'); out.update(version=ver,tensors=nt,kv=nkv)
        if ver not in (2,3): out["notes"].append("unusual version"); 
        if nt>100000 or nkv>100000: out["notes"].append("implausible counts"); return out
        kv={}; 
        for _ in range(nkv):
            k=rstr(f); t=rd(f,'<I'); kv[k]=rval(f,t)
        align=kv.get("general.alignment",32); out["arch"]=kv.get("general.architecture"); out["name"]=kv.get("general.name")
        tens=[]
        for _ in range(nt):
            nm=rstr(f); nd=rd(f,'<I'); dims=[rd(f,'<Q') for _ in range(nd)]; ty=rd(f,'<I'); off=rd(f,'<Q'); tens.append((nm,dims,ty,off))
        hdr_end=f.tell(); data_off=(hdr_end+align-1)//align*align
    last=max(tens,key=lambda t:t[3]); el=1
    for d in last[1]: el*=d
    if last[2] not in TS: out["notes"].append("unknown tensor type %d; cannot verify exact end"%last[2]); out["last_end_min"]=data_off+last[3]; out["ok"]=None; return out
    be,bb=TS[last[2]]; nbytes=(el+be-1)//be*bb
    end=data_off+last[3]+nbytes; slack=size-end
    out.update(expected_end=end,slack_bytes=slack,types=sorted({t[2] for t in tens}))
    out["ok"]= (0<=slack<align) 
    if slack>=align: out["notes"].append("EXTRA %d bytes after last tensor"%slack)
    if slack<0: out["notes"].append("FILE TRUNCATED by %d bytes"%-slack)
    ctpl=kv.get("tokenizer.chat_template"); out["has_chat_template_in_gguf"]=bool(ctpl)
    if ctpl:
        out["chat_template_head"]=ctpl[:200]
    return out
if __name__=="__main__":
    import json
    for p in sys.argv[1:]:
        try: r=check(p)
        except Exception as e: r={"file":p,"ok":False,"notes":["parse error: %r"%e]}
        print(json.dumps(r,indent=1,default=str))
