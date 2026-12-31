import json,re,collections
base=json.load(open('base.json')); lti=json.load(open('lti.json'))
def nid(s):
    m=re.match(r'(lov|law|forskrift)[/:](\d{4}-\d\d-\d\d)(?:-(\d+))?',s)
    return m and (('L' if m[1][0]=='l' else 'F')+m[2]+'-'+(m[3] or '0'))
cur={nid(b['ref']):b for b in base if b['ref']}
rep={}
acts=collections.defaultdict(list)
for l in open('repeals/repeals.jsonl'):
    r=json.loads(l); k=nid(r['document'])
    if not k or k in cur: continue
    y=re.search(r'\d{4}',r['date_in_force_raw'] or '') ; y=int(y[0]) if y else int(re.search(r'\d{4}',r['act'])[0])
    if k not in rep or y<rep[k][0]: rep[k]=(y,r['act'],r['act_title'])
    acts[r['act']].append(k)
isamend=lambda t: bool(re.search(r'\bendring|\bendr\.|ikraft|ikrafttred|delegering|\boppheving|\bopphevelse|oppheves',t or '',re.I))
chg=collections.defaultdict(set)
for x in lti:
    y=re.search(r'(\d{4})\d{4}',x['file']); y=int(y[1])
    for c in x['changes']:
        k=nid(c); 
        if k: chg[k].add(y)
print('current',len(cur),'repealed',len(rep),'changed docs',len(chg))
pure=lambda t: bool(re.search(r'opphev',t or '',re.I))
print('pure repeal acts share',sum(pure(v[2]) for v in rep.values()),len(rep))
born=lambda k:int(k[1:5])
# titles known only for current; for repealed use lti title if after 2001
T={}
for x in lti:
    m=re.search(r'(nl|sf)-(\d{4})(\d\d)(\d\d)-(\d+)',x['file']); T[('L' if m[1]=='nl' else 'F')+f"{m[2]}-{m[3]}-{m[4]}-{int(m[5])}"]=x
for K in 'LF':
    print('==',K,'alive 1.1.2001, by period made: n, repealed 2001-2026 %, of which by a pure repealing act %')
    b=collections.defaultdict(lambda:[0,0,0])
    for k in list(cur)+list(rep):
        if k[0]!=K or born(k)>2000: continue
        if k in cur and isamend(cur[k]['title']): continue
        y=born(k); g='<1900' if y<1900 else '1900-49' if y<1950 else f'{y//10*10}s'
        b[g][0]+=1
        if k in rep: b[g][1]+=1; b[g][2]+=pure(rep[k][2])
    for g in sorted(b,key=lambda g:(g!='<1900',g)): n,r,p=b[g]; print(g,n,f'{100*r/n:.0f}% pure {100*p/n:.0f}%')
# unchanged test
for K in 'LF':
  for a,bk in ((2001,2008),(2001,2013)):
    c=collections.defaultdict(lambda:[0,0,0])
    for k in list(cur)+list(rep):
        if k[0]!=K or born(k)>2000: continue
        if k in cur and isamend(cur[k]['title']): continue
        if k in rep and rep[k][0]<bk: continue
        ch=any(a<=y<bk for y in chg.get(k,()))
        ag='made<1980' if born(k)<1980 else 'made 1980-2000'
        c[(ag,'changed' if ch else 'unchanged')][0]+=1
        if k in rep: c[(ag,'changed' if ch else 'unchanged')][1]+=1; c[(ag,'changed' if ch else 'unchanged')][2]+=pure(rep[k][2])
    print(K,'window',a,bk,{k:(v[0],f'{100*v[1]/v[0]:.0f}%',f'pure {100*v[2]/v[0]:.0f}%') for k,v in sorted(c.items())})
# annual hazard by age
for K in 'LF':
    ex=collections.Counter(); ev=collections.Counter()
    for k in list(cur)+list(rep):
        if k[0]!=K or (k in cur and isamend(cur[k]['title'])): continue
        if k in rep and born(k)>=2001 and k in T and isamend(T[k]['title']): continue
        end=rep[k][0] if k in rep else 2026
        for y in range(max(2001,born(k)),min(end,2026)+1):
            a=y-born(k); g=0 if a<5 else 5 if a<10 else 10 if a<20 else 20 if a<30 else 30 if a<50 else 50 if a<100 else 100
            ex[g]+=1
            if k in rep and y==end: ev[g]+=1
    print(K,'hazard/yr by age',{g:(ex[g],ev[g],f'{100*ev[g]/ex[g]:.1f}%') for g in sorted(ex)})
import random
P={k:v for k,v in rep.items() if pure(v[2])}
c=collections.Counter(v[1] for v in P.values())
print('--- pure'); 
for a,n in c.most_common(14): ks=[k for k in P if P[k][1]==a]; print(n,a,P[ks[0]][2][:110],collections.Counter(k[1:4]+'0' for k in ks).most_common(4))
W={}
for l in open('repeals/repeals.jsonl'):
    r=json.loads(l); W[nid(r['document'])]=r['words']
random.seed(1)
one=[k for k in P if c[P[k][1]]<6]
print(len(one)); 
for k in random.sample(one,45): print(k,P[k][0],'|',P[k][2][:150])
json.dump({k:[*v,W.get(k)] for k,v in rep.items()},open('rep.json','w'),ensure_ascii=False)
