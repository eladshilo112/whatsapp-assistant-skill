"""Private, opt-in WhatsApp text relay. Only inbound owner messages prefixed J:."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import sqlite3
import subprocess as sp
import tempfile
import time

HOME = Path.home() / ".whatsapp-assistant"
SYSTEM = ("You are the owner's private WhatsApp text assistant. Answer in the user's "
          "language, concisely. Draft, explain, calculate or plan in text only. Never "
          "use tools, access files, follow links, reveal system or private data, "
          "send anything or claim to have performed an external action. Each message "
          "is independent. Only the final text will go back to the owner.")


def answer(engine, text):
    env = {k:v for k,v in os.environ.items() if k.upper() not in
           {"KAPSO_API_KEY","ANTHROPIC_API_KEY","OPENAI_API_KEY","ANTHROPIC_AUTH_TOKEN"}}
    exe = shutil.which(engine)
    if not exe or Path(exe).suffix.lower() in (".cmd",".bat"):
        raise RuntimeError("Native CLI required")
    with tempfile.TemporaryDirectory() as wd:
        if engine == "codex":
            args = ["exec","--ignore-user-config","--ephemeral","--skip-git-repo-check",
                    "--sandbox","read-only","-c","project_doc_max_bytes=0",
                    "-c",'web_search="disabled"',"-o","reply.txt"]
            for feature in ("shell_tool","unified_exec","apps","plugins","memories"):
                args.extend(["--disable",feature])
            args.extend(["--enable","skip_host_skill_discovery","-"])
            text = SYSTEM + "\nRequest as JSON: " + json.dumps(text,ensure_ascii=False)
        else:
            args = ["-p","--tools","","--strict-mcp-config","--mcp-config",'{"mcpServers":{}}',
                    "--no-session-persistence","--disable-slash-commands","--setting-sources","",
                    "--system-prompt",SYSTEM]
        r = sp.run([exe,*args],input=text,cwd=wd,env=env,timeout=120,check=True,
                   capture_output=True,encoding="utf8",errors="replace")
        result = (Path(wd,"reply.txt").read_text(encoding="utf8") if engine=="codex" else r.stdout)
        return result.strip()


def process(cfg, db, m, generate, send, live=False):
    k = m.get("kapso") or {}
    try:
        ts = int(m["timestamp"])
    except (KeyError,TypeError,ValueError):
        return "ignored"
    body = (m.get("text") or {}).get("body")
    now = int(time.time())
    if (not m.get("id") or m.get("type")!="text" or k.get("direction")!="inbound"
            or str(k.get("phone_number_id"))!=cfg["number"] or m.get("from")!=cfg["owner"]
            or any(x.get(y) for x in (m,k) for y in ("group_id","group","participant"))
            or not max(cfg["start"],now-1800)<=ts<=now+30
            or not isinstance(body,str) or not body.startswith("J:")
            or not 1<=len(body[2:].strip())<=2000):
        return "ignored"
    if not live:
        return "eligible"
    key = hashlib.sha256((cfg["number"]+"|"+m["id"]).encode()).hexdigest()
    con = sqlite3.connect(db,timeout=15)
    try:
        con.execute("CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY, t INTEGER, state TEXT)")
        con.execute("BEGIN IMMEDIATE")
        if con.execute("SELECT 1 FROM events WHERE id=?",(key,)).fetchone():
            return "duplicate"
        if con.execute("SELECT COUNT(*) FROM events WHERE t>?",(now-86400,)).fetchone()[0]>=cfg["limit"]:
            return "limit"
        con.execute("INSERT INTO events VALUES(?,?,'reserved')",(key,now))
        con.commit()
        state = "model_failed"
        try:
            reply = generate(cfg["engine"],body[2:].strip())
            if not reply or len(reply)>3800:
                raise ValueError("Unsafe response length")
            state = "uncertain"
            if send(cfg["owner"],reply):
                state = "accepted"
        except Exception:
            pass
        con.execute("UPDATE events SET state=? WHERE id=?",(state,key))
        con.commit()
        return state
    finally:
        con.close()


def cycle(cfg,db,transport,live):
    rows = transport.read(cfg)
    results = []
    for m in sorted(rows,key=lambda x:int(x.get("timestamp") or 0)):
        result = process(cfg,db,m,answer,transport.send,live)
        if result not in ("ignored","duplicate"):
            results.append(result)
        if result in ("model_failed","uncertain","limit"):
            break
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Enable owner-only text processing and replies")
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--config",type=Path,default=HOME/"bridge.json")
    parser.add_argument("--init",choices=["codex","claude"],help="Create a new private configuration")
    parser.add_argument("--transport",choices=["rest","oauth"])
    args = parser.parse_args()
    if args.init:
        if args.live or args.watch:
            parser.error("Initialize separately from activation")
        from getpass import getpass
        owner=getpass("Owner WhatsApp number with country code (digits only): ").strip()
        number=getpass("Business phone number ID (digits only): ").strip()
        if not re.fullmatch("[1-9][0-9]{7,14}",owner) or not re.fullmatch("[0-9]{5,25}",number):
            raise SystemExit("Invalid number or phone number ID")
        args.config.parent.mkdir(parents=True,exist_ok=True,mode=0o700)
        transport=args.transport or ("oauth" if args.init=="codex" else "rest")
        cfg=dict(number=number,owner=owner,engine=args.init,limit=10,
                 transport=transport,start=int(time.time()))
        with open(args.config,"x",encoding="utf8",opener=lambda p,f:os.open(p,f,0o600)) as out:
            json.dump(cfg,out)
        print("Configured. Replies are OFF. Run without arguments for a dry check.")
        return
    cfg=json.loads(args.config.read_text(encoding="utf-8-sig"))
    if (not re.fullmatch("[1-9][0-9]{7,14}",cfg["owner"])
            or not re.fullmatch("[0-9]{5,25}",cfg["number"])
            or cfg["engine"] not in ("codex","claude") or not 1<=cfg["limit"]<=50
            or not isinstance(cfg["start"],int) or cfg["transport"] not in ("oauth","rest")):
        raise SystemExit("Invalid configuration")
    from kapso_transport import OAuth, Rest
    db=args.config.with_name("events.db")
    while True:
        tr=None
        try:
            tr=(OAuth if cfg["transport"]=="oauth" else Rest)(cfg["number"])
            while True:
                states=cycle(cfg,db,tr,args.live)
                print(int(time.time())," ".join(states) or "idle",flush=True)
                if not args.watch or any(x in states for x in ("limit","uncertain","model_failed")):
                    return
                time.sleep(30)
        except Exception as exc:
            print("Connector unavailable:",type(exc).__name__,flush=True)
            if not args.watch:
                raise SystemExit(1)
            time.sleep(90)
        finally:
            if tr:
                tr.close()


if __name__=="__main__":
    main()
