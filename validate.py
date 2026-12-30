"""Independent replay of the reported matched comparisons and Pareto and supported frontiers.
Uses no code or intermediate inputs from replay.py. Python 3.10+.
"""
from pathlib import Path
import csv,sqlite3,io,json,collections,itertools
from fractions import Fraction as F
here=Path(__file__).resolve().parent
data=here/'data'
if not data.is_dir(): data=here.parent/'op126'
out=here/'results'
def check(expr,what):
 if not expr:raise ValueError(what)
def verify():
 con=sqlite3.connect(':memory:')
 con.execute('create table raw(arm text, k int, ms int, n int, primary key(arm,k))')
 aliases={'cx62nu_nl':'A','cx62u_nl':'B','cx63nu_nl':'C','cx63u_nl':'D'}
 for row in csv.DictReader(io.StringIO((data/'steps.tsv').read_text('utf8')),delimiter='\t'):
  if row['arm'] not in aliases or int(row['step'])>333:continue
  check(float(row['grade'])==1 and row['role']=='included' and row['counts_complete']=='1','invalid stage')
  m=F(row['seconds'])*1000
  check(m.denominator==1 and m>0,'timing')
  con.execute('insert into raw values(?,?,?,?)',(aliases[row['arm']],int(row['step']),int(m),int(row['observed_total'])))
 con.executescript('''create view sums as select arm,k,sum(ms) over w t,sum(n) over w u from raw window w as(partition by arm order by k);
 create table costs as select * from sums;
 create index ck on costs(k);
 create view dominated as select a.arm,a.k,b.arm witness,b.t-a.t dt,b.u-a.u dn from costs a join costs b on a.k=b.k and a.arm<>b.arm where b.t<=a.t and b.u<=a.u and (b.t<a.t or b.u<a.u);
 ''')
 check(con.execute('select count(*) from costs').fetchone()==(1332,),'coverage')
 observed={int(x['prefix']):x for x in csv.DictReader(io.StringIO((out/'frontiers.csv').read_text('utf8')))}
 check(set(observed)==set(range(1,334)),'prefix set')
 pieces={}
 for x in csv.DictReader(io.StringIO((out/'price_regions.csv').read_text('utf8'))):
  pieces[int(x['prefix']),x['setting']]=F(x['q_min_exact']),None if x['q_max_exact']=='inf' else F(x['q_max_exact'])
 tests=0
 for k in range(1,334):
  points={a:(t*1000,u) for a,t,u in con.execute('select arm,t,u from costs where k=?',(k,))}
  killed={i[0] for i in con.execute('select arm from dominated where k=?',(k,))}
  check(set(observed[k]['pareto'].split('+'))==set(points)-killed,'pareto')
  knots={F(0)}
  for (a,b),(c,d) in itertools.combinations(points.values(),2):
   if b!=d and (a-c)*(d-b)>0:knots.add(F(a-c,d-b))
  s=sorted(knots)
  interiors=[(x+y)/2 for x,y in zip(s,s[1:])]+[s[-1]+1]
  active=set()
  for x in s+interiors:
   values={j:t+n*x for j,(t,n) in points.items()}
   opts={j for j,v in values.items() if v==min(values.values())}
   stored={j for j in points if (k,j) in pieces and pieces[k,j][0]<=x and (pieces[k,j][1] is None or pieces[k,j][1]>=x)}
   check(stored==opts,'price optimum')
   if x in interiors:active|=opts
   tests+=1
  check(set(observed[k]['positive_width_optima'].split('+'))==active,'positive price width')
 rows=list(con.execute("select arm,witness,count(*),max(k),min(-dt),min(-dn) from dominated where k>=30 and arm in ('B','D') group by arm,witness"))
 check({(x[0],x[1],x[2]) for x in rows}>={('B','A',304),('D','A',304)},'persistent dominance')
 check(con.execute("select count(*) from dominated where k=29 and arm='B'").fetchone()[0]==0,'tight breakpoint')
 pairs={}
 for i,j in [('A','B'),('C','D')]:
  pairs[j]=list(con.execute('select sum(b.ms<a.ms),sum(b.n<a.n),sum(b.ms-a.ms),sum(b.n-a.n) from raw a join raw b on a.k=b.k where a.arm=? and b.arm=?',(i,j)).fetchone())
 report=dict(checks=dict(frontiers=len(observed),price_checks=tests,rows=1332),dominated_pairs=rows,helper_stats=pairs)
 print(report)
 (out/'validation.json').write_text(json.dumps(report,indent=2)+'\n','utf8')
if __name__=='__main__':verify()