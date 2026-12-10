"""Private, opt-in WhatsApp text relay. Only inbound owner messages prefixed J:."""
import argparse
from contextlib import contextmanager, nullcontext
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


def direct(cfg,m):
    if not isinstance(m,dict) or not isinstance(m.get("kapso"),dict) or not isinstance(m.get("text"),dict):
        return False
    k=m["kapso"]
    try:
        ts=int(m["timestamp"])
    except (KeyError,TypeError,ValueError,OverflowError):
        return False
    now=int(time.time())
    return bool(isinstance(m.get("id"),str) and m["id"] and m.get("type")=="text"
                and k.get("direction")=="inbound" and str(k.get("phone_number_id"))==cfg["number"]
                and m.get("from")==cfg["owner"] and isinstance(m["text"].get("body"),str)
                and not any(x.get(y) for x in (m,k) for y in ("group_id","group","participant","is_group"))
                and max(cfg["start"],now-1800)<=ts<=now+30)


def process(cfg, db, m, generate, send, live=False):
    if not direct(cfg,m):
        return "ignored"
    body=m["text"]["body"]
    if not body.startswith("J:") or not 1<=len(body[2:].strip())<=2000:
        return "ignored"
    key = hashlib.sha256((cfg["number"]+"|"+m["id"]).encode()).hexdigest()
    now = int(time.time())
    if not live:
        if not Path(db).exists():
            return "eligible"
        con=sqlite3.connect(Path(db).resolve().as_uri()+"?mode=ro",uri=True)
        try:
            if con.execute("SELECT 1 FROM events WHERE id=?",(key,)).fetchone():
                return "duplicate"
            if con.execute("SELECT COUNT(*) FROM events WHERE t>?",(now-86400,)).fetchone()[0]>=cfg["limit"]:
                return "limit"
            return "eligible"
        finally:
            con.close()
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
    for m in sorted((r for r in rows if direct(cfg,r)),key=lambda x:int(x.get("timestamp") or 0)):
        if m["text"]["body"].startswith("J: TEST-"):
            continue
        result = process(cfg,db,m,answer,transport.send,live)
        if result not in ("ignored","duplicate"):
            results.append(result)
        if result in ("model_failed","uncertain","limit"):
            break
    return results


@contextmanager
def exclusive(db):
    # SQLite holds the lock only while this process lives, including on Windows.
    lock=sqlite3.connect(Path(db).with_name("watcher.lock"),timeout=0)
    try:
        try:
            lock.execute("BEGIN EXCLUSIVE")
        except sqlite3.OperationalError:
            raise SystemExit("Watcher active or state directory unavailable. Check before starting another copy.") from None
        yield
    finally:
        lock.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live",action="store_true",help="Enable owner-only text processing and replies")
    parser.add_argument("--watch",action="store_true")
    parser.add_argument("--config",type=Path,default=HOME/"bridge.json")
    parser.add_argument("--init",choices=["codex","claude"],help="Create a new private configuration")
    parser.add_argument("--transport",choices=["rest","oauth"])
    parser.add_argument("--since",type=int,help="Only narrow the start time for this run")
    args = parser.parse_args()
    if args.init:
        if args.live or args.watch:
            parser.error("Initialize separately from activation")
        from connect import run
        run(args.init,args.config,False,args.transport)
        return
    from connect import load
    cfg=load(args.config)
    if args.since is not None:
        cfg["start"]=max(cfg["start"],args.since)
    db=args.config.with_name("events.db")
    with exclusive(db) if args.live else nullcontext():
        watch(args,cfg,db)


def watch(args,cfg,db):
    from kapso_transport import OAuth, Rest
    while True:
        tr=None
        try:
            tr=(OAuth if cfg["transport"]=="oauth" else Rest)(cfg["number"])
            while True:
                states=cycle(cfg,db,tr,args.live)
                print(int(time.time())," ".join(states) or "idle",flush=True)
                if not args.watch:
                    return
                time.sleep(300 if "limit" in states else 30)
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
