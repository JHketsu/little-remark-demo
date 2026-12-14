"""Only serve registered files from the public sample folder."""
from ingest import ROOT,connect

def raw_document(docid):
    with connect() as db:row=db.execute('SELECT * FROM documents WHERE id=?',(docid,)).fetchone()
    if not row:raise FileNotFoundError
    doc=dict(row);path=(ROOT/'samples'/doc['source']).resolve()
    if not path.is_relative_to((ROOT/'samples').resolve()) or not path.is_file():raise FileNotFoundError
    return doc,path.read_bytes()

def enrich(packed):
    for group in packed.values():
        for item in group:
            with connect() as db:row=db.execute('SELECT id FROM documents WHERE source=? LIMIT 1',(item['source'],)).fetchone()
            item.update(title=item['source'].rsplit('.',1)[0],author='littleRemark 项目示例',document_id=row['id'] if row else None,pdf_available=False)
    return packed
