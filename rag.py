"""Offline RAG operations. Retrieval does not call a paid model or embedder."""
import collections, hashlib, json, math, re, time
from ingest import ROOT, connect, tokens
CONFIG=json.loads((ROOT/'rag_config.json').read_text())
ACK={'嗯','嗯嗯','好的','好','是的','对','可以','谢谢','继续','我也是','不知道'}
STOP={'请帮','帮我','整理','目前','理解','结合','适合','现在','行动','可以','一个','这个','一下','想法','问题','什么','怎么'}

def query_terms(text):
    return set(tokens(text))-STOP

def build_query(current,history):
    """Keep the current topic dominant; carry only the last two user turns."""
    users=[m['content'] for m in history if m.get('role')=='user']
    if not users:return current.strip()[:1600]
    previous=[x for x in users[-2:] if x.strip() not in ACK]
    return ('\n'.join(previous+([current] if current.strip() not in ACK else []))).strip()[-2200:]

def split_chunks(text,max_chars=850,overlap=160,min_chars=40):
    """Prefer paragraph/sentence ends; retain exact character offsets in clean text."""
    text=re.sub(r'[ \t]+',' ',text).strip()
    start=0
    while start<len(text):
        end=min(start+max_chars,len(text))
        if end<len(text):
            window=text[start+max_chars//2:end]
            ends=[m.end()+start+max_chars//2 for m in re.finditer(r'\n\s*\n|[。！？!?；;]\s*',window)]
            if ends:end=ends[-1]
        piece=text[start:end].strip()
        if len(piece)>=min_chars:yield piece,start,end
        if end==len(text):break
        start=max(start+1,end-overlap)

def search(query,kbs,limit=3):
    if not kbs:return []
    with connect() as db:
        rows=[dict(r) for r in db.execute('''SELECT c.*,d.status AS document_status,d.role AS source_role,d.family,d.language,d.content_hash,m.start_char,m.end_char,m.heading
            FROM chunks c JOIN documents d ON c.document_id=d.id
            JOIN chunk_metadata m ON c.id=m.id
            WHERE c.kb IN (%s) AND d.status='ready' '''%','.join('?'*len(kbs)),kbs)]
    if not rows:return []
    terms=query_terms(query)
    if not terms:return []
    counts=[collections.Counter(r['terms'].split()) for r in rows]
    df=collections.Counter(t for c in counts for t in c)
    avg=sum(sum(c.values()) for c in counts)/len(rows) or 1
    cfg=CONFIG['retrieval'];scores=[]
    for row,c in zip(rows,counts):
        hits=terms&c.keys();coverage=len(hits)/len(terms)
        if not hits or coverage<cfg['min_coverage']:continue
        length=sum(c.values());k1=cfg['k1'];b=cfg['b']
        score=sum(math.log(1+(len(rows)-df[t]+.5)/(df[t]+.5))*c[t]*(k1+1)/(c[t]+k1*(1-b+b*length/avg)) for t in hits)
        row.pop('terms');row.update(score=round(score,4),coverage=round(coverage,4),matched_terms=sorted(hits))
        scores.append(row)
    scores.sort(key=lambda r:(-r['score'],r['id']))
    # Avoid overlapping copies of a passage and domination by one book.
    selected=[];sources=collections.Counter();seen=set()
    for row in scores[:max(cfg['candidate_count'],limit*4)]:
        normalized=re.sub(r'\s+','',row['text'])
        fingerprint=hashlib.sha256(normalized.encode()).hexdigest()
        if fingerprint in seen or sources[row['source']]>=cfg['max_per_source']:continue
        if any(row['document_id']==s['document_id'] and row['page']==s['page'] and min(row['end_char'],s['end_char'])-max(row['start_char'],s['start_char'])>min(len(row['text']),len(s['text']))*.4 for s in selected):continue
        seen.add(fingerprint);sources[row['source']]+=1;selected.append(row)
        if len(selected)>=limit:break
    return selected

def pack_context(primary,auxiliary,books,max_chars=None):
    """Primary evidence is packed first. Budget is characters, not model tokens."""
    budget=max_chars or CONFIG['context']['max_chars'];used=0;packed={'primary':[],'auxiliary':[],'books':[]};sources=[]
    for role,items in [('primary',primary),('auxiliary',auxiliary),('books',books)]:
        for row in items:
            cost=len(row['text'])+len(row['source'])+100
            if used+cost>budget:continue
            uid='S'+str(len(sources)+1)
            item={'evidence_id':uid,'source':row['source'],'page':row['page'],'locator':'PDF page' if row['source'].lower().endswith('.pdf') else 'DOCX logical document','source_role':row.get('source_role',role),'text':row['text']}
            packed[role].append(item);used+=cost
            sources.append({k:row[k] for k in ['id','kb','source','page','score','coverage'] if k in row}|{'evidence_id':uid,'kind':role,'source_role':item['source_role']})
    return packed,sources,used

def audit(intent,query,sources,books_checked,elapsed_ms):
    """No raw user text, snippets or model responses in the diagnostic log."""
    return {'version':CONFIG['version'],'intent':intent,'query_hash':hashlib.sha256(query.encode()).hexdigest(),'sources':sources,'book_checks':books_checked,'retrieval_ms':round(elapsed_ms,2),'method':'bm25','embedding_used':False}
