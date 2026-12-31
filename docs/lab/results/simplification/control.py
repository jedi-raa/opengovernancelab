"""The control: rules everyone agrees must stand, chosen before the run. None may get a proposal to be cleared away."""
import json
D=json.load(open('candidates.json')); S=json.load(open('slim.json'))['docs']
P='''1814-05-17-0 1999-05-21-30 1687-04-15-0 1918-05-31-4 1979-05-18-18 1969-06-13-26 1988-05-13-27 2005-05-20-28 1981-05-22-25 2005-06-17-90 1915-08-13-5 1981-04-08-7 2005-06-17-62 1967-02-10-0 2006-05-19-16 1961-06-16-15 1968-11-29-0 1965-06-18-6 1974-06-28-58 2005-06-10-51 2008-05-15-35 1992-11-27-109 1999-03-26-17 1939-02-17-1 1989-06-16-69 2014-06-20-27 1999-07-02-63 1999-07-02-62 1997-02-28-19 2009-12-18-131 2017-06-16-51 2010-03-26-9 1957-06-28-16 1995-05-12-23 2007-06-15-40 2005-06-17-85 1987-06-12-56 2018-06-22-83 2023-06-09-30 1898-12-10-1 1921-05-13-2'''.split()
R=[]
for p in P:
    i='law:'+p
    if i not in S: print('mangler',p); continue
    c=[x for x in D['candidates'] if x['doc']==i]
    R.append(dict(doc=i,name=S[i]['short'] or S[i]['title'],title=S[i]['title'],signals=sorted({x['signal'] for x in c}),old=i in D['oldlaw']))
for r in R: print(r['name'][:45],r['signals'],'GAMMEL LISTE' if r['old'] else '')
bad=[r for r in R if set(r['signals'])&{'aldri_i_kraft','utlopt','aret_er_over','midlertidig','gammelt_vedtak','uten_hjemmel','stille'}]
print(len(R),'kontroller,',len(bad),'feil'); json.dump(R,open('control.json','w'),ensure_ascii=False)
