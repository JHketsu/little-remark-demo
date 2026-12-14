"""Import exports, with document lineage and paragraph-aware page chunks."""
import hashlib, io, json, pathlib, re, sqlite3, zipfile
from xml.etree import ElementTree as ET
ROOT=pathlib.Path(__file__).parent
DATA=ROOT/'data'
PSYCHOLOGY='psychology'

def tokens(text):
    text=text.lower()
    return re.findall(r'[a-z0-9]{2,}',text)+[text[i:i+2] for i in range(len(text)-1) if all('\u4e00'<=c<='\u9fff' for c in text[i:i+2])]

class Database(sqlite3.Connection):
    def __exit__(self,*args):
        try:return super().__exit__(*args)
        finally:self.close()

def connect():
    DATA.mkdir(exist_ok=True)
    db=sqlite3.connect(DATA/'knowledge.sqlite',factory=Database);db.row_factory=sqlite3.Row
    db.execute('CREATE TABLE IF NOT EXISTS chunks (id TEXT PRIMARY KEY,kb TEXT,source TEXT,page INTEGER,text TEXT,terms TEXT)')
    if 'document_id' not in [r[1] for r in db.execute('PRAGMA table_info(chunks)')]:db.execute('ALTER TABLE chunks ADD COLUMN document_id TEXT')
    db.executescript('''CREATE TABLE IF NOT EXISTS checks (key TEXT PRIMARY KEY,verdict TEXT);
    CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,kb TEXT,source TEXT,role TEXT,content_hash TEXT,pages INTEGER,status TEXT,language TEXT,family TEXT,parser_version TEXT);
    CREATE TABLE IF NOT EXISTS chunk_metadata(id TEXT PRIMARY KEY,start_char INTEGER,end_char INTEGER,heading TEXT);
    CREATE INDEX IF NOT EXISTS chunks_kb ON chunks(kb);
    CREATE INDEX IF NOT EXISTS chunks_document ON chunks(document_id);''')
    return db

def main():
    from rag import split_chunks,CONFIG
    report=[]
    with connect() as db:
        db.execute('DELETE FROM chunks');db.execute('DELETE FROM documents');db.execute('DELETE FROM chunk_metadata')
        for path in sorted((ROOT/'samples').glob('*.md')):
            raw=path.read_bytes();text=raw.decode();digest=hashlib.sha256(raw).hexdigest();uid=hashlib.sha256(path.name.encode()).hexdigest()
            db.execute('INSERT INTO documents VALUES (?,?,?,?,?,?,?,?,?,?)',(uid,PSYCHOLOGY,path.name,'psychology',digest,1,'ready','zh',uid,CONFIG['version']))
            count=0
            for piece,start,end in split_chunks(text):
                cid=hashlib.sha256((uid+str(start)+piece).encode()).hexdigest()
                db.execute('INSERT INTO chunks VALUES (?,?,?,?,?,?,?)',(cid,PSYCHOLOGY,path.name,1,piece,' '.join(tokens(piece)),uid))
                db.execute('INSERT INTO chunk_metadata VALUES (?,?,?,?)',(cid,start,end,path.stem));count+=1
            report.append({'source':path.name,'chunks':count,'role':'psychology','note':'Self-authored educational demo material, not a clinical guideline.'})
    (DATA/'import_report.json').write_text(json.dumps(report,ensure_ascii=False,indent=2))
    print('Indexed',sum(x['chunks'] for x in report),'sample chunks; no paid API calls.')
if __name__=='__main__':main()
