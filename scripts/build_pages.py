"""Build a self-contained, credential-free GitHub Pages artifact."""
import json,pathlib,re,shutil
root=pathlib.Path(__file__).resolve().parents[1];out=root/'site';out.mkdir(exist_ok=True)
for n in ['app.js','styles.css','index.html']:shutil.copy2(root/'web'/n,out/n)
(out/'assets').mkdir(exist_ok=True);shutil.copy2(root/'web/assets/3f32e.svg',out/'assets/3f32e.svg')
html=(out/'index.html').read_text().replace('href="/','href="./').replace('src="/','src="./')
html=html.replace('<script src="./app.js"','<script src="./static-demo.js"></script><script src="./app.js"')
html=html.replace('不替代专业诊疗。对话仅在本页保留，并发送至模型服务生成回复。','不替代专业诊疗。静态示例模式：对话仅在本页保留，不发送到模型服务。')
(out/'index.html').write_text(html)
shutil.copy2(root/'web/static-demo.js',out/'static-demo.js')
corpus=[{'id':p.stem,'source':p.name,'title':p.stem,'text':p.read_text()} for p in sorted((root/'samples').glob('*.md'))]
(out/'corpus.json').write_text(json.dumps(corpus,ensure_ascii=False));(out/'.nojekyll').touch()
print('Pages artifact:',out,'; 3 self-authored documents; no keys, Python server or external model API.')
