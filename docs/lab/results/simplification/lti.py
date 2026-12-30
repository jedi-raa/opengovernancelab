import tarfile,re,json,sys
from concurrent.futures import ProcessPoolExecutor
DD=re.compile(r'<dd class="(changesToDocuments|title|dateInForce|basedOn|ministry|dokid)">(.*?)</dd>',re.S)
def run(pack):
    out=[]
    t=tarfile.open('packs/'+pack,'r|bz2')
    for m in t:
        if not m.name.endswith('.xml'): continue
        s=t.extractfile(m).read().decode('utf8','replace')
        h,_,b=s.partition('</header>')
        d=dict(DD.findall(h))
        ch=sorted(set(re.findall(r'((?:lov|forskrift)/\d{4}[\d-]+)',d.get('changesToDocuments',''))))
        txt=re.sub(r'<[^>]+>',' ',b)
        out.append(dict(file=m.name,title=re.sub('<[^>]+>','',d.get('title','')),changes=ch,force=d.get('dateInForce'),words=len(txt.split()),basis=re.findall(r'<li>(?:<a[^>]*>)?([^<]+)',d.get('basedOn',''))))
    return out
if __name__=='__main__':
    with ProcessPoolExecutor(2) as p:
        r=[x for l in p.map(run,['lovtidend-avd1-2001-2025.tar.bz2','lovtidend-avd1-2026.tar.bz2']) for x in l]
    json.dump(r,open('lti.json','w'),ensure_ascii=False); print(len(r)); 
    import collections; print(collections.Counter(bool(x['changes']) for x in r)); print(r[100])
