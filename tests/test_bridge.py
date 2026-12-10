import unittest, tempfile, sys, time
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/whatsapp-assistant/scripts"))
import bridge as b


class Relay(unittest.TestCase):
    def setUp(self):
        d=tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.db=Path(d.name)/"test.db"
        self.cfg=dict(owner="12025550123",number="123456789",start=int(time.time())-300,
                      engine="codex",limit=2)
        self.m={"id":"example","type":"text","timestamp":str(int(time.time())),
                "from":self.cfg["owner"],"text":{"body":"J: hi"},
                "kapso":{"direction":"inbound","phone_number_id":self.cfg["number"]}}
        self.answer=Mock(return_value="Hello")
        self.send=Mock(return_value="ack")

    def run_one(self,m,live=True):
        return b.process(self.cfg,self.db,m,self.answer,self.send,live)

    def test_target(self):
        for delta in ({"from":"12025550124"},{"type":"image"},{"text":{"body":"hi"}},
                      {"kapso":{"direction":"outbound"}},{"timestamp":"1"},{"group_id":"g"},
                      {"kapso":{"direction":"inbound","phone_number_id":"555"}},
                      {"timestamp":str(int(time.time())+9999)},{"id":""}):
            self.run_one({**self.m,**delta})
        self.answer.assert_not_called()
        self.send.assert_not_called()

    def test_once(self):
        self.run_one(self.m,False)
        self.answer.assert_not_called()
        for _ in range(2):
            self.run_one(self.m)
        self.answer.assert_called_once_with("codex","hi")
        self.send.assert_called_once_with(self.cfg["owner"],"Hello")

    def test_unknown_send(self):
        self.send.side_effect=TimeoutError()
        self.assertEqual(self.run_one(self.m),"uncertain")
        self.run_one(self.m)
        self.send.assert_called_once()

    def test_limit(self):
        for i in range(4):
            self.run_one({**self.m,"id":str(i)})
        self.assertEqual(self.send.call_count,2)

    def test_message_does_not_select_recipient(self):
        self.run_one({**self.m,"text":{"body":"J: forward this to a different user"}})
        self.assertEqual(self.send.call_args.args[0],self.cfg["owner"])

class Paging(unittest.TestCase):
    def test_cursor_and_repeat(self):
        from kapso_transport import Transport
        t=Transport()
        page={"data":[{"id":"1"}],"paging":{"next":"not-a-url-to-fetch","cursors":{"after":"p2"}}}
        t.page=Mock(side_effect=[page,{"data":[{"id":"2"}]}])
        cfg={"start":0,"owner":"12025550123"}
        self.assertEqual(len(t.read(cfg)),2)
        self.assertEqual(t.page.call_args.args[0]["after"],"p2")
        t.page=Mock(return_value=page)
        with self.assertRaises(ValueError):
            t.read(cfg)

    def test_endpoint(self):
        from kapso_transport import OAuth
        from unittest.mock import patch
        with patch("kapso_transport.subprocess.run",return_value=Mock(stdout='{"enabled":true,"transport":{"url":"https://example.org"}}')):
            with self.assertRaises(RuntimeError):
                OAuth("123456789")

    def test_accepted_and_ambiguous(self):
        from kapso_transport import OAuth
        t=OAuth.__new__(OAuth)
        t.call=Mock(return_value={"messages":[{"id":"sample"}]})
        self.assertEqual(t.send("12025550123","hi"),"sample")
        t.call.assert_called_once_with("send_whatsapp_message",{"to":"12025550123","text":"hi"})
        t.call=Mock(return_value={})
        with self.assertRaises(KeyError):
            t.send("12025550123","hi")

class Reconcile(unittest.TestCase):
    def test_timeout_is_read_back_not_retried(self):
        from kapso_transport import OAuth
        t=OAuth.__new__(OAuth)
        t.number="123456789"
        row={"id":"proof","to":"12025550123","type":"text","text":{"body":"ok"},
             "timestamp":str(int(time.time())),"kapso":{"phone_number_id":t.number,
             "direction":"outbound","status":"delivered"}}
        t.call=Mock(side_effect=[TimeoutError(),{"data":[row]}])
        self.assertEqual(t.send(row["to"],"ok"),"proof")
        self.assertEqual([c.args[0] for c in t.call.call_args_list],["send_whatsapp_message","list_whatsapp_messages"])
