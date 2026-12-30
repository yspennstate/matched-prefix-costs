"""Exact checks of accounting conventions and measurement tolerances. Offline."""
from fractions import Fraction as F
from pathlib import Path
from collections import defaultdict
from itertools import product
import csv, io, json
import sys
root = Path(__file__).resolve().parent
sys.path.insert(0, str(root))
from replay import read, require, ms, write
roles = {'cx62nu_nl': 'A', 'cx62u_nl': 'B', 'cx63nu_nl': 'C', 'cx63u_nl': 'D'}
end = 333
def curves():
    rows = defaultdict(list)
    for row in read('steps.tsv'):
        if row['arm'] in roles and int(row['step']) <= end:
            rows[roles[row['arm']]].append(row)
    require(set(rows) == set('ABCD'), 'four settings')
    totals = {}
    for a, record in sorted(rows.items()):
        require(len(record) == end, 'short trace')
        old = (0,0,0,0)
        for k,row in enumerate(sorted(record, key=lambda z: int(z['step'])),1):
            require(k == int(row['step']) and F(row['grade']) == 1 and row['role'] == 'included', 'cohort')
            require(row['counts_complete'] == '1' and row['token_source'] == 'rollout', 'reporting')
            mi,mc,mo,hi,hc,ho = (int(row[x]) for x in ('main_input','main_cached','main_output','helper_input','helper_cache','helper_output'))
            require(0 <= mc <= mi and 0 <= hc <= hi and mo >= 0 and ho >= 0, 'component ranges')
            require(mi+mo+hi+ho == int(row['observed_total']), 'token conservation')
            step = (ms(row['seconds']), mi+hi-mc-hc, mc+hc, mo+ho)
            old = tuple(x+y for x,y in zip(old,step))
            totals[k,a] = old
    return totals
def suffix(good):
    fail = [k for k,g in enumerate(good,1) if not g]
    return None if end in fail else 1+max([0]+fail)
def diff(p,k,b):
    return tuple(t-u for t,u in zip(p[k,b],p[k,'A']))
def signed_radius(x,y):
    # A positive value is the supremum error for strict preference.
    return F(y-x,y+x)
def radii(p):
    rows = []
    for k,b in product(range(1,end+1),'BD'):
        a,z = p[k,'A'],p[k,b]
        time = signed_radius(a[0],z[0])
        tokens = signed_radius(sum(a[1:]),sum(z[1:]))
        rows.append([k,b,time,tokens,min(time,tokens)])
    write('margins.csv',['prefix','other','time_ratio','token_ratio','strict_radius'],rows)
    table = []
    for eps in map(F,['0','0.001','0.002','0.005','0.01','0.02','0.03','0.035','0.04','0.05','0.1']):
        first = [suffix([s > eps for k,j,tm,nt,s in rows if j==b]) for b in 'BD']
        both = None if None in first else max(first)
        table.append([str(eps),*first,both])
    write('tolerance.csv',['error','A_less_B_from','A_less_D_from','both_from'],table)
    return {'table':table,'bounds':{b:[str(x) for x in min((s,k,'time' if t<n else 'tokens') for k,j,t,n,s in rows if j==b and k>=30)] for b in 'BD'}}
def limit(p, competitors):
    """Find the least output weight that works for every higher weight,
    every cache fraction, and each prefix in a suffix. Weak token order,
    strict time order. An impossible suffix has no bound.
    """
    floor,contact,active = F(0),None,True
    answer = []
    for k in range(end,0,-1):
        for b in competitors:
            t,u,c,o = diff(p,k,b)
            m = min(u,u+c)
            if t<=0 or o<0 or (o==0 and m<0):
                active = False
            elif o>0 and -m>floor*o:
                floor = F(-m,o)
                contact = (k,b,int(c<0),m,o)
        if not active: break
        answer.append((k,floor,contact))
    return answer[::-1]
def weights(p):
    bounds = []
    detail = {}
    for other in ['B','C','D','BD','BCD']:
        w = limit(p,other)
        for k,mu,contact in w:
            bounds.append([other,k,str(mu),*(contact or ('','','','',''))])
        span = {}
        for price in [0,1,2,3,4,5,10]:
            span[price]=next((k for k,mu,v in w if price>=mu),None)
        detail[other] = {'first_feasible':w[0][0] if w else None,'from_30':next(([str(x),v] for k,x,v in w if k==30),None),'from_last':[str(w[-1][1]),w[-1][2]] if w else None,'suffixes':span}
    write('weight_thresholds.csv',['others','from_prefix','output_floor','contact_prefix','contact_other','cache_fraction','input_gap','output_gap'],bounds)
    # finite r with a fixed cache fraction, not a claim for all larger r
    grid=[]
    for g,r in product(map(F,['0','0.1','0.25','0.5','1']),[0,1,2,3,4,5,10]):
        first = []
        for b in 'BCD':
            ok = []
            for k in range(1,end+1):
                t,u,c,o=diff(p,k,b)
                ok.append(t>0 and u+g*c+r*o>=0)
            first.append(suffix(ok))
        grid.append([str(g),r,*first,None if None in first else max(first)])
    write('fixed_prices.csv',['cache_weight','output_weight','B','C','D','all_three'],grid)
    return detail
def main():
    p=curves()
    write('components.csv',['prefix','setting','ms','uncached','cached','output'],[[k,b,*p[k,b]] for k,b in sorted(p)])
    out=dict(radii=radii(p),pricing=weights(p),endpoint_deltas={b:diff(p,end,b) for b in 'BCD'})
    result=root/'results'/'sensitivity.json'
    result.write_text(json.dumps(out,indent=2,sort_keys=True)+'\n','utf8',newline='\n')
    print(json.dumps(out))
if __name__=='__main__':main()
