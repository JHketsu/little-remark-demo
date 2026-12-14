"""Single-user localhost application. No public deployment/authentication assumed."""
import argparse, datetime, hashlib, json, mimetypes, os, pathlib, secrets, sqlite3, threading, uuid
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlparse,parse_qs,quote
from ingest import ROOT,DATA,tokens,Database
for line in (ROOT/'.env').read_text().splitlines() if (ROOT/'.env').exists() else []:
    if '=' in line and not line.lstrip().startswith('#'):
        k,v=line.split('=',1);os.environ.setdefault(k.strip(),v.strip().strip('\"\''))
import engine
TOKEN=secrets.token_urlsafe(32)
LOCK=threading.Lock()

def bounded(value,limit):
    if not isinstance(value,str) or len(value)>limit:raise ValueError('内容格式不正确或超出长度限制')
    return value

def validate_messages(value):
    if not isinstance(value,list) or len(value)>64:raise ValueError('对话长度超出限制')
    for m in value:
        if not isinstance(m,dict) or m.get('role') not in ['user','assistant']:raise ValueError('对话格式不正确')
        bounded(m.get('content'),12000)
    return [{'role':m['role'],'content':m['content']} for m in value]

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def output(self,data,status=200):
        raw=json.dumps(data,ensure_ascii=False).encode();self.send_response(status);self.send_header('Content-Type','application/json; charset=utf-8');self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def authorized(self):return secrets.compare_digest(self.headers.get('X-App-Token',''),TOKEN)
    def do_GET(self):
        path=urlparse(self.path).path
        if self.headers.get('Host') not in [f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}']:return self.output({'error':'Invalid host'},403)
        if path=='/api/bootstrap':
            return self.output({'token':TOKEN,'model_configured':engine.model_configured(),'session_only':True,'demo_mode':engine.demo_mode(),'knowledge_ready':(DATA/'import_report.json').exists()})
        if path.startswith('/api/source/'):
            if not secrets.compare_digest(parse_qs(urlparse(self.path).query).get('token',[''])[0],TOKEN):return self.output({'error':'请刷新页面后重试'},403)
            from source_files import raw_document
            try:d,raw=raw_document(path.rsplit('/',1)[-1])
            except (FileNotFoundError,StopIteration):return self.output({'error':'资料不存在'},404)
            if not d['source'].lower().endswith('.pdf'):return self.output({'error':'此资料没有 PDF 原文件'},404)
            self.send_response(200);self.send_header('Content-Type','application/pdf');self.send_header('Cache-Control','no-store');self.send_header('Content-Disposition',('attachment' if 'download' in parse_qs(urlparse(self.path).query) else 'inline')+"; filename*=UTF-8''"+quote(d['source']));self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw);return
        if path.startswith('/api/'):

            if not self.authorized():return self.output({'error':'请刷新页面后重试'},403)
            return self.output({'error':'接口不存在'},404)
        file=(ROOT/'web'/('index.html' if path=='/' else path.lstrip('/'))).resolve()
        if not file.is_relative_to((ROOT/'web').resolve()) or not file.is_file():return self.output({'error':'页面不存在'},404)
        raw=file.read_bytes();self.send_response(200);self.send_header('Content-Type',mimetypes.guess_type(file)[0] or 'application/octet-stream');self.send_header('X-Content-Type-Options','nosniff');self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; object-src 'self'; frame-ancestors 'self'");self.send_header('Content-Length',str(len(raw)));self.end_headers();self.wfile.write(raw)
    def do_POST(self):
        if not self.authorized():return self.output({'error':'请刷新页面后重试'},403)
        try:
            length=int(self.headers.get('Content-Length','0'))
            if length<=0 or length>250000:raise ValueError('请求大小不正确')
            body=json.loads(self.rfile.read(length));path=urlparse(self.path).path
            if path=='/api/chat':
                text=bounded(body.get('text'),6000).strip();history=validate_messages(body.get('history',[]));mode=body.get('mode','deep');stage=body.get('stage','chat')
                if not text:raise ValueError('请先写下一点内容')
                if mode not in engine.MODES or stage not in engine.STAGES:raise ValueError('未知的支持方式')
                if not LOCK.acquire(blocking=False):return self.output({'error':'上一条回复还在生成，请稍等'},429)
                try:
                    if body.get('stream'):
                        self.send_response(200);self.send_header('Content-Type','application/x-ndjson; charset=utf-8');self.send_header('Cache-Control','no-store');self.end_headers()
                        def event(data):
                            self.wfile.write((json.dumps(data,ensure_ascii=False)+'\n').encode());self.wfile.flush()
                        try:
                            result=engine.respond(text,history,mode,stage,progress=lambda label,files=None:event({'type':'progress','label':label,'files':files or []}))
                            event({'type':'result','data':result})
                        except engine.ModelError as e:event({'type':'error','error':str(e)})
                        except (BrokenPipeError,ConnectionResetError):pass
                        except Exception:event({'type':'error','error':'这次处理未完成，请重试。'})
                        return
                    result=engine.respond(text,history,mode,stage)
                    return self.output(result)
                finally:LOCK.release()
            return self.output({'error':'接口不存在'},404)
        except (ValueError,TypeError,KeyError):return self.output({'error':'内容格式不正确，请检查后重试'},400)
        except engine.ModelError as e:return self.output({'error':str(e)},503)
        except Exception:return self.output({'error':'本地服务处理失败，请稍后重试'},500)

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--demo',action='store_true');parser.add_argument('--port',type=int,default=8765);args=parser.parse_args();
    if args.demo:os.environ['DEMO_MODE']='1'
    if not (DATA/'import_report.json').exists():
        from ingest import main as build_index
        build_index()
    server=ThreadingHTTPServer(('127.0.0.1',args.port),Handler);print(f'littleRemark http://127.0.0.1:{args.port}',flush=True);server.serve_forever()
