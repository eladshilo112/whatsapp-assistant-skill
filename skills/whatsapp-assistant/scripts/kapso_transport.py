"""Official Kapso OAuth via Codex app-server or direct Kapso proxy."""
from datetime import datetime, timezone
import json
import os
import queue
import shutil
import subprocess
import threading
import time
from urllib.parse import urlencode
from urllib.request import build_opener, HTTPRedirectHandler, Request


class Transport:
    def read(self,cfg):
        since = datetime.fromtimestamp(max(cfg["start"],int(time.time())-1800),
                                       timezone.utc).isoformat()
        args = {"since":since,"direction":"inbound","limit":100}
        rows,seen = [],set()
        for _ in range(20):
            page=self.page(dict(args),cfg["owner"])
            if not isinstance(page.get("data"),list):
                raise ValueError("Unexpected history response")
            rows.extend(page["data"])
            paging=page.get("paging") or {}
            if not paging.get("next"):
                return rows
            cursor=paging["cursors"]["after"]
            if not cursor or cursor in seen:
                raise ValueError("Repeated page")
            seen.add(cursor)
            args["after"]=cursor
        raise ValueError("Too many pages")

    def close(self):
        pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


class Rest(Transport):
    def __init__(self,number):
        self.number=number
        self.url="https://api.kapso.ai/meta/whatsapp/v23.0/"+number+"/messages"
        self.opener=build_opener(NoRedirect)

    def request(self,query="",body=None):
        data=json.dumps(body).encode() if body else None
        req=Request(self.url+query,data=data,headers={"X-API-Key":os.environ["KAPSO_API_KEY"],
                                                       "Content-Type":"application/json"})
        with self.opener.open(req,timeout=25) as response:
            return json.load(response)

    def page(self,args,owner):
        args["fields"]="kapso(direction)"
        page=self.request("?"+urlencode(args))
        for row in page["data"]:
            row.setdefault("kapso",{}).setdefault("phone_number_id",self.number)
        return page

    def send(self,owner,body):
        res=self.request(body={"messaging_product":"whatsapp","recipient_type":"individual",
                               "to":owner,"type":"text","text":{"body":body,"preview_url":False}})
        return res["messages"][0]["id"]


class OAuth(Transport):
    def __init__(self,number):
        self.number=number
        check = subprocess.run([shutil.which("codex"),"mcp","get","kapso","--json"],
                               check=True,capture_output=True,timeout=15)
        config = json.loads(check.stdout)
        if not config.get("enabled") or config["transport"]["url"]!="https://api.kapso.ai/mcp":
            raise RuntimeError("Unexpected MCP endpoint")
        self.proc=subprocess.Popen([shutil.which("codex"),"app-server"],stdin=subprocess.PIPE,
                                   stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,
                                   text=True,encoding="utf8")
        self.seq=0
        self.lines=queue.Queue()
        threading.Thread(target=self.pump,daemon=True).start()
        try:
            self.rpc("initialize",{"clientInfo":{"name":"wa_bridge","version":"1.0.0"},
                                  "capabilities":{"experimentalApi":True}})
            self.write({"method":"initialized","params":{}})
            self.tid=self.rpc("thread/start",{"ephemeral":True,"cwd":os.getcwd(),
                                               "sandbox":"read-only","approvalPolicy":"never"})["thread"]["id"]
            status=self.rpc("mcpServerStatus/list",{"threadId":self.tid,"limit":100,
                                                     "detail":"toolsAndAuthOnly"})
            entry=next(x for x in status["data"] if x["name"]=="kapso")
            if entry["authStatus"]!="oAuth" or "list_whatsapp_messages" not in entry["tools"]:
                raise RuntimeError("Expected authorized Kapso connection")
        except BaseException:
            self.close()
            raise

    def pump(self):
        for line in self.proc.stdout:
            self.lines.put(line)
        self.lines.put(None)

    def write(self,data):
        self.proc.stdin.write(json.dumps(data)+"\n")
        self.proc.stdin.flush()

    def rpc(self,method,params):
        self.seq+=1
        self.write({"id":self.seq,"method":method,"params":params})
        deadline=time.monotonic()+65
        while True:
            line=self.lines.get(timeout=max(0,deadline-time.monotonic()))
            if line is None:
                raise EOFError()
            r=json.loads(line)
            if "method" in r:
                if "id" in r:
                    self.write({"id":r["id"],"error":{"code":-32601,"message":"Approval unavailable"}})
                continue
            if r.get("id")==self.seq:
                if "error" in r:
                    raise RuntimeError("RPC failed")
                return r["result"]

    def call(self,name,args):
        result=self.rpc("mcpServer/tool/call",{"server":"kapso","threadId":self.tid,
                                              "tool":name,"arguments":{"phone_number_id":self.number,**args}})
        if result.get("isError"):
            raise RuntimeError("Kapso tool failed")
        return json.loads(result["content"][0]["text"])

    def page(self,args,owner):
        return self.call("list_whatsapp_messages",dict(args,conversation_phone_number=owner))

    def send(self,owner,body):
        started=int(time.time())
        try:
            res=self.call("send_whatsapp_message",{"to":owner,"text":body})
            if res.get("messages") and res["messages"][0].get("id"):
                return res["messages"][0]["id"]
        except Exception:
            pass
        # A write may have succeeded even if the connector response was lost.
        # Read back only. Never issue a second send.
        for delay in (0,3,8):
            if delay:
                time.sleep(delay)
            page=self.call("list_whatsapp_messages",{"conversation_phone_number":owner,
                           "direction":"outbound","limit":25})
            matches=[m for m in page["data"] if m.get("to")==owner
                     and str(m["kapso"].get("phone_number_id"))==self.number
                     and m["kapso"].get("direction")=="outbound"
                     and m["kapso"].get("status") in ("sent","delivered","read")
                     and m.get("type")=="text" and (m.get("text") or {}).get("body")==body
                     and started<=int(m["timestamp"])<=int(time.time())+5]
            if len(matches)==1:
                return matches[0]["id"]
        return None

    def close(self):
        self.proc.terminate()
        try:
            self.proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            self.proc.kill()
