"""Make the two panels from the prefix totals. No network or plotting library needed."""
from pathlib import Path
import csv, math
def figure(data,destination):
    rows={}
    with data.open(encoding='utf8') as f:
        for r in csv.DictReader(f):
            rows[int(r['prefix']),r['setting']]=int(r['prefix_ms']),int(r['prefix_tokens'])
    s=[r'\begin{figure}[ht]',r'\centering',r'\begin{tikzpicture}[x=1cm,y=1cm,font=\sffamily\scriptsize]']
    for xoff,label,rng,other,n,div,xticks,ytick in [
        (0,'Seconds, $B-A$',range(20,41),'B',0,1000,[20,25,30,35,40],50),
        (6.95,'Millions of tokens, $C-A$',range(30,334),'C',1,1e6,[30,100,175,247,319],.5)]:
        values={k:(rows[k,other][n]-rows[k,'A'][n])/div for k in rng}
        unit=ytick
        while math.ceil(max(values.values())/unit)-math.floor(min(values.values())/unit)>6:unit*=2
        high=math.ceil(max(values.values())/unit)
        low=math.floor(min(values.values())/unit)
        def xy(k,z):
            return f'({(k-rng[0])*5.55/(rng[-1]-rng[0]):.4f},{(z/unit-low)*2.75/(high-low):.4f})'
        s.append(r'\begin{scope}[xshift='+str(xoff)+'cm]')
        s.append(r'\node[anchor=west,text=ink,font=\sffamily\small\bfseries] at (-0.25,3.20){'+label+'};')
        for j in range(low,high+1):
            m=j*unit
            s.append(r'\draw['+('black' if not j else 'gray,very thin,dotted')+'] '+xy(rng[0],m)+' -- '+xy(rng[-1],m)+';')
            s.append(r'\node[left] at '+xy(rng[0],m)+' {$'+f'{m:g}'+'$};')
        for k in xticks:
            s.append(r'\node[below] at ('+f'{(k-rng[0])*5.55/(rng[-1]-rng[0]):.4f}'+',-0.08) {$'+str(k)+'$};')
        s.append(r'\node[below] at (2.775,-0.45){Tasks completed};')
        color='teal' if n==0 else 'rust'
        s.append(r'\draw['+color+',line width=0.82pt] plot coordinates {')
        s.extend(xy(k,z)for k,z in values.items())
        s.append('};')
        for k in ([29,30]if n==0 else [247,319]):
            s.append(r'\fill['+color+'] '+xy(k,values[k])+' circle(1.5pt);')
        s.append(r'\end{scope}')
    s.extend([r'\end{tikzpicture}',r'\caption{Differences from the first solo run. The left panel marks the last negative elapsed-time gap at 29 and the positive gap at 30. The right panel marks the two changes of sign in total token use after 30. Points represent consecutive integer prefix lengths.}',r'\label{fig:crossings}',r'\end{figure}'])
    destination.write_text('\n'.join(s)+'\n','utf8',newline='\n')
if __name__=='__main__':
    root=Path(__file__).resolve().parent
    figure(root/'results'/'costs.csv',root/'prefix-figure.tex')
