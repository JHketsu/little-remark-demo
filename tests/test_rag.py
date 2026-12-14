import pathlib,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
import ingest,rag
class RagTests(unittest.TestCase):
 def test_chunk_boundaries_and_offsets(self):
  text=('这是一个完整句子，用于检查切片边界。\n\n'*150).strip();chunks=list(rag.split_chunks(text))
  self.assertGreater(len(chunks),1)
  for chunk,start,end in chunks:self.assertEqual(chunk,text[start:end].strip());self.assertLessEqual(len(chunk),850)
  self.assertTrue(all(b[1]<a[2] for a,b in zip(chunks,chunks[1:])))
 def test_followup_and_no_assistant_query_pollution(self):
  q=rag.build_query('嗯嗯',[{'role':'user','content':'我担心考试失败'},{'role':'assistant','content':'火星旅行'}])
  self.assertIn('考试',q);self.assertNotIn('火星',q)
 def test_context_budget_prioritizes_psychology(self):
  row={'id':'1','source':'a','page':1,'text':'证据'*100}
  packed,sources,used=rag.pack_context([row],[row],[row],350)
  self.assertEqual(len(packed['primary']),1);self.assertFalse(packed['books']);self.assertLessEqual(used,350)
 def test_quarantined_source_not_retrievable(self):
  with tempfile.TemporaryDirectory() as tmp,patch.object(ingest,'DATA',pathlib.Path(tmp)):
   with ingest.connect() as db:
    for uid,status in [('good','ready'),('bad','needs_ocr')]:
     db.execute('INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?)',(uid,'kb',uid,'psychology','hash',1,status,'zh',uid,'v2'))
     text='检查证据，观察自己的想法和事实。';db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',(uid,'kb',uid,1,text,' '.join(ingest.tokens(text)),uid));db.execute('INSERT INTO chunk_metadata VALUES (?,?,?,?)',(uid,0,len(text),''))
   hits=rag.search('检查证据',['kb']);self.assertTrue(hits);self.assertEqual([h['source'] for h in hits],['good'])
 def test_audit_no_plaintext(self):
  data=rag.audit('intent_3','我的私人信息',[],[],1)
  self.assertNotIn('我的私人信息',str(data));self.assertIn('query_hash',data)
if __name__=='__main__':unittest.main()
