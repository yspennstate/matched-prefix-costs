"""A direct check of deterministic price and error bounds, independent of the generator.
The source data and the generated tables must be present. Standard library, Python 3.10+.
"""
import csv,datetime,decimal,hashlib,io,json
from fractions import Fraction as F
from itertools import product
from pathlib import Path
root=Path(__file__).resolve().parent
def check(ok,label):
    if not ok:raise ValueError(label)
def read(rel,delimiter=','):
    return list(csv.DictReader(io.StringIO((root/rel).read_text('utf8')),delimiter=delimiter))
def totals():
    a={'cx62nu_nl':'A','cx62u_nl':'B','cx63nu_nl':'C','cx63u_nl':'D'}
    raw=read('data/steps.tsv','\t')
    vals={};m=0
    for key,j in a.items():
        r=[z for z in raw if z['arm']==key and int(z['step'])<=333]
        r.sort(key=lambda z:int(z['step']))
        check([int(z['step'])for z in r]==list(range(1,334)),'sequence')
        start=datetime.datetime.fromisoformat(r[0]['utc'])-datetime.timedelta(milliseconds=int(F(r[0]['seconds'])*1000))
        total=0;tokens=cache=outputs=0
        for k,row in enumerate(r,1):
            check(F(row['grade'])==1 and row['counts_complete']=='1' and row['role']=='included','eligible row')
            time=F(row['seconds'])*1000
            check(time.denominator==1,'time precision')
            total+=int(time)
            check(datetime.datetime.fromisoformat(row['utc'])-start==datetime.timedelta(milliseconds=total),'timestamp identity')
            tokens+=int(row['observed_total'])
            cache+=int(row['main_cached'])+int(row['helper_cache'])
            outputs+=int(row['main_output'])+int(row['helper_output'])
            vals[k,j]=(total,tokens-cache-outputs,cache,outputs)
            m+=1
    check(m==1332,'count')
    return vals
def verify(p):
    loaded={}
    for row in read('results/components.csv'):
        loaded[int(row['prefix']),row['setting']]=tuple(int(row[k]) for k in ('ms','uncached','cached','output'))
    check(loaded==p,'components')
    def delta(k,b):return tuple(x-y for x,y in zip(p[k,b],p[k,'A']))
    def gap(k,b,g,r):
        t,u,c,o=delta(k,b)
        return (t,u+g*c+r*o)
    cases=0
    def test(u,v,w):
        nonlocal cases
        cases+=1
        return u>0 and v>=0 and w>=0
    for b in 'BD':
        for k in range(30,334):
            t,u,c,o=delta(k,b)
            for g in (0,1):check(test(t,u+g*c,o),'universal inequality')
    opt=read('results/weight_thresholds.csv')
    table={}
    for row in opt:
        k=int(row['from_prefix']);letters=row['others'];mu=F(row['output_floor'])
        check(mu>=0 and (letters,k) not in table,'floor uniqueness')
        table[letters,k]=mu
        if mu>0:
            i=int(row['contact_prefix']);j=row['contact_other'];g=int(row['cache_fraction'])
            check(i>=k and j in letters and g in {0,1},'point')
            t,u,c,o=delta(i,j)
            check(u+g*c+mu*o==0 and o>0,'binding witness')
    check(set(letters for letters,_ in table)=={'B','C','D','BD','BCD'},'threshold classes')
    for letters in ('B','C','D','BD','BCD'):
        first=min(k for z,k in table if z==letters)
        for k in range(first,334):
            mu=table[letters,k]
            if k<333:check(mu>=table[letters,k+1],'suffix nesting')
            for b in letters:
                t,u,c,o=delta(k,b)
                for g in (0,1):check(test(t,u+g*c+o*mu,o),'candidate sufficiency')
        if first>1:
            check(any(t<=0 or o<0 or (o==0 and min(u,u+c)<0) for t,u,c,o in [delta(first-1,z) for z in letters]),'impossible predecessor')
    check(table['BCD',30]==F(870657,20462) and table['BCD',333]==F(266365,142997),'central estimates')
    finite=read('results/fixed_prices.csv')
    check(len(finite)==35,'price cases')
    for row in finite:
        g=F(row['cache_weight']);r=F(row['output_weight']);first=[]
        for b in 'BCD':
            failures=[k for k in range(1,334) for t,z in [gap(k,b,g,r)] if t<=0 or z<0]
            answer=max(failures+[0])+1
            check(answer==int(row[b] or 334),'point price')
            first.append(answer)
        check(max(first)==int(row['all_three'] or 334),'joint point price')
    tol=read('results/tolerance.csv')
    check(len(tol)==11,'tolerances')
    for row in tol:
        eps=F(row['error']);joint=[]
        for b in 'BD':
            fails=[]
            for k in range(1,334):
                x=p[k,'A'];y=p[k,b]
                if not (x[0]*(1+eps)<y[0]*(1-eps) and sum(x[1:])*(1+eps)<sum(y[1:])*(1-eps)):fails.append(k)
            start=max(fails+[0])+1
            check(int(row['A_less_'+b+'_from'] or 334)==start,'absolute worst case at price')
            joint.append(start)
        check(int(row['both_from'] or 334)==max(joint),'tolerance')
    radii=read('results/margins.csv')
    check(len(radii)==666,'radii')
    for row in radii:
        k=int(row['prefix']);b=row['other'];x=p[k,'A'];y=p[k,b]
        a=F(row['time_ratio']);c=F(row['token_ratio'])
        check(x[0]*(1+a)==y[0]*(1-a) and sum(x[1:])*(1+c)==sum(y[1:])*(1-c) and F(row['strict_radius'])==min(a,c),'strict radius')
    check(tuple(delta(29,'B'))[0]==-4316 and delta(30,'B')[0]==12684,'crossing')
    check(delta(333,'C')==(9263950,-134903,-664192,428991),'endpoint')
    check(min(delta(k,b)[0]for k,b in product(range(30,334),'BD'))==12684,'clock allowance')
    stats=dict(rows=len(p),ranges=len(table),radii=len(radii),corner_inequalities=cases,price_settings=len(finite),tolerance_settings=len(tol))
    for b in 'BCD':
        stats[b]=[min((delta(k,b)[j],k) for k in range(30,334))for j in range(4)]
    return stats
def main():
    p=totals()
    stats=verify(p)
    tests=[]
    for k,j,key in [(30,'B',0),(333,'C',2),(99,'A',3),(52,'D',1)]:
        altered=p.copy()
        vals=list(p[k,j]);vals[key]+=1
        altered[k,j]=tuple(vals)
        try:verify(altered)
        except ValueError as e:
            check(str(e)=='components','wrong rejection')
            tests.append([k,j,key])
        else:raise ValueError('missed mutation')
    stats['mutations_rejected']=tests
    (root/'results/resource_recheck.json').write_text(json.dumps(stats,indent=2)+'\n','utf8',newline='\n')
    print(stats)
if __name__=='__main__':main()
