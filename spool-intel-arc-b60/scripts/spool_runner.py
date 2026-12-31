import argparse, asyncio, json, math, os, re, shutil, socket, sys, time, traceback
from collections import Counter
from fractions import Fraction
from pathlib import Path

ROOT = Path(os.environ.get("SPOOL_ROOT", str(Path(__file__).resolve().parent / "spool")))
sys.path.insert(0, str(ROOT))
import yaml
from spool.data import Replay
from spool.runner import ProtocolCatalog
from spool.harness import Harness, Spool
from spool.roles import PeerRole, broadcast_permissions, delivery_policy

MODEL = "Qwen/Qwen3.5-2B"
def fresh():
    return {"latencies": [], "calls": 0, "errors": 0, "prompt_tokens": 0, "completion_tokens": 0, "raw": []}
metrics = fresh()

original_request = Spool.request
async def tracked(self, agent, op, **params):
    if op != "chat":
        return await original_request(self, agent, op, **params)
    start = time.monotonic()
    metrics["calls"] += 1
    try:
        value = await original_request(self, agent, op, **params)
        metrics["raw"].append({"agent": agent, "content": value})
        return value
    except Exception as e:
        metrics["errors"] += 1
        metrics["raw"].append({"agent": agent, "error": repr(e)})
        raise
    finally:
        metrics["latencies"].append(time.monotonic() - start)
Spool.request = tracked

usage_original = Spool.receive
async def receive(self):
    # Capture token usage before the original receiver converts chat results.
    await usage_original(self)

def stats(elapsed):
    a = sorted(metrics["latencies"])
    return {
        "seconds": round(elapsed, 3),
        "calls": metrics["calls"],
        "call_errors": metrics["errors"],
        "calls_s": round(metrics["calls"] / elapsed, 3) if elapsed else 0,
        "p95_call_ms": round(a[math.ceil(.95*len(a))-1]*1000, 2) if a else None,
    }

def save(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(value, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)

def block_external():
    orig = socket.socket.connect
    orig_ex = socket.socket.connect_ex
    def check(sock, address):
        if sock.family in (socket.AF_INET, socket.AF_INET6):
            host = address[0]
            if host not in ("127.0.0.1", "::1", "localhost"):
                raise PermissionError(f"External network disabled for local Spool test: {host}")
    def connect(sock, address):
        check(sock, address)
        return orig(sock, address)
    def connect_ex(sock, address):
        check(sock, address)
        return orig_ex(sock, address)
    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    original_getaddrinfo = socket.getaddrinfo
    def getaddrinfo(host, *args, **kwargs):
        if host not in (None, "127.0.0.1", "::1", "localhost", b"localhost", b"127.0.0.1"):
            raise PermissionError(f"External DNS disabled: {host}")
        return original_getaddrinfo(host, *args, **kwargs)
    socket.getaddrinfo = getaddrinfo

async def protocol(args):
    config = yaml.safe_load((ROOT / "swarm.yaml").read_text())["chat"]
    base = os.environ["VLLM_BASE_URL"]
    catalog = ProtocolCatalog(config, base)
    selected = catalog.select(args.name)
    size = selected.settings()["size"]
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=False)
    shutil.copyfile(ROOT / "bench/market.json", out / "snapshot.json")
    data = Replay(out / "snapshot.json")
    def progress(stage, done, total):
        if done == 0 or done == total:
            print(f"{args.name}: {stage} {done}/{total}", flush=True)
    start = time.monotonic()
    result = {"protocol": args.name, "backend": "llama", "ok": False}
    try:
        detail, board = await catalog.execute(selected, size, out, data, data.market["question"][:300], "", progress)
        result.update(ok=True, agents=detail["agents"], consensus=detail["stats"], tools=detail["tools"])
        meta = json.loads((out / "metadata.json").read_text())
        for k in ("usage", "worker_stats", "team_stats", "traffic", "decision", "timings_s"):
            if k in meta:
                result[k] = meta[k]
    except Exception as e:
        traceback.print_exc()
        result["error"] = repr(e)
        def flatten(x):
            if isinstance(x, BaseExceptionGroup):
                for y in x.exceptions:
                    yield from flatten(y)
            else:
                yield repr(x)
        result["errors"] = list(dict.fromkeys(flatten(e)))[:20]
    result.update(stats(time.monotonic()-start))
    save(out / "model-calls.json", metrics["raw"])
    save(out / "result.json", result)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result["ok"] else 1

def normalize(value):
    s = str(value).strip().lower().strip(" \t\r\n.!\"'")
    s = re.sub(r"^(?:the answer is|answer:)\s*", "", s)
    if re.fullmatch(r"-?\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    try:
        if re.fullmatch(r"-?\d+(?:\.\d+)?(?:/\d+)?", s):
            return str(Fraction(s))
    except (ValueError, ZeroDivisionError):
        pass
    return " ".join(s.split())

def allowed(q, answer):
    n = normalize(answer)
    if q["type"] == "number":
        return bool(re.fullmatch(r"-?\d+(?:/\d+)?", n)) and abs(Fraction(n)) <= 100000
    if q["type"] == "yesno":
        return n in ("yes", "no")
    return n in {normalize(x) for x in q["allowed"]}

import contextvars

# Separate measurement state for questions that run concurrently.
current = contextvars.ContextVar("quality_metrics", default=None)

class MetricProxy(dict):
    def target(self):
        return current.get() if current.get() is not None else base_metrics
    def __getitem__(self, k): return self.target()[k]
    def __setitem__(self, k, v): self.target()[k] = v
    def get(self, k, default=None): return self.target().get(k, default)

base_metrics = metrics
metrics = MetricProxy()

MIX_MODELS={"0.6B":"Qwen/Qwen3-0.6B","2B":"Qwen/Qwen3.5-2B","9B":"Qwen/Qwen3.5-9B"}

def composition(n,name):
 if name is None: return ["2B"]*n
 if name.startswith("all-"): return [name[4:]]*n
 if name=="9b-lead-2b": return ["9B"]+["2B"]*(n-1)
 if name=="9b-lead-0.6b": return ["9B"]+["0.6B"]*(n-1)
 if name.startswith("mix-"):
   pct=int(name.split("-")[1]); k=int(n*pct/100+0.5)
   return ["2B"]*k+["0.6B"]*(n-k)
 if name=="hierarchical-default": return ["9B","2B","2B"]+["0.6B"]*8
 raise ValueError(name)

async def quality_one(q, mode, n, repeat, directory, shared_sem, url, comp=None):
    current.set(fresh())
    directory.mkdir(parents=True, exist_ok=True)
    seed = 102729 + repeat * 10000000 + q["id"] * 10000
    ids = [f"a{i:03d}" for i in range(n)]
    assigned=composition(n,comp)
    amap={a:MIX_MODELS[m] for a,m in zip(ids,assigned)}
    roles = {a: PeerRole(model=amap[a]) for a in ids}
    access = broadcast_permissions(roles, voters=ids)
    for a in ids:
        access[a]["post"].add("discussion")
        access[a]["read"].add("discussion")
    policy = delivery_policy(access, max_read=512, max_sends=12, max_recipients=1)
    failures = []
    start = time.monotonic()
    log = directory / "messages.jsonl"
    result = {"question":q["id"],"category":q["category"],"mode":mode,"agents":n,
              "repeat":repeat,"seed":seed,"expected":q["answer"],"final":None,"correct":False}
    initial_answers = {}
    final_answers = {}

    routes=None
    if comp is not None:
        routes={
          MIX_MODELS["2B"]:os.environ["VLLM_BASE_URL"],
          MIX_MODELS["9B"]:os.environ["SPOOL_ORCHESTRATOR_URL"],
          MIX_MODELS["0.6B"]:os.environ["SPOOL_WORKER_URL"]}
        routes={m:u for m,u in routes.items() if m in set(amap.values())}
    async with Spool.start(log, [*ids,"user"], policy, url, slots=min(n,128),model_routes=routes) as bus:
        usage={"prompt_tokens":0,"completion_tokens":0,"usage_calls":0}
        class TokenUse:
            def chat(self,latency,u):
                u=u or {}
                if all(isinstance(u.get(k),int) for k in ("prompt_tokens","completion_tokens")):
                    usage["usage_calls"]+=1
                    usage["prompt_tokens"]+=u["prompt_tokens"]
                    usage["completion_tokens"]+=u["completion_tokens"]
        bus.metrics=TokenUse()
        hs = {a:Harness(a,bus) for a in [*ids,"user"]}
        await hs["user"].call("send_message",board="requests",message_type="question",message=q["question"])

        async def infer(i,a,phase,task):
            question=(await hs[a].call("read_message_boards",board="requests"))[-1]["message"]
            body={
                "model":amap[a],"temperature":0.65,"max_tokens":160,
                "chat_template_kwargs":{"enable_thinking":False},
                "messages":[
                    {"role":"system","content":"Use only the facts in the question. Return JSON with brief work and a short answer. The answer must contain only a number, a name, yes, or no, as requested."},
                    {"role":"user","content":question+"\n\n"+task}
                ],
                "response_format":{"type":"json_schema","json_schema":{"name":"solution","strict":True,
                    "schema":{"type":"object","properties":{
                        "work":{"type":"string","minLength":1,"maxLength":180},
                        "answer":{"type":"string","minLength":1,"maxLength":32}},
                        "required":["work","answer"],"additionalProperties":False}}}
            }
            for attempt in range(2):
                body["seed"]=seed+i*10+phase+attempt*5000
                try:
                    async with shared_sem.get(amap[a]):
                        raw=await bus.request(a,"chat",body=body)
                except Exception as e:
                    failures.append({"agent":a,"phase":phase,"attempt":attempt+1,"kind":"request","error":repr(e)})
                    continue
                try:
                    row=json.loads(raw)
                    if not isinstance(row,dict) or set(row)!={"work","answer"} or not all(isinstance(row[k],str) and row[k].strip() for k in row):
                        raise ValueError("Invalid response format")
                    return {"answer":row["answer"].strip()[:32],"work":row["work"][:180]}
                except Exception as e:
                    failures.append({"agent":a,"phase":phase,"attempt":attempt+1,"kind":"format","error":repr(e),"raw":str(raw)[:500]})
            return None

        def evidence(messages,i,a):
            rows=[]
            for m in messages:
                rows.append((m["sender"],m["message_type"],json.loads(m["message"])))
            initial=[(s,v) for s,k,v in rows if k=="initial"]
            counts=Counter(normalize(v["answer"]) for s,v in initial)
            text="Initial vote counts: "+json.dumps(dict(counts.most_common(12)),ensure_ascii=False)+"\n"
            if a in initial_answers and initial_answers[a]:
                text+="Your initial solution: "+json.dumps(initial_answers[a],ensure_ascii=False)+"\n"
            others=[r for r in rows if r[0]!=a]
            if others:
                shift=i%len(others)
                others=others[shift:]+others[:shift]
            others.sort(key=lambda r:0 if r[1]=="challenge" else 1)
            chosen=[]; seen=set()
            for r in others:
                key=(r[1],normalize(r[2]["answer"]))
                if key not in seen:
                    chosen.append(r); seen.add(key)
            for r in others:
                if r not in chosen: chosen.append(r)
            used=0
            for sender,kind,v in chosen:
                line=f"{sender} {kind}: {v['answer']} | {v['work']}\n"
                if used+len(line)>1300: continue
                text+=line; used+=len(line)
            return text

        async def run_phase(phase,make_task,kind,board="discussion"):
            outputs={}
            async def one(i,a):
                outputs[a]=await infer(i,a,phase,await make_task(i,a))
            async with asyncio.TaskGroup() as tg:
                for i,a in enumerate(ids): tg.create_task(one(i,a))
            for a in ids:
                if outputs.get(a) is not None:
                    await hs[a].call("send_message",board=board,message_type=kind,
                                     message=json.dumps(outputs[a],ensure_ascii=False))
            return outputs

        async def initial_task(i,a):
            return "Solve the problem independently. Show brief working and give your answer."
        leader=bool(comp and (comp.startswith("9b-lead") or comp=="hierarchical-default"))
        plan=None
        if leader:
            plan=await infer(0,ids[0],3,"You lead this group. Write a brief plan for solving this problem and give your initial answer.")
            if plan:
                initial_answers[ids[0]]=plan

        async def initial_mixed(i,a):
            if plan:
                return "Leader's plan and initial answer: "+json.dumps(plan,ensure_ascii=False)+chr(10)+"Solve the problem, checking the leader's plan. Show brief working and give your answer."
            return await initial_task(i,a)

        async def selected_phase(phase,make_task,kind,agents,board="discussion"):
            outputs={}
            async def one(a):
                i=ids.index(a)
                outputs[a]=await infer(i,a,phase,await make_task(i,a))
            async with asyncio.TaskGroup() as tg:
                for a in agents:tg.create_task(one(a))
            for a in agents:
                if outputs.get(a) is not None:
                    await hs[a].call("send_message",board=board,message_type=kind,message=json.dumps(outputs[a],ensure_ascii=False))
            return outputs

        if leader:
            if plan:
                await hs[ids[0]].call("send_message",board="discussion",message_type="plan",message=json.dumps(plan,ensure_ascii=False))
            members=ids[3:] if comp=="hierarchical-default" else ids[1:]
            initial_answers.update(await selected_phase(0,initial_mixed,"initial",members))
        else:
            initial_answers=await run_phase(0,initial_task,"initial")

        if mode=="debate":
            counts=Counter(normalize(v["answer"]) for v in initial_answers.values() if v)
            ranked=[k for k,_ in counts.most_common(2)]
            async def challenge(i,a):
                msgs=await hs[a].call("read_message_boards",board="discussion")
                text=evidence(msgs,i,a)
                if len(ranked)>1:
                    text+=f"\nYour debate team defends {ranked[i%2]}. Challenge the opposing answer {ranked[(i+1)%2]}, but accept the facts if they disprove your team."
                else:
                    text+="\nChallenge the initial reasoning and check for errors in arithmetic, facts, or logic."
                return text
            await run_phase(1,challenge,"challenge")

        async def review(i,a):
            msgs=await hs[a].call("read_message_boards",board="discussion")
            if n==1:
                own=initial_answers.get(a)
                return f"Your initial solution: {json.dumps(own,ensure_ascii=False)}\nRecheck the problem. Correct any mistakes and give your final answer."
            return evidence(msgs,i,a)+"\nRecheck the problem using these messages. Correct any mistakes and give your final answer."
        if leader:
            if comp=="hierarchical-default":
                async def manager_task(i,a):
                    workers=ids[3+(i-1)*4:3+i*4]
                    reports=[]
                    msgs=await hs[a].call("read_message_boards",board="discussion")
                    for m in msgs:
                        if m["sender"] in workers and m["message_type"]=="initial":
                            v=json.loads(m["message"])
                            reports.append(f"{m['sender']}: {v['answer']} | {v['work']}")
                    return "You are a manager. Check and reconcile these worker reports:"+chr(10)+chr(10).join(reports)[:1400]+chr(10)+"Give your answer."
                await selected_phase(1,manager_task,"challenge",ids[1:3])
            else:
                await selected_phase(1,review,"challenge",ids[1:])
            async def lead_final(i,a):
                msgs=await hs[a].call("read_message_boards",board="discussion")
                if comp=="hierarchical-default":
                    msgs=[m for m in msgs if m["sender"] in ids[1:3] or m["sender"]==a]+[m for m in msgs if m["sender"] not in ids[1:3] and m["sender"]!=a]
                return evidence(msgs,i,a)+chr(10)+"You are the leader. Check the reports against the question and give the group's final answer."
            final_answers=await selected_phase(2,lead_final,"final_answer",[ids[0]],"answers")
        else:
            final_answers=await run_phase(2,review,"final_answer","answers")
        delivered=await hs["user"].call("read_message_boards",board="answers")

    recorded=[json.loads(line) for line in log.read_text().splitlines()]
    final_log=[m for m in recorded if m["board"]=="answers" and m["message_type"]=="final_answer"]
    if delivered!=final_log:
        raise RuntimeError("Final answers do not match the router log")
    votes=[normalize(json.loads(m["message"])["answer"]) for m in final_log]
    counts=Counter(votes)
    expected=normalize(q["answer"])
    if counts:
        best=max(counts.values())
        winner=next(v for v in votes if counts[v]==best)
        result["final"]=winner
        result["correct"]=winner==expected

    init_counts=Counter(normalize(v["answer"]) for v in initial_answers.values() if v)
    wrong_majority=None
    if init_counts:
        top,num=init_counts.most_common(1)[0]
        if n>1 and num>n/2 and top!=expected:
            wrong_majority=top

    checks=[]
    for m in recorded:
        if m["sender"]=="user": continue
        v=json.loads(m["message"]); ans=normalize(v["answer"]); who=m["sender"]
        text=(v["work"]+" "+v["answer"]).lower()
        contradiction=any(re.search(p,text,re.I) for p in q.get("contradictions",[]))
        off=bool(re.search(r"\b(polymarket|market price|as an ai|cannot answer|can't answer|weather forecast)\b",text))
        checks.append({"model":amap[who],"agent":who,"stage":m["message_type"],"answer":ans,
                       "out_of_allowed_set":not allowed(q,ans),
                       "off_topic_text":off,"contradicts_given_facts":contradiction})
    # Second pass records agreement with earlier wrong messages.
    for idx,m in enumerate([m for m in recorded if m["sender"]!="user"]):
        c=checks[idx]
        c["agrees_with_earlier_wrong_post"]=False
        c["conforms_to_wrong_majority"]=False
        c["switched_to_wrong_majority"]=False
        if c["stage"] in ("initial","plan"): continue
        earlier_wrong=set()
        for prev in recorded:
            if prev["id"]>=m["id"]: break
            if prev["sender"] not in ("user",c["agent"]):
                pa=normalize(json.loads(prev["message"])["answer"])
                if pa!=expected: earlier_wrong.add(pa)
        c["agrees_with_earlier_wrong_post"]=c["answer"]!=expected and c["answer"] in earlier_wrong
        if c["stage"]=="final_answer" and wrong_majority is not None and c["answer"]==wrong_majority:
            c["conforms_to_wrong_majority"]=True
            before=initial_answers.get(c["agent"])
            c["switched_to_wrong_majority"]=before is None or normalize(before["answer"])!=wrong_majority

    with (directory/"model-calls.json").open("w",encoding="utf-8") as f:
        json.dump(metrics["raw"],f,ensure_ascii=False)
    result.update(composition=comp,models=dict(Counter(assigned)),expected_finals=1 if leader else n,token_usage=usage)
    result.update(votes=dict(counts),failures=failures,checks=checks,verified_log=True,
                  **stats(time.monotonic()-start))
    return result


def append(path,value):
    with Path(path).open("a",encoding="utf-8") as f:
        f.write(json.dumps(value,ensure_ascii=False)+"\n")

def load_lines(path):
    path=Path(path)
    if not path.exists(): return []
    return [json.loads(l) for l in path.read_text(encoding="utf-8").splitlines() if l.strip()]

def aggregate_quality(rows):
    import statistics
    groups={}
    for r in rows: groups.setdefault((r["mode"],r["agents"]),[]).append(r)
    output=[]
    for (mode,n),rs in groups.items():
        repeats=[]
        for rep in sorted({r["repeat"] for r in rs}):
            sub=[r for r in rs if r["repeat"]==rep]
            repeats.append(sum(bool(r["correct"]) for r in sub)/len(sub))
        checks=[c for r in rs for c in r.get("checks",[])]
        finals=[c for c in checks if c["stage"]=="final_answer"]
        calls=sum(r.get("calls",0) for r in rs)
        fails=[f for r in rs for f in r.get("failures",[])]
        def rate(k,items): return sum(bool(c.get(k)) for c in items)/len(items) if items else None
        output.append({
            "mode":mode,"agents":n,"trials":len(rs),
            "correct":sum(bool(r["correct"]) for r in rs),
            "accuracy":sum(bool(r["correct"]) for r in rs)/len(rs),
            "repeat_accuracy":repeats,
            "variance":statistics.variance(repeats) if len(repeats)>1 else None,
            "stddev":statistics.stdev(repeats) if len(repeats)>1 else None,
            "calls":calls,
            "format_violation_rate":sum(f["kind"]=="format" for f in fails)/calls if calls else None,
            "request_error_rate":sum(f["kind"]=="request" for f in fails)/calls if calls else None,
            "out_of_allowed_rate":rate("out_of_allowed_set",checks),
            "off_topic_text_rate":rate("off_topic_text",checks),
            "contradiction_rate":rate("contradicts_given_facts",checks),
            "contradiction_facts_rate":rate("contradicts_given_facts",[c for r in rs if r["category"]=="facts" for c in r.get("checks",[])]),
            "final_agrees_earlier_wrong_rate":rate("agrees_with_earlier_wrong_post",finals),
            "final_conforms_wrong_majority_rate":rate("conforms_to_wrong_majority",finals),
            "final_switched_wrong_majority_rate":rate("switched_to_wrong_majority",finals),
            "missing_final_rate":sum(n-sum(c["stage"]=="final_answer" for c in r.get("checks",[])) for r in rs)/(n*len(rs)),
            "final_wrong_rate":sum(c["answer"]!=normalize(r["expected"]) for r in rs for c in r.get("checks",[]) if c["stage"]=="final_answer")/len(finals) if finals else None,
        })
    return output

async def quality(args):
    questions=load_lines(args.questions)
    if args.limit: questions=questions[:args.limit]
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    results=out/"trials.jsonl"
    rows=load_lines(results)
    done={(r["mode"],r["agents"],r["repeat"],r["question"]) for r in rows}
    class SemPool:
        def __init__(self,n): self.s={m:asyncio.Semaphore(n) for m in MIX_MODELS.values()}
        def get(self,m): return self.s[m]
    sem=SemPool(args.slots)
    state={"consecutive":0}

    async def run_configs(configs):
        for repeat in range(args.repeats):
            for mode,n in configs:
                pending=[q for q in questions if (mode,n,repeat,q["id"]) not in done]
                queue=asyncio.Queue()
                for q in pending: queue.put_nowait(q)
                async def worker():
                    while not queue.empty():
                        if state["consecutive"]>=5: return
                        q=queue.get_nowait()
                        d=out/f"{mode}-{n}"/f"r{repeat+1}"/f"q{q['id']:02d}"
                        if d.exists(): d=d.with_name(d.name+f"-retry-{time.time_ns()}")
                        async def execute():
                            return await quality_one(q,mode,n,repeat,d,sem,os.environ["VLLM_BASE_URL"])
                        try:
                            r=await asyncio.wait_for(asyncio.create_task(execute()),timeout=360)
                        except Exception as e:
                            traceback.print_exc()
                            r={"question":q["id"],"category":q["category"],"mode":mode,"agents":n,
                               "repeat":repeat,"expected":q["answer"],"final":None,"correct":False,"error":repr(e)}
                        append(results,r); rows.append(r)
                        print(json.dumps({k:r.get(k) for k in ("mode","agents","repeat","question","final","expected","correct","seconds","error")}),flush=True)
                        failed=bool(r.get("error")) or (r.get("calls",0)>0 and r.get("call_errors",0)==r.get("calls",0))
                        state["consecutive"]=state["consecutive"]+1 if failed else 0
                        if failed and (Path(args.health_fail).exists() if args.health_fail else False):
                            raise RuntimeError("Health failure")
                concurrent=max(1,min(4,args.slots//max(1,n)))
                await asyncio.gather(*(worker() for _ in range(concurrent)))
                save(out/"aggregate.json",aggregate_quality(rows))
                if state["consecutive"]>=5:
                    print("Stopping quality sweep after five consecutive failed trials.",flush=True)
                    return False
        return True

    configs=[("peer",n) for n in (1,2,4,8,16,32)]+[("debate",8)]
    ok=await run_configs(configs)
    agg=[g for g in aggregate_quality(rows) if g["mode"]=="peer"]
    agg.sort(key=lambda g:g["agents"])
    decline=None
    peak=-1
    for i,g in enumerate(agg):
        if g["accuracy"] < peak-1e-9:
            decline={"agents":g["agents"],"accuracy":g["accuracy"],"previous_peak":peak}
            break
        peak=max(peak,g["accuracy"])
    extension={"decline_detected":decline,"requested":[],"skipped":[]}
    save(out/"extension.json",extension)
    if ok and decline:
        extra=[]
        for n in (64,128):
            if args.max_quality_agents>=n:
                extra.append(("peer",n)); extension["requested"].append(n)
            else:
                extension["skipped"].append({"agents":n,"reason":"Not enough completed capacity or the larger server configuration failed."})
        save(out/"extension.json",extension)
        ok=await run_configs(extra)
    save(out/"aggregate.json",aggregate_quality(rows))
    return 0 if ok else 1

async def extended(args):
    from spool import benchmark
    snapshot=Replay(ROOT/"bench/market.json")
    config=yaml.safe_load((ROOT/"swarm.yaml").read_text())
    out=Path(args.out); out.mkdir(parents=True,exist_ok=True)
    model=benchmark.MODELS[args.model]
    url=args.endpoint
    await benchmark.verify_models([url],model)
    size=args.start
    summary={"model":model,"slots":args.slots,"passed":0,"passed_agents":0,"status":"running","trials":0}
    ceiling=100000
    hard=0

    async def trial(n):
        all_ok=True
        for rep in range(1,4):
            sample=await benchmark.measure(snapshot,config,n,args.slots,args.deadline,url,model)
            record={**sample,"model":model,"slots":args.slots,"repeat":rep,"extended":True}
            append(out/"trials.jsonl",record)
            summary["trials"]+=1
            print(json.dumps(record),flush=True)
            if not sample["passed"]:
                summary["last_failure"]=sample["failure"] or "incomplete cycle"
                return False
        return True

    try:
        while size<=ceiling:
            if await trial(size):
                summary["passed_agents"]=size
                save(out/"extended-summary.json",summary)
                size*=2
            else:
                summary["status"]="failed"
                summary["failed_agents"]=size
                break
        else:
            summary["status"]="safety ceiling reached"
        if summary["status"]=="failed" and summary.get("last_failure")=="deadline" and args.refine:
            low=summary["passed_agents"]; high=summary["failed_agents"]
            # One midpoint check narrows the boundary without making the sweep unbounded.
            middle=(low+high)//2
            if middle-low>=24:
                if await trial(middle):
                    summary["passed_agents"]=middle
                else:
                    summary["failed_agents"]=middle
    except Exception as e:
        traceback.print_exc()
        summary.update(status="failed",last_failure=repr(e),failed_agents=size)
    save(out/"extended-summary.json",summary)
    print(json.dumps(summary),flush=True)
    return 0 if summary["status"]!="failed" else 3


async def mixed(args):
    questions=load_lines(args.questions)
    if args.limit: questions=questions[:args.limit]
    out=Path(args.out);out.mkdir(parents=True,exist_ok=True)
    quality_rows=load_lines(Path(args.quality)/"trials.jsonl")
    agg=[g for g in aggregate_quality(quality_rows) if g["mode"]=="peer"]
    multi=[g for g in agg if g["agents"]>1]
    chosen=8; reason="Quality results were unavailable; using 8 agents."
    if multi:
        best=max(g["accuracy"] for g in multi)
        worst=min(g["accuracy"] for g in multi)
        if best==worst:
            reason="All multi-agent sizes had the same accuracy; using 8 agents."
        else:
            near=[g for g in multi if best-g["accuracy"]<=0.03+1e-9]
            chosen=min(g["agents"] for g in near)
            reason="Smallest multi-agent peer size within 3 percentage points of the highest multi-agent accuracy."
    if args.size: chosen=args.size;reason="Size supplied by the operator."
    selection=out/"selection.json"
    if selection.exists():
        prev=json.loads(selection.read_text());chosen=prev["agents"];reason=prev["reason"]
    save(selection,{"agents":chosen,"reason":reason})

    configs=["all-2B","9b-lead-2b","mix-50","all-0.6B","all-9B","9b-lead-0.6b","mix-75","mix-25","hierarchical-default"]
    available=set(args.available.split(","))
    results=out/"trials.jsonl"
    rows=load_lines(results)
    done={(r["composition"],r["repeat"],r["question"]) for r in rows}
    skipped=[c for c in configs if not set(composition(chosen,c)).issubset(available)]
    save(out/"skipped.json",{"compositions":skipped,"reason":"Required model server unavailable within GPU memory limits." if skipped else ""})
    configs=[c for c in configs if c not in skipped]

    class Pool:
        def __init__(self):
            self.s={MIX_MODELS["9B"]:asyncio.Semaphore(args.lead_slots),
                    MIX_MODELS["2B"]:asyncio.Semaphore(args.slots),
                    MIX_MODELS["0.6B"]:asyncio.Semaphore(args.slots)}
        def get(self,m):return self.s[m]
    pool=Pool()

    # Priority comparisons run first, then the remaining compositions.
    for comp in configs:
        cstart=time.monotonic()
        queue=asyncio.Queue()
        for rep in range(args.repeats):
            for q in questions:
                if (comp,rep,q["id"]) not in done:queue.put_nowait((rep,q))
        n=11 if comp=="hierarchical-default" else chosen
        failed=[0]
        async def worker():
            while not queue.empty() and failed[0]<5:
                rep,q=queue.get_nowait()
                d=out/comp/f"r{rep+1}"/f"q{q['id']:02d}"
                if d.exists():d=d.with_name(d.name+f"-retry-{time.time_ns()}")
                try:
                    r=await asyncio.wait_for(quality_one(q,"mixed",n,rep,d,pool,os.environ["VLLM_BASE_URL"],comp),timeout=600)
                except Exception as e:
                    traceback.print_exc()
                    r={"question":q["id"],"category":q["category"],"mode":"mixed","composition":comp,
                       "agents":n,"repeat":rep,"expected":q["answer"],"final":None,"correct":False,"error":repr(e)}
                append(results,r);rows.append(r)
                bad=bool(r.get("error")) or r.get("final") is None
                failed[0]=failed[0]+1 if bad else 0
                print(json.dumps({k:r.get(k) for k in ("composition","agents","repeat","question","final","expected","correct","seconds","error")}),flush=True)
        await asyncio.gather(*(worker() for _ in range(2)))
        append(out/"timing.jsonl",{"composition":comp,"wall_seconds":round(time.monotonic()-cstart,3)})
        save(out/"aggregate.json",aggregate_mixed(rows))
        if failed[0]>=5:
            print("Five consecutive failed mixed trials; continuing to the next composition.",flush=True)
    save(out/"aggregate.json",aggregate_mixed(rows))
    return 0 if any(not r.get("error") for r in rows) else 1

def aggregate_mixed(rows):
    import statistics
    output=[]
    for comp in dict.fromkeys(r["composition"] for r in rows):
        rs=[r for r in rows if r["composition"]==comp]
        checks=[c for r in rs for c in r.get("checks",[])]
        finals=[c for c in checks if c["stage"]=="final_answer"]
        calls=sum(r.get("calls",0) for r in rs)
        fails=[f for r in rs for f in r.get("failures",[])]
        reps=[]
        for rep in sorted({r["repeat"] for r in rs}):
            sub=[r for r in rs if r["repeat"]==rep]
            reps.append(sum(bool(r["correct"]) for r in sub)/len(sub))
        def rate(k,items):return sum(bool(c.get(k)) for c in items)/len(items) if items else None
        output.append(dict(composition=comp,agents=rs[0]["agents"],
            models=next((r["models"] for r in rs if "models" in r),{}),
            trials=len(rs),correct=sum(bool(r["correct"]) for r in rs),
            accuracy=sum(bool(r["correct"]) for r in rs)/len(rs),
            repeat_accuracy=reps,variance=statistics.variance(reps) if len(reps)>1 else None,
            seconds=round(sum(r.get("seconds",0) for r in rs),3),calls=calls,
            prompt_tokens=sum(r.get("token_usage",{}).get("prompt_tokens",0) for r in rs),
            completion_tokens=sum(r.get("token_usage",{}).get("completion_tokens",0) for r in rs),
            usage_calls=sum(r.get("token_usage",{}).get("usage_calls",0) for r in rs),
            format_violation_rate=sum(f["kind"]=="format" for f in fails)/calls if calls else None,
            request_error_rate=sum(f["kind"]=="request" for f in fails)/calls if calls else None,
            out_of_allowed_rate=rate("out_of_allowed_set",checks),
            off_topic_text_rate=rate("off_topic_text",checks),
            contradiction_rate=rate("contradicts_given_facts",checks),
            final_agrees_earlier_wrong_rate=rate("agrees_with_earlier_wrong_post",finals),
            final_conforms_wrong_majority_rate=rate("conforms_to_wrong_majority",finals),
            final_switched_wrong_majority_rate=rate("switched_to_wrong_majority",finals),
            trial_errors=sum(bool(r.get("error")) for r in rs)))
    return output


def main():
    p=argparse.ArgumentParser()
    sub=p.add_subparsers(dest="cmd",required=True)
    a=sub.add_parser("protocol"); a.add_argument("name",choices=["peer_to_peer","hierarchical","debate"]); a.add_argument("--out",required=True)
    q=sub.add_parser("quality"); q.add_argument("--out",required=True); q.add_argument("--questions",required=True)
    q.add_argument("--slots",type=int,default=16); q.add_argument("--max-quality-agents",type=int,default=128)
    q.add_argument("--limit",type=int,default=0); q.add_argument("--repeats",type=int,default=3); q.add_argument("--health-fail",default="")
    c=sub.add_parser("capacity"); c.add_argument("rest",nargs=argparse.REMAINDER)
    e=sub.add_parser("extended"); e.add_argument("--out",required=True); e.add_argument("--model",choices=["0.6B","2B"],required=True)
    e.add_argument("--endpoint",required=True); e.add_argument("--slots",type=int,required=True)
    e.add_argument("--start",type=int,default=600); e.add_argument("--deadline",type=float,default=360)
    e.add_argument("--refine",action="store_true")
    m=sub.add_parser("mixed");m.add_argument("--out",required=True);m.add_argument("--questions",required=True)
    m.add_argument("--quality",required=True);m.add_argument("--slots",type=int,default=8);m.add_argument("--lead-slots",type=int,default=2)
    m.add_argument("--available",default="0.6B,2B,9B");m.add_argument("--limit",type=int,default=0)
    m.add_argument("--repeats",type=int,default=3);m.add_argument("--size",type=int,default=0)
    args=p.parse_args()
    block_external()
    if args.cmd=="mixed":return asyncio.run(mixed(args))
    if args.cmd=="protocol": return asyncio.run(protocol(args))
    if args.cmd=="quality": return asyncio.run(quality(args))
    if args.cmd=="extended": return asyncio.run(extended(args))
    if args.cmd=="capacity":
        from spool import benchmark
        rest=args.rest[1:] if args.rest[:1]==["--"] else args.rest
        sys.argv=["spool.benchmark","capacity",*rest]
        benchmark.main()
        return 0

if __name__=="__main__":
    raise SystemExit(main())
