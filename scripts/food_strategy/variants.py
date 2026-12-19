"""Prespecified contrasts; objective choice, participation, horizon, and finer action menus."""
from games import *
import time
def read_panel(c):
    df=pd.read_csv(OUT/f'pairs_{c}.csv',keep_default_na=False)
    return df[df['sample']].sort_values("case")
def more_players(l,r):
    # Preserve initial shocks and identities. Change only which buyers make strategic choices.
    p=[r.i,r.j]
    s,x=r.s,r.x
    q=l.q
    valid=l.valid&(q[s]>=10000)&(q[x]>0)&((q.sum(0)-q[x]-q[s])>.1*q[s])
    valid[p+[s,x]]=False
    z=np.where(valid)[0]
    z=z[np.argsort(-np.minimum(q[s,z]*.2,q[x,z]*.1))]
    if len(z)<2:return
    group=p+list(z[:2])
    m=Market(l,s,group,x)
    # Retain actual alternatives and sufficient contestability under the new protection mask.
    cap=np.minimum(m.d[None],m.cap)
    if (cap[x]<.01*m.d.min()).any() or cap[x].sum()<=m.b[x] or (cap.sum(0)-cap[x]<.05*m.d).any():return
    return group

def run(c):
    t=time.time()
    l=Layer(c).response()
    panel=read_panel(c)
    # Full paired sensitivity vs. principal 3 x 3 two-dimensional menu.
    for name,kwargs in [('fine',dict(k=5)),('four',dict(h=4)),('six',dict(h=6)),('weak',dict(method='weak')),
                     ('geo',dict(method='geo')),('late',dict(method='late')),('country',dict(method='country')),
                     ('history',dict(history=True)),('frozen',dict(release=False)),('free',dict(fresh=1.)),
                     ('pulse',dict(pulse=True)),('equal',{}),('low',dict(cut=.1)),('high',dict(cut=.3))]:
        ans=[]
        for r in panel.itertuples():
            kw=kwargs.copy()
            if name=='equal':
                # 1000 tonnes each in annual rates; eligibility threshold is 10,000.
                kw['cut']=1000/l.q[r.s,[r.i,r.j]]
            z=solve(l,r,variant=name,**kw)
            ans.extend(z)
        save(ans,f'{c}_{name}.parquet')
        print(c,name,len(ans),round(time.time()-t,2),flush=True)
    ans=[];eligible=[]
    for r in panel[panel.category=='tight'].itertuples():
        group=more_players(l,r)
        if group is None: continue
        eligible.append((r,group))
    pick_idx=set(np.linspace(0,len(eligible)-1,min(len(eligible),24),dtype=int))
    roster=[]
    for idx,(r,p) in enumerate(eligible):
        roster.append(dict(case=r.case,order='|'.join(l.codes[p]),included=idx in pick_idx))
        if idx not in pick_idx:continue
        for order,players in [('forward',p),('reverse',p[:2]+p[2:][::-1])]:
            m=Market(l,r.s,players,r.x)
            for a in ([2,3,4] if order=='forward' else [3]):
                ans+=records(l,m,metadata(l,r),a=a,k=2,variant=order)
    save(roster,f'multi_sample_{c}.csv')
    save(ans,f'multi_{c}.parquet')
    print('multi',c,len(eligible),len(ans),time.time()-t,flush=True)

if __name__=='__main__':
    run(sys.argv[1])

