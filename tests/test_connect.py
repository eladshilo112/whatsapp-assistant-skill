import sys, time, tempfile, unittest, json
from unittest.mock import Mock, patch
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"skills/whatsapp-assistant/scripts"))
import connect as c
import bridge

class Setup(unittest.TestCase):
    def setUp(self):
        self.d=tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.path=Path(self.d.name)/'bridge.json'
        self.cfg=dict(owner='12025550123',number='12345678',transport='oauth',engine='codex',limit=10,start=int(time.time())-10)
        self.row=dict(id='test1',type='text',timestamp=str(int(time.time())),text={'body':'PAIR TOKEN'},
                      kapso=dict(direction='inbound',phone_number_id='12345678'),**{'from':'12025550123'})
        self.n=dict(phone_number_id='12345678',status='CONNECTED',kind='production',inbound_processing_enabled=True,display_phone_number='12025550199')

    def test_numbers(self):
        tr=Mock()
        tr.call.side_effect=[dict(data=[dict(self.n,kind='sandbox')],meta={'page':1,'total_pages':2,'total_count':2}),
                             dict(data=[self.n],meta={'page':2,'total_pages':2,'total_count':2})]
        self.assertEqual(c.numbers(tr),[self.n])
        self.assertEqual(tr.call.call_count,2)

    def test_truncated(self):
        tr=Mock()
        tr.call.return_value=dict(data=[self.n],meta={'truncated':True,'page':1,'total_pages':1})
        with self.assertRaises(ValueError): c.numbers(tr)

    def test_pair(self):
        self.assertTrue(c.proof(self.row,self.cfg,'PAIR TOKEN'))
        for delta in [{'timestamp':'0'},{'from':'12025550127'},{'group_id':'x'},{'kapso':{}},{'text':{'body':'PAIR wrong'}},{'text':[]},{'type':'image'}]:
            self.assertFalse(c.proof({**self.row,**delta},self.cfg,'PAIR TOKEN'))

    def test_no_overwrite(self):
        c.save(self.path,self.cfg)
        with self.assertRaises(FileExistsError):c.save(self.path,{})
        self.assertEqual(c.load(self.path),self.cfg)

    def test_invalid_config(self):
        for bad in [{'owner':'123'},{'limit':True},{'limit':100},{'engine':'bash'},{'start':True},{'number':'12345678/..'}]:
            self.path.write_text(json.dumps({**self.cfg,**bad}))
            with self.assertRaises(ValueError):c.load(self.path)

    def test_duplicate_preview(self):
        m={**self.row,"text":{"body":"J: test"}}
        db=self.path.with_name("events.db")
        self.assertEqual(bridge.process(self.cfg,db,m,lambda *_:"ok",lambda *_:True,True),"accepted")
        self.assertEqual(bridge.process(self.cfg,db,m,None,None,False),"duplicate")

    def test_malformed(self):
        for row in [None,{},dict(self.row,text=4),dict(self.row,kapso='bad'),dict(self.row,id=3)]:
            self.assertEqual(bridge.process(self.cfg,self.path,row,None,None),"ignored")

    def test_wizard_one_immutable_test(self):
        import kapso_transport as kt
        tr=Mock()
        tr.tools={'send_whatsapp_message'}
        tr.call.return_value={'data':[self.n],'meta':{'page':1,'total_pages':1,'total_count':1}}
        req={**self.row,'text':{'body':'J: TEST-ABCDEF 21 x 4?'},'timestamp':str(int(time.time())+2)}
        pair={**self.row,'text':{'body':'PAIR ABCDEF'},'timestamp':str(int(time.time())+1)}
        tr.read.side_effect=[[pair],[{**self.row,'id':'old','text':{'body':'J: private earlier task'}},req]]
        with patch.object(c.sp,'run',side_effect=AssertionError('No external process allowed')), patch.object(c.sys.stdin,'isatty',return_value=True), patch.object(c,'logged_in',return_value=True), patch.object(c,'prepare_oauth'), patch.object(c,'getpass',return_value=self.cfg['owner']), patch.object(c.secrets,'token_hex',return_value='abcdef'), patch.object(kt,'OAuth',return_value=tr), patch('builtins.input',side_effect=['yes','1','','yes','yes','yes','no']), patch.object(bridge,'answer',return_value='sample') as model:
            c.wizard('codex',self.path)
        model.assert_called_once_with('codex','21 x 4?')
        tr.send.assert_called_once_with(self.cfg['owner'],'sample')
        self.assertEqual(c.load(self.path)['number'],self.cfg['number'])

    def test_rest_pair_failure(self):
        import kapso_transport as kt
        tr=Mock()
        tr.number=self.cfg['number']
        tr.read.return_value=[dict(self.row,group_id='x')]
        with patch.object(kt,'Rest',return_value=tr), patch.object(c,'getpass',return_value=self.cfg['owner']), patch('builtins.input',side_effect=[tr.number,'']), patch.object(c.time,'sleep'):
            with self.assertRaises(SystemExit):c.pair("claude","rest",self.path)
        self.assertFalse(self.path.exists())
        tr.send.assert_not_called()

    def test_consent_and_wrong_server(self):
        with patch('builtins.input',return_value='no'),patch.object(c,'cli',return_value='codex'),patch.object(c.sp,'run',return_value=Mock(stdout='[]')) as run:
            with self.assertRaises(SystemExit):c.prepare_oauth()
            self.assertEqual(run.call_count,1)
            run.return_value=Mock(stdout='[{"name":"kapso","enabled":true,"transport":{"url":"https://example.org"}}]')
            with self.assertRaises(SystemExit):c.prepare_oauth()
            self.assertEqual(run.call_count,2)

    def test_rest_history_and_key_origin(self):
        import kapso_transport as kt
        t=kt.Rest(self.cfg['number'])
        t.request=Mock(return_value={'data':[{'id':'A','kapso':{'direction':'inbound'}}]})
        self.assertEqual(t.page({},'123')['data'][0]['kapso']['phone_number_id'],t.number)
        with self.assertRaises(ValueError):kt.Rest('../path')

    def test_isolate(self):
        from kapso_transport import isolated_args
        args=isolated_args('codex',[dict(name='kapso',enabled=True),dict(name='tool',enabled=True)])
        self.assertFalse(any('mcp_servers.kapso' in x for x in args))
        self.assertTrue(any('tool=' in x and 'enabled=false' in x for x in args))
        with self.assertRaises(ValueError):isolated_args('codex',[dict(name='a.b',enabled=True)])

    def test_one_watcher(self):
        with bridge.exclusive(self.path):
            with self.assertRaises(SystemExit):
                with bridge.exclusive(self.path):
                    self.fail("duplicate watcher")
        with bridge.exclusive(self.path):
            pass

    def test_rest_pair_success(self):
        import kapso_transport as kt
        tr=Mock()
        tr.number=self.cfg['number']
        tr.read.return_value=[{**self.row,'text':{'body':'PAIR ABCDEF'},'timestamp':str(int(time.time())+1)}]
        with patch.object(kt,'Rest',return_value=tr), patch.object(c,'getpass',return_value=self.cfg['owner']), patch('builtins.input',side_effect=[tr.number,'']), patch.object(c.secrets,'token_hex',return_value='abcdef'):
            c.pair("claude","rest",self.path)
        self.assertEqual(c.load(self.path)['engine'],'claude')
        self.assertNotIn("ABCDEF",self.path.read_text())
        tr.send.assert_not_called()

    def test_no_prior_request_on_resume(self):
        import kapso_transport as kt
        c.save(self.path,self.cfg)
        tr=Mock()
        tr.tools={"send_whatsapp_message"}
        tr.read.return_value=[{**self.row,'text':{'body':'J: private earlier request'}}]
        with patch.object(c.sp,'run',side_effect=AssertionError('No external process allowed')), patch.object(c.sys.stdin,'isatty',return_value=True), patch.object(c,'logged_in',return_value=True), patch.object(c,'inspect'), patch.object(c,'prepare_oauth'), patch.object(kt,'OAuth',return_value=tr), patch('builtins.input',return_value='yes'), patch.object(c.time,'sleep'), patch.object(bridge,'answer',return_value='bad') as model:
            c.wizard('codex', self.path)
        model.assert_not_called()
        tr.send.assert_not_called()

    def test_rest_disclosure_before_access(self):
        import kapso_transport as kt
        with patch.object(c.sp,'run',side_effect=AssertionError('No external process allowed')), patch.object(c.sys.stdin,'isatty',return_value=True), patch.object(c,'logged_in',return_value=True), patch.object(kt,'Rest') as rest, patch.object(c,'confirm',return_value=False) as ask:
            with self.assertRaises(SystemExit): c.wizard('claude',self.path)
            self.assertIn("מכל השולחים",ask.call_args.args[0])
            rest.assert_not_called()
