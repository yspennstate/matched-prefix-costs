"""Replicate OP126 observed-prefix results from the pinned aggregate and row files. Python 3.10+, standard library."""
import json,hashlib,csv,collections,sys,itertools,datetime,math
from pathlib import Path
from decimal import Decimal
from fractions import Fraction as F
here=Path(__file__).resolve().parent
data=here/'data'
if not data.is_dir(): data=here.parent/'op126'
output=here/'results'
output.mkdir(exist_ok=True)
def require(x,s):
 if not x: raise ValueError(s)
def read(name):
 b=(data/name).read_bytes()
 j=json.loads((data/'source.json').read_text('utf8'))
 z,=[i for i in j['files'] if i['path'].endswith('/'+name)]
 require(j['sha']=='0680c6b86f0078b4830cb0849cb0473ee6a83df9' and z['size']==len(b) and z['sha']==hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest(),'source check '+name)
 return list(csv.DictReader(b.decode('utf8').splitlines(),delimiter='\t'))
def write(name,header,rows):
 with (output/name).open('w',encoding='utf8',newline='') as f:
  w=csv.writer(f,lineterminator='\n');w.writerow(header);w.writerows(rows)
def ms(s):
 d=Decimal(s)*1000
 require(d==int(d),'time resolution')
 return int(d)
def region(points,i):
 """Intersection over competitors of T_i + q N_i <= T_j + q N_j; T in ms, q in seconds/Mtokens."""
 lower=F(0);upper=None
 t,n=points[i]
 for j,(u,m) in points.items():
  if j==i:continue
  a=n-m;b=(u-t)*1000
  if a>0:upper=min(upper,F(b,a)) if upper is not None else F(b,a)
  if a<0:lower=max(lower,F(b,a))
  if a==0 and b<0:return None
 if upper is not None and upper<lower:return None
 return lower,upper
def nondominated(points):
 return {i for i,(t,n) in points.items() if not any((s<=t and m<=n and (s<t or m<n)) for j,(s,m) in points.items() if i!=j)}
def signature(keys):return '+'.join(sorted(keys))
def compress(ls):
 ans=[]
 for sig,group in itertools.groupby(enumerate(ls,1),key=lambda p:p[1]):
  g=list(group);ans.append([g[0][0],g[-1][0],sig])
 return ans
def metrics():
 summary=read('summary.tsv');rows=read('steps.tsv');match=read('matched.tsv')
 runs={r['arm']:r for r in summary}; require(len(runs)==len(summary)==20,'settings count')
 excluded={r['arm']:int(r['graded']) for r in read('interruptions.tsv')}
 require(len(excluded)==4 and not (set(excluded)&set(runs)),'exclusion list')
 require(set(runs)|set(excluded)=={x['arm'] for x in rows},'lost arm')
 cohorts=collections.defaultdict(list)
 roles=collections.Counter()
 for row in rows:
  role='interrupted '+row['role'] if row['arm'] in excluded else row['role']
  roles[role]+=1
  if row['arm'] in excluded:continue
  if row['role']=='included':cohorts[row['arm']].append(row)
 require(set(cohorts)==set(runs) and roles['interrupted included']==sum(excluded.values())==120,'cohort')
 lengths=[]
 for key,r in runs.items():
  rs=sorted(cohorts[key],key=lambda x:int(x['step']))
  a=int(r['score']);n=int(r['graded'])
  require(len(rs)==n,'record count '+key)
  require([int(x['step']) for x in rs]==list(range(1,n+1)),'ordered tasks '+key)
  require([Decimal(x['grade']) for x in rs]==[1]*a+[0]*(n-a) and n-a in (0,1),'first exit '+key)
  end=525 if r['event'] in {'provider limit','owner stop'} else a
  require((end==525)==(a==n),'censoring '+key)
  lengths.append([key,r['event'],a,end])
  cohorts[key]=rs
 require(sum(v[2] for v in lengths)==2153 and roles['included']==2163,'match counts')
 write('score_bounds.csv',['setting','stop','observed','possible_maximum_under_continuation'],lengths)
 arms=[r['arm'] for r in match]
 code={'cx62nu_nl':'A','cx62u_nl':'B','cx63nu_nl':'C','cx63u_nl':'D'}
 require(set(arms)==set(code),'matched arms')
 kmax=min(int(runs[a]['score']) for a in arms)
 require(kmax==333,'matched length')
 curves={}
 per=[]
 for ref in match:
  arm=ref['arm'];letter=code[arm];v=[(0,0)]
  for x in cohorts[arm][:kmax]:
   require(x['counts_complete']=='1' and x['observed_total']!='','token data '+arm)
   a,b=v[-1];se=ms(x['seconds']);nt=int(x['observed_total'])
   require(se>0 and nt>0,'positive resources')
   require(nt==sum(int(x[k] or 0) for k in ['main_input','main_output','helper_input','helper_output']),'token reconstruction')
   v.append((a+se,b+nt))
   per.append([letter,len(v)-1,se,nt,v[-1][0],v[-1][1]])
  require(v[-1]==(ms(ref['seconds']),int(ref['tokens'])),'endpoint '+arm)
  curves[letter]=v
 write('costs.csv',['setting','prefix','step_ms','step_tokens','prefix_ms','prefix_tokens'],per)
 fronts=[];supported=[];regions=[];points=[];ratios=[]
 for k in range(1,kmax+1):
  p={i:v[k] for i,v in curves.items()};points.append(p)
  front=nondominated(p);fronts.append(signature(front))
  opt=set()
  for i in p:
   r=region(p,i)
   if r is None:continue
   l,u=r
   if u is None or u>l:opt.add(i)
   regions.append([k,i,str(l),str(u) if u is not None else 'inf',f'{float(l):.9f}',f'{float(u):.9f}' if u is not None else 'inf'])
  require(opt and opt<=front,'convex envelope')
  supported.append(signature(opt))
  for j in ['B','D']:
   for i in ['A','C']:
    ti,ni=p[i];tj,nj=p[j]
    ratios.append([k,i,j,tj-ti,nj-ni,int(ti<=tj and ni<=nj and (ti,ni)!=(tj,nj))])
 write('frontiers.csv',['prefix','pareto','positive_width_optima'],[[k+1,u,v] for k,(u,v) in enumerate(zip(fronts,supported))])
 write('price_regions.csv',['prefix','setting','q_min_exact','q_max_exact','q_min','q_max'],regions)
 write('pair_deltas.csv',['prefix','solo','helper','helper_minus_solo_ms','helper_minus_solo_tokens','solo_dominates'],ratios)
 comparison={}
 for i,j in itertools.permutations(sorted(curves),2):
  dif=[(p[j][0]-p[i][0],p[j][1]-p[i][1]) for p in points]
  good=[t>=0 and n>=0 and (n>0 or t>0) for t,n in dif]
  start=1+max([k for k,g in enumerate(good,1) if not g] or [0])
  info={'count':sum(good),'suffix':start if start<=kmax else None,'last_margin':dif[-1]}
  if start<=kmax:
   info.update(min_suffix=[min(x) for x in zip(*dif[start-1:])])
  comparison[i+' over '+j]=info
 all_solo=[s for s,f in enumerate(fronts,1) if set(f.split('+'))&set('BD')]
 tail=max(all_solo+[0])+1
 suf=[p for p in points[tail-1:]]
 robust={}
 if suf:
  for j in 'BD':
   by=[]
   for k,p in enumerate(suf,tail):
    best=max((min(F(x-y,x+y) for x,y in zip(p[j],p[i])),i) for i in 'AC')
    by.append((best[0],k,best[1]))
   val,k,i=min(by)
   robust[j]={'strict_radius':str(val),'fraction':float(val),'binding_prefix':k,'witness':i}
 helper_steps={}
 for i,j in [('A','B'),('C','D')]:
  q=[(v[k][0]-v[k-1][0],v[k][1]-v[k-1][1]) for v in [curves[i],curves[j]] for k in range(1,kmax+1)]
  helper_steps[j]=dict(faster=sum(b[0]<a[0] for a,b in zip(q[:kmax],q[kmax:])),fewer_tokens=sum(b[1]<a[1] for a,b in zip(q[:kmax],q[kmax:])))
 out=dict(summary_rows=len(runs),roles=dict(roles),stops=dict(collections.Counter(z[1] for z in lengths)),settings={v:k for k,v in code.items()},matched_prefix=kmax,pareto=dict(collections.Counter(fronts)),price_supported=dict(collections.Counter(supported)),pareto_intervals=compress(fronts),supported_intervals=compress(supported),pairwise=comparison,tail_start=tail,robustness=robust,step_wins=helper_steps,final=points[-1])
 (output/'summary.json').write_text(json.dumps(out,indent=2,sort_keys=True)+'\n','utf8')
 print({k:out[k] for k in ('roles','pareto','price_supported','tail_start','robustness','step_wins','final')})
 print('intervals',out['pareto_intervals'][:25],out['pareto_intervals'][-3:])
 print('price',regions[-3:])
 print('pairs',{k:v for k,v in comparison.items() if k[0]=='A' or k[0]=='C' and k[-1]=='D'})
if __name__=='__main__':metrics()