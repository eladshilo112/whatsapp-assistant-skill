"""Interactive local setup. No sends or provider prompts during pairing."""
from contextlib import closing
from getpass import getpass
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess as sp
import sys
import time

ENDPOINT = "https://api.kapso.ai/mcp"
HOME = Path.home() / ".whatsapp-assistant"


def validate(cfg):
    if not isinstance(cfg, dict) or not (
        isinstance(cfg.get("owner"), str) and re.fullmatch("[1-9][0-9]{7,14}", cfg["owner"])
        and isinstance(cfg.get("number"), str) and re.fullmatch("[0-9]{5,25}", cfg["number"])
        and cfg.get("engine") in ("claude", "codex")
        and cfg.get("transport") in ("oauth", "rest")
        and type(cfg.get("start")) is int and 0 < cfg["start"] <= time.time()+30
        and type(cfg.get("limit")) is int and 1 <= cfg["limit"] <= 50
    ):
        raise ValueError("Invalid private configuration")
    return cfg


def load(path):
    if path.is_symlink():
        raise ValueError("Linked configuration")
    return validate(json.loads(path.read_text(encoding="utf-8-sig")))


def save(path, cfg):
    if path.exists() or path.is_symlink():
        raise FileExistsError()
    validate(cfg)
    path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with open(path, "x", encoding="utf8", opener=lambda p,f: os.open(p,f,0o600)) as f:
        json.dump(cfg, f)


def numbers(tr):
    rows = []
    for page in range(1, 101):
        result = tr.call("list_whatsapp_numbers", {} if page == 1 else {"page": page})
        meta = result["meta"]
        if meta.get("truncated") or meta.get("page") != page:
            raise ValueError("Incomplete number list")
        rows.extend(result["data"])
        if page >= meta["total_pages"]:
            if len(rows) != meta.get("total_count",len(rows)):
                raise ValueError("Incomplete number list")
            break
    else:
        raise ValueError("Too many pages")
    ready = [r for r in rows if r.get("kind") == "production"
             and r.get("status") == "CONNECTED" and r.get("inbound_processing_enabled") is True
             and re.fullmatch("[0-9]{5,25}", str(r.get("phone_number_id","")))]
    if len({r["phone_number_id"] for r in ready}) != len(ready):
        raise ValueError("Ambiguous numbers")
    return ready


def proof(m, cfg, text):
    from bridge import direct
    return direct(cfg,m) and m["text"]["body"] == text and int(m["timestamp"]) >= time.time()-300


def confirm(prompt):
    return input(prompt+" [yes/N] ").strip().lower() == "yes"


def cli(client):
    exe = shutil.which(client)
    if not exe or Path(exe).suffix.lower() in (".bat",".cmd"):
        raise SystemExit(f"Install the official native {client} CLI and reopen your terminal.")
    return exe


def logged_in(client):
    args = ["login","status"] if client == "codex" else ["auth","status"]
    result = sp.run([cli(client),*args],capture_output=True,timeout=20)
    return result.returncode == 0 and (client=="codex" or json.loads(result.stdout).get("loggedIn") is True)


def prepare_oauth():
    exe=cli("codex")
    listing=sp.run([exe,"mcp","list","--json"],capture_output=True,timeout=45,check=True)
    servers=[x for x in json.loads(listing.stdout) if x.get("name")=="kapso"]
    if servers:
        if len(servers)!=1 or servers[0].get("transport",{}).get("url")!=ENDPOINT or not servers[0].get("enabled"):
            raise SystemExit("Inspect the conflicting kapso entry. It was not changed.")
        if servers[0].get("auth_status") in ("o_auth","oauth","oAuth"):
            return
    else:
        if not confirm("להוסיף את חיבור Kapso הרשמי ל־Codex?"):
            raise SystemExit("Cancelled before changing MCP.")
        sp.run([exe,"mcp","add","kapso","--url",ENDPOINT],check=True)
    if confirm("לפתוח בדפדפן את ההזדהות לפרויקט Kapso?"):
        sp.run([exe,"mcp","login","kapso"],check=True)


def inspect(cfg):
    from kapso_transport import OAuth, Rest
    with closing((OAuth if cfg["transport"]=="oauth" else Rest)(cfg["number"])) as tr:
        if cfg["transport"]=="oauth" and not any(str(n["phone_number_id"])==cfg["number"] for n in numbers(tr)):
            raise SystemExit("Number not connected or inbound disabled. Check Kapso > Phone Numbers.")
        tr.read(cfg)
        print("Inbox read OK. Outgoing delivery not tested.")
        if cfg["transport"]=="oauth":
            if "send_whatsapp_message" not in tr.tools:
                raise SystemExit("Read access only. Check send scope with the owner.")
            print("Send tool listed. This is not proof of delivery.")


def pair(client, route, path):
    from kapso_transport import OAuth, Rest
    if path.exists() or path.is_symlink():
        raise FileExistsError()
    with closing(OAuth(None) if route=="oauth" else Rest(input("Kapso Phone Number ID: ").strip())) as tr:
        if route=="oauth":
            options=numbers(tr)
            if not options:
                raise SystemExit("Kapso > Phone Numbers > + Number. Check price and Meta verification, enable Inbox and resume.")
            for i,n in enumerate(options,1):
                digits=re.sub("[^0-9]","",str(n.get("display_phone_number","")))
                print(i,"WhatsApp …"+digits[-4:],"ID …"+str(n["phone_number_id"])[-4:])
            index=int(input("בחרו את מספר השורה של המספר העסקי שלכם: "))
            if not 1<=index<=len(options):
                raise ValueError("Invalid choice")
            tr.number=str(options[index-1]["phone_number_id"])
        owner=getpass("מספר אישי עם קידומת מדינה, ספרות בלבד: ").strip()
        cfg=validate(dict(owner=owner,number=tr.number,start=int(time.time()),
                          limit=10,engine=client,transport=route))
        if route=="oauth":
            displayed=re.sub("[^0-9]","",str(options[index-1].get("display_phone_number","")))
            if displayed==owner:
                raise SystemExit("Use a separate personal sender.")
        token="PAIR "+secrets.token_hex(6).upper()
        print("שלחו מהטלפון האישי למספר העסקי בהודעה פרטית את הטקסט הבא בלבד")
        print(token,flush=True)
        input("אחרי השליחה לחצו Enter. אין להדביק כאן קוד כניסה. ")
        for i in range(12):
            if time.time()-cfg["start"]>300:
                break
            if any(proof(m,cfg,token) for m in tr.read(cfg)):
                cfg["start"]=int(time.time())+1
                save(path,cfg)
                print("הצימוד אומת ונשמר. המענה עדיין כבוי.")
                return
            if i<11:
                time.sleep(5)
        raise SystemExit("Pairing not verified. Check project, owner number, Inbox and time. No settings saved.")


def wizard(client, path, doctor=False, route=None):
    if not doctor and not sys.stdin.isatty():
        raise SystemExit("Open this command in a private interactive terminal. Never paste secrets in chat.")
    cfg=load(path) if path.exists() or path.is_symlink() else None
    if cfg and (cfg["engine"]!=client or route and cfg["transport"]!=route):
        raise SystemExit("Existing engine or transport differs. Use the original client or another private config.")
    route=cfg["transport"] if cfg else route or ("oauth" if client=="codex" else "rest")
    if not logged_in(client):
        if doctor or not confirm("לפתוח את ההתחברות הרשמית לכלי שבחרתם?"):
            raise SystemExit("Sign in to "+client+" and resume.")
        sp.run([cli(client),*(["login"] if client=="codex" else ["auth","login"])],check=True)
        if not logged_in(client):
            raise SystemExit("Login not verified.")
    if doctor and not cfg:
        raise SystemExit("CLI ready. Missing configuration. Run --connect in a private terminal.")
    scope = ("במסלול REST נקראות הודעות נכנסות מכל השולחים במספר העסקי עד 30 דקות אחורה, גם בזמן הפעלה שוטפת. הסינון מקומי. לאשר?"
             if route=="rest" else "לקרוא את המספרים המחוברים ואת ההודעות האחרונות בשיחה האישית ב־Kapso?")
    if (not doctor or route=="rest") and not confirm(scope):
        raise SystemExit("Stopped before access.")
    if route=="oauth" and not doctor:
        prepare_oauth()
    if route=="rest" and not os.environ.get("KAPSO_API_KEY"):
        if doctor:
            raise SystemExit("KAPSO_API_KEY missing from the process environment.")
        os.environ["KAPSO_API_KEY"]=getpass("Kapso key for this process only: ").strip()
        if not os.environ["KAPSO_API_KEY"]:
            raise SystemExit("Missing key.")
    if cfg:
        print("Existing configuration: owner …"+cfg["owner"][-4:]+" business ID …"+cfg["number"][-4:])
        inspect(cfg)
    else:
        pair(client,route,path)
    if doctor:
        return
    started=int(time.time())
    marker="TEST-"+secrets.token_hex(4).upper()
    challenge=f"J: {marker} 21 x 4?"
    print("שלחו מהטלפון האישי בדיוק את שורת הבדיקה הבאה. היא תקפה לחמש דקות.")
    print(challenge,flush=True)
    if not confirm("לבדוק קליטה כעת ללא שליחה?"):
        return
    from kapso_transport import OAuth, Rest
    cfg=load(path)
    from bridge import exclusive
    db=path.with_name("events.db")
    with exclusive(db), closing((OAuth if route=="oauth" else Rest)(cfg["number"])) as tr:
        from bridge import process, answer
        test_cfg={**cfg,"start":max(started,cfg["start"])}
        pending=[]
        for attempt in range(6):
            rows=tr.read(test_cfg)
            pending=[m for m in rows if proof(m,test_cfg,challenge)
                     and process(test_cfg,db,m,None,None,False)=="eligible"]
            if pending or time.time()-started>300:
                break
            if attempt<5:
                time.sleep(3)
        if len(pending)!=1:
            print("Eligible:",len(pending),"Expected one. No reply sent.")
            return
        if route=="oauth" and "send_whatsapp_message" not in tr.tools:
            raise SystemExit("Read-only connection. Check Kapso permissions.")
        if not confirm(f"להעביר רק את התרגיל 21 x 4 מהבדיקה {marker} ל־{client} ולשלוח תשובה אחת למספר האישי שמסתיים ב־{cfg['owner'][-4:]}?"):
            return
        if not proof(pending[0],test_cfg,challenge):
            raise SystemExit("Test expired. No reply sent.")
        state=process(test_cfg,db,pending[0],lambda engine,_: answer(engine,"21 x 4?"),tr.send,True)
        print(state)
        if state!="accepted" or not confirm("בדקו בטלפון. האם התשובה הגיעה?"):
            return
    if confirm(f"לאשר מענה שוטף לבקשות J: שלכם בלבד, עד {cfg['limit']} ביממה? Ctrl+C לעצירה"):
        sp.run([sys.executable,"-B",str(Path(__file__).with_name("bridge.py")),
                "--config",str(path.resolve()),"--live","--watch","--since",str(int(time.time())+1)],check=True)


def run(*args):
    try:
        wizard(*args)
    except KeyboardInterrupt:
        print("Stopped.")
    except Exception as exc:
        raise SystemExit(f"{type(exc).__name__}: check CLI sign-in, Kapso project, permissions and network. Run --doctor. No automatic resend.") from None
