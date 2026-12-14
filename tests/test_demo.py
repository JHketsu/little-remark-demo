import os,pathlib,sys,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import engine,ingest
class DemoTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):ingest.main()
 def test_three_scenarios_use_real_retrieval_without_network(self):
  scenarios=['今天有件事没做好，我一直自责，觉得自己没有能力。','最近找不到工作，投了很多简历没有回应，我很无助。','同事找我帮忙，我想拒绝又怕对方不高兴。']
  with patch.dict(os.environ,{'DEMO_MODE':'1','OPENAI_API_KEY':''}),patch.object(engine.urllib.request,'urlopen',side_effect=AssertionError('offline demo may not call network')):
   for text in scenarios:
    result=engine.respond(text,[]);self.assertTrue(result['reply']);self.assertTrue(result['evidence']['primary']);self.assertEqual(len(result['trace']),5)
    allowed={x['evidence_id'] for x in result['sources']}
    for a in result['applications']:self.assertTrue(set(a['evidence_ids'])<=allowed)
 def test_real_mode_needs_key(self):
  with patch.dict(os.environ,{'DEMO_MODE':'0','OPENAI_API_KEY':''}):
   with self.assertRaises(engine.ModelError):engine.call_model('system',{})
 def test_graph_shape(self):
  self.assertEqual(len(engine.WORKFLOW['nodes']),13);self.assertEqual(len(engine.WORKFLOW['edges']),16)
if __name__=='__main__':unittest.main()
