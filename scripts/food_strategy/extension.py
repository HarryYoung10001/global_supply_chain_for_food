"""Unilateral checks, missing pure equilibria, dynamic re-planning, and propagation ledgers."""
from games import *
from variants import read_panel
import json

def support(pay,shape):
    """Look for a small balanced support; verify against ALL menu deviations."""
    A,B=(q.reshape(shape) for q in pay.T)
    m,n=shape
    def solve(a):
        d=a[1:]-a[0]
        z=np.vstack([np.ones(a.shape[1]), d/np.maximum(1e-13,abs(d).max(axis=1,keepdims=True))])
        try:v=np.linalg.solve(z,np.eye(len(z))[0])
        except np.linalg.LinAlgError:return
        if v.min()<=1e-10 or abs(v.sum()-1)>1e-10:return
        return v
    def available(a):
        return [i for i in range(len(a)) if not ((a<a[i]-1e-14).all(1)).any()]
    rows=available(A);cols=available(B.T)
    for k in range(2,min(len(rows),len(cols),4)+1):
        for ii in combinations(rows,k):
            for jj in combinations(cols,k):
                cells=np.ix_(ii,jj)
                y=solve(A[cells])
                if y is None: continue
                x=solve(B[cells].T)
                if x is None: continue
                rr=np.zeros(m);rr[list(ii)]=x;cc=np.zeros(n);cc[list(jj)]=y
                e=max(rr@A@cc-min(A@cc),rr@B@cc-min(rr@B))
                if e<=1.e-12:
                    return rr,cc,float(e)
    return None

def loss_path(l,ds,who):
    o=propagate(l,ds)
    return scores(l,ds,o,who),scores(l,ds,o),o

def best_weights(j,x,g,w,shape,dist,mode):
    sets,dep=bestsets(x,g,w,shape,j)
    ids=sets[mode]
    if len(ids):
        rep=pick(ids,dist)
        return np.arange(len(x))==rep,{},rep
    if mode!='NE': raise ValueError(mode)
    n=np.prod(shape)
    mix=support(x[:n,:,j],shape)
    if mix is None:return None,{},None
    rr,cc,e=mix
    return np.r_[np.outer(rr,cc).ravel(),0.,0.],dict(A_mix=json.dumps(rr.tolist()),B_mix=json.dumps(cc.tolist()),regret=e),-1

def next_year(l,d):
    """Stress envelope, NOT an estimated yield response."""
    return np.where(l.seed>1e-12,ratio(d,l.u)*l.harvest,0.)

def run(c):
    l=Layer(c).response()
    panel=read_panel(c)
    mixed=[]; paths=[]; seasons=[]; replan=[]; ledger=[]; check=[]; treatments=[];score_rows=[]
    main=pd.read_parquet(OUT/f'games_{c}.parquet')
    # Mechanism examples for independent reconstruction. Select maximum aggregate worsening
    # a posteriori within each stratum; reported as such, excluded from inferential claims.
    af=main.query("objective=='terminal' and regime=='NE' and solutions>0")
    selected=set()
    if c=='maize':
        # Also audit the cases discussed for the one-tonne and ten-tonne paired thresholds.
        selected.update(['maize_134_67_78','maize_62_67_180'])
    for _,sub in af.groupby('category'):
        for base in ['no','share']:
            eligible=sub[sub[base+'_lgain']>EPS]
            selected.add(eligible.nlargest(1,base+'_gharm').iloc[0]['case'])
    proposals=[]
    for r in panel.itertuples():
        m=Market(l,r.s,[r.i,r.j],r.x)
        z,data=records(l,m,metadata(l,r),keep=True)
        dr=data['first'];dn=data['nxt'];n=len(dr)-2
        g=dr+data['sale']
        ready=m.batch(g,np.full(len(g),.5*m.H))[0]
        meta=dict(case=r.case,category=r.category,crop=c,players='|'.join(l.codes[m.p]))
        future=np.repeat(dn,T-1,0)
        for j,ob in enumerate(OBJ):
            for regime in ('NE','joint','global','share','no','limited'):
                w,mi,b=best_weights(j,data['x'],data['group'],data['world'],data['shape'],data['dist'],regime)
                if w is None:
                    mixed.append(dict(**meta,objective=ob,status='unresolved'))
                    continue
                d0=w@dr
                path=np.concatenate([d0[None],future])
                h,y,o=loss_path(l,path,m.p)
                val=h[:,j].mean();world=y[:,j].mean()
                assert abs(val-w@data['group'][:,j])<1.e-11 and abs(world-w@data['world'][:,j])<1.e-11
                key=dict(**meta,objective=ob,regime=regime,rep=b)
                if mi:
                    v=dict(**key,status='mixed',**mi,local=val,g=world)
                    for ref,ix in [('no',n),('share',0)]:
                        v[ref+'_lgain']=data['group'][ix,j]-val
                        v[ref+'_gharm']=world-data['world'][ix,j]
                        v[ref+'_rep']=v[ref+'_lgain']>EPS and v[ref+'_gharm']>EPS
                    mixed.append(v)
                paths.append(dict(**key,local=val,g=world,local_peak=h[:,j].max(),world_peak=y[:,j].max(),
                    local_last=h[-1,j],world_last=y[-1,j],global_raw_t=path.sum()/T,local_raw_t=path[:,m.p].sum()/T,
                    global_terminal_t=o[:,-1,:].sum()/T,local_terminal_t=o[:,-1,m.p].sum()/T))
                ny=next_year(l,path.mean(0))
                seasons.append(dict(**key,seed_short_t=(l.seed*path.mean(0)).sum(),
                                harvest_at_0=0.,harvest_at_025=ny.sum()*.25,harvest_at_1=ny.sum(),
                                members_at_1=ny[m.p].sum(),others_at_1=ny.sum()-ny[m.p].sum()))
                if r.case in selected and ob=='terminal':
                    direct=l.direct(path)
                    err=abs(o-direct).max()
                    assert np.allclose(o,direct,atol=1.e-6,rtol=1.e-10)
                    stock=0.
                    for t in range(T):
                        u=w if t==0 else np.r_[1.,np.zeros(len(w)-1)]
                        req=np.einsum('p,psi->si',u,data['r'])
                        v=np.einsum('p,psi->si',u,data['v'])
                        sold=u@g-path[t]
                        diverted=u@data['lost']
                        assert abs(sold.sum()+path[t].sum()-m.H)<1e-6
                        if b>=0:
                            gg,_,_=m.clear(req[None])
                            raw,en,ss=m.batch(gg,np.array([stock]))
                            np.testing.assert_allclose(raw[0],path[t],atol=1.e-7)
                            assert abs(en[0]-(stock+path[t].sum()))<1.e-6
                        stock+=path[t].sum()
                        for i in range(l.N):
                            ledger.append(dict(**key,t=t+1,iso=l.codes[i],buyer=i in m.p,raw_gap=path[t,i]/T,
                                blocked=(m.d[list(m.p).index(i)]/T if i in m.p else 0),
                                displaced=diverted[i]/T,resale=sold[i]/T,terminal_gap=o[t,-1,i]/T,
                                stock=(stock/T if i==r.s else 0),**{f'production_{s}':o[t,k,i]/T for k,s in enumerate(l.chain)}))
                        if t<2:
                            for dest in range(2):
                                for ii,source in enumerate(m.active):
                                    if req[source,dest]>0:
                                        proposals.append(dict(**key,t=t+1,seller=l.codes[source],buyer=l.codes[m.p[dest]],
                                            requested=req[source,dest]/T,received=v[ii,dest]/T,capacity=m.b[source]/T))
                    check.append(dict(**key,direct_err=err,end_t=stock/T))
        # Reoptimization at each batch: previous output losses are additive constants.
        # From batch 2 the available supply always covers all eligible resale.
        rolling={(j,mode):[] for j in range(3) for mode in ['NE','joint','global']}
        mix_count={key:0 for key in rolling}
        for t in range(T):
            raw=ready if t else dr
            dd,oo=aggregate(l,raw,dn,T-t)
            xx,gg,ww=grade(l,dd,oo,m.p,'avg')
            for (j,regime),seq in rolling.items():
                w,mi,b=best_weights(j,xx,gg,ww,data['shape'],data['dist'],regime)
                if w is None:continue
                seq.append(w@raw)
                if mi:mix_count[(j,regime)]+=1
        for (j,regime),seq in rolling.items():
            entry=dict(**meta,objective=OBJ[j],regime=regime,solved=len(seq),mixed=mix_count[j,regime])
            if len(seq)==T:
                h,y,o=loss_path(l,np.asarray(seq),m.p)
                entry.update(local=h[:,j].mean(),g=y[:,j].mean(),terminal_t=o[:,-1].sum()/T)
            replan.append(entry)
    for name,arr in [('mixed',mixed),('paths',paths),('next',seasons),('rolling',replan),('direct',check),('orders',proposals)]:
        save(arr,name+'_'+c+'.csv')
    save(ledger,'ledger_'+c+'.parquet')
    print(c,len(mixed),sum(x['status']=='mixed' for x in mixed),'mixed, replan failed',sum(x['solved']!=T for x in replan),'direct',len(check),flush=True)
if __name__=='__main__':
    for c in CROPS:run(c)

