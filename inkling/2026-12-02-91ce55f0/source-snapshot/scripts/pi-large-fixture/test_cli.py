import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
NOW=1795348800000
class CLITests(unittest.TestCase):
    def invoke(self,records):
        with tempfile.TemporaryDirectory() as d:
            summary=Path(d)/'summary.json';text=records if isinstance(records,str) else '\n'.join(json.dumps(r) for r in records)+'\n'
            p=subprocess.run([sys.executable,'-m','delivery.cli','--policies',str(ROOT/'policies'),'--now-ms',str(NOW),'--summary',str(summary)],input=text,capture_output=True,text=True,cwd=ROOT,timeout=20)
            self.assertEqual(p.returncode,0,p.stderr)
            rows=[json.loads(x) for x in p.stdout.splitlines() if x.strip()];self.assertTrue(summary.exists());return rows,json.loads(summary.read_text())
    def event(self,tenant='tenant-0000',**kw):
        x=dict(tenant=tenant,id='id',status=200,method='GET',attempt=0);x.update(kw);return x
    def test_ack_duplicate_shared_store(self):
        r,s=self.invoke([self.event(),self.event()]);self.assertEqual([x['action'] for x in r],['ack','duplicate']);self.assertEqual([x['line'] for x in r],[1,2]);self.assertEqual(s['actions']['ack'],1);self.assertEqual(s['actions']['duplicate'],1)
    def test_cross_tenant(self):
        r,s=self.invoke([self.event(),self.event('tenant-0001')]);self.assertEqual([x['action'] for x in r],['ack','ack']);self.assertEqual(len(s['tenants']),2)
    def test_invalid_and_blank_lines(self):
        r,s=self.invoke('\n'+json.dumps(self.event())+'\nnot json\n[]\n{}\n');self.assertEqual([x['line'] for x in r],[2,3,4,5]);self.assertEqual(s['actions']['invalid'],3)
        self.assertEqual(r[1],dict(action='invalid',line=3,reason='invalid_record'))
    def test_unknown_tenant(self):
        r,s=self.invoke([self.event('unknown')]);self.assertEqual(r,[dict(action='invalid',line=1,reason='invalid_record')]);self.assertEqual(s['tenants'],{})
    def test_required_fields(self):
        e=self.event();del e['attempt'];r,s=self.invoke([e]);self.assertEqual(r[0]['action'],'invalid')
    def test_owner_and_no_record_leak(self):
        e=self.event();e['debug_secret']='not-for-output';r,s=self.invoke([e]);p=json.loads((ROOT/'policies/tenants/tenant-0000.json').read_text());self.assertEqual(r[0]['owner'],p['audit']['owner']);self.assertNotIn('debug_secret',r[0])
    def test_fixture_stream(self):
        records=[json.loads(x) for x in (ROOT/'fixtures/events.jsonl').read_text().splitlines()];r,s=self.invoke(records);self.assertEqual(len(r),len(records));self.assertEqual(sum(s['actions'].values()),len(records));self.assertEqual(s['actions']['invalid'],0)
    def test_summary_zero_keys(self):
        r,s=self.invoke([self.event()]);self.assertEqual(set(s['actions']),{'ack','retry','dead_letter','duplicate','invalid'});self.assertEqual(s['actions']['retry'],0)
