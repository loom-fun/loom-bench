import json,os,subprocess,sys,tempfile,unittest
from pathlib import Path
from test_reference import expected,expected_policy,NOW
ROOT=Path(os.environ['PROJECT_ROOT'])
ACTIONS=['ack','retry','dead_letter','duplicate','invalid']
class IndependentCLITests(unittest.TestCase):
    def invoke(self,text):
        with tempfile.TemporaryDirectory() as d:
            summary=Path(d)/'summary.json'
            p=subprocess.run([sys.executable,'-m','delivery.cli','--policies',str(ROOT/'policies'),'--now-ms',str(NOW),'--summary',str(summary)],input=text,text=True,capture_output=True,cwd=ROOT,timeout=30)
            self.assertEqual(p.returncode,0,p.stderr);self.assertTrue(summary.exists());return [json.loads(x) for x in p.stdout.splitlines() if x.strip()],json.loads(summary.read_text())
    def test_entire_fixture_against_reference(self):
        events=[json.loads(s) for s in (ROOT/'fixtures/events.jsonl').read_text().splitlines()];observed,summary=self.invoke('\n'.join(json.dumps(e) for e in events)+'\n');wanted=[];seen=set();counts={a:0 for a in ACTIONS};tenants={}
        for line,e in enumerate(events,1):
            p=expected_policy(e['tenant']);key=(e['tenant'],e['id']);r=expected(e,p,key in seen);r.update(line=line,owner=p['audit']['owner']);wanted.append(r)
            if r['action']=='ack':seen.add(key)
            counts[r['action']]+=1;t=tenants.setdefault(e['tenant'],{a:0 for a in ACTIONS});t[r['action']]+=1
        self.assertEqual(observed,wanted);self.assertEqual(summary,dict(actions=counts,tenants=tenants))
    def test_invalid_lines_do_not_leak(self):
        e=dict(tenant='tenant-0000',id='ok',status=204,method='POST',attempt=0)
        text='\nnot-json\n[]\n'+json.dumps(e)+'\n'+json.dumps(dict(e,attempt=True,internal_secret='must-not-leak'))+'\n'
        rows,summary=self.invoke(text);self.assertEqual([r['line'] for r in rows],[2,3,4,5]);self.assertEqual(summary['actions']['invalid'],3);self.assertNotIn('internal_secret',str(rows));self.assertEqual(rows[-1],dict(action='invalid',line=5,reason='invalid_record'))
    def test_retry_then_ack_and_duplicate(self):
        t='tenant-0000';p=expected_policy(t);e=dict(tenant=t,id='trace',status=503,method='GET',attempt=0);es=[e,dict(e,attempt=1),dict(e,status=200),dict(e,status=200)]
        rows,s=self.invoke('\n'.join(json.dumps(e) for e in es));self.assertNotEqual(rows[1]['action'],'duplicate');self.assertEqual(rows[2]['action'],'ack');self.assertEqual(rows[3]['action'],'duplicate')
