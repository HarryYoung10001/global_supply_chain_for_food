"""Mechanism tests and independent consistency checks. Does not change archived inputs."""
from variants import *
from extension import best_weights,propagate
import json

def retry(m):
    # Additional reference: rematch among feasible existing suppliers, retaining the fixed rules.
    left=m.d.copy()
    cap=m.routes.copy()
    b=m.b.copy()
    given=np.zeros_like(cap)
    for t in range(500):
        rem=np.minimum(cap,b[:,None])
        req=np.stack([proportional(c,v,h) for c,v,h in zip(rem.T,m.q[:,m.p].T,left)],1)
        if req.sum()<1.e-7:break
        got=ration(req[None],np.broadcast_to(left,req.shape),b)[0]
        given+=got
        left=np.maximum(0,left-got.sum(0));cap=np.maximum(0,cap-got);b=np.maximum(0,b-got.sum(1))
    else: raise ArithmeticError('retry limit')
    g=given.sum(1)@m.distrib
    g[m.p]=left
    return m.batch(g[None],np.zeros(1))[0][0],t

def run(c):
    l=Layer(c).response()
    # Ex ante gains and losses of a 1-tonne first-delivery shortfall, relative to no buying.
    K=coeff(l,T)[0]
    metric=np.stack([np.ones(l.N)/(T*l.u.sum()),(K[:-1].sum(1)/l.Y.sum(1)[:,None]).mean(0),
                     K[-1].sum(0)/l.V.sum()])
    save(pd.DataFrame(dict(iso=l.codes,crop=c,weight_raw=metric[0],weight_prod=metric[1],
        weight_terminal=metric[2],terminal_t_per_t=metric[2]*T*l.V.sum(),raw_u=l.u,harvest=l.harvest,
        seed_share=l.seed,seed_input=l.seed*l.u)),f'weights_{c}.csv')
    diagnostics=[];details=[];example=[];errors=[]
    inp=read_panel(c)
    # Check response kernels against direct propagation under an extreme, simultaneous import loss.
    rng=np.random.default_rng(42)
    for u in [np.zeros((T,l.N)),rng.uniform(size=(T,l.N)),np.ones((T,l.N))]:
        a=u*l.q.sum(0)
        pred=propagate(l,a); ref=l.direct(a)
        errors.append(abs(pred-ref).max())
        np.testing.assert_allclose(pred,ref,rtol=1e-10,atol=1e-5)
    for r in inp.itertuples():
        m=Market(l,r.s,[r.i,r.j],r.x)
        rows,z=records(l,m,metadata(l,r),keep=True)
        nx=len(z['co'])
        # Finer deviation: hold the opponent's original bid, test a single 5x5 menu at a time.
        coarse=[m.choices(i,3)[0] for i in range(2)]
        fine=[m.choices(i,5)[0] for i in range(2)]
        for u,v in zip(coarse,fine):
            assert all(np.any(abs(v-b).max(1)<=1e-6) for b in u)
        repeat,reps=retry(m)
        A,B=coeff(l,T)
        kg=metric
        repeat_g=kg@(repeat-z['first'][0])
        for j,ob in enumerate(OBJ):
            x,y,w=z['x'],z['group'],z['world']
            group_mask=np.zeros(l.N);group_mask[m.p]=1
            if j==0:kl=group_mask/(T*l.u[m.p].sum())
            elif j==1:kl=(K[:-1,m.p,:].sum(1)/l.Y[:,m.p].sum(1)[:,None]).mean(0)
            else:kl=K[-1,m.p,:].sum(0)/l.V[m.p].sum()
            # Ex ante sufficient certificate: no delivery to any eligible participant
            # displaces higher-value uses (even ignoring all resale).
            filtered=m.distrib@kg[j]
            margin=max((filtered[s]-kg[j,i] for a,i in enumerate(m.p) for s in np.where(m.cap[:,a]>1e-9)[0]),default=0.)
            safe=margin<=1e-19
            changed=z['first']-z['first'][nx]
            np.testing.assert_allclose(changed@kg[j],w[:,j]-w[nx,j],atol=1e-12)
            np.testing.assert_allclose(changed@kl,y[:,j]-y[nx,j],atol=1e-12)
            if safe: assert (w[:nx,j]<=w[nx,j]+EPS).all()
            wt,mix,idx=best_weights(j,x,y,w,z['shape'],z['dist'],'NE')
            if wt is None:continue
            v=np.einsum('r,rsi->si',wt,z['v'])
            gain=kg[j,m.p]@v.sum(0)
            loss=kg[j]@(wt@z['lost'])
            back=kg[j]@(wt@z['sale'])
            delta=loss-back-gain
            assert abs(delta-(wt@w[:,j]-w[nx,j]))<1e-12
            gap=y[nx,j]-wt@y[:,j]
            reg=np.nan
            if idx>=0:
                gains=[]
                for i in range(2):
                    requests=np.broadcast_to(z['r'][idx],(len(fine[i]),*m.auto.shape)).copy()
                    requests[:,:,i]=fine[i]
                    new=m.first(requests)[0]
                    da,oa=aggregate(l,new,z['nxt'])
                    xx,_,_=grade(l,da,oa,m.p,'avg')
                    gains.append(x[idx,i,j]-xx[:,i,j].min())
                reg=max(gains)
            diagnostics.append(dict(case=r.case,crop=c,category=r.category,objective=ob,representative=idx,
                  safe=safe,max_margin=margin,recovered=gain,displaced=loss,rescued=back,net_harm=delta,
                  local_gain=gap,conflict=gap>EPS and delta>EPS,regret_finer=reg,retry_minus_share=repeat_g[j],iterations=reps,
                  contested=(abs(z['r'][:nx,:,0]+z['r'][:nx,:,1])-m.b[None]).max()>1.e-7,
                  contest_at_NE=bool(wt@np.any(z['r'].sum(2)>m.b[None]+1.e-7,axis=1)>.000001),
                  feasible_global_harm=bool((w[:nx,j]>w[nx,j]+EPS).any())))
            if j!=2:continue
            # Third country losses, with and without compensation. Per tonne, at the common ten-round window.
            for i in range(l.N):
                lost=float(wt@z['lost'][:,i]);sale=float(wt@z['sale'][:,i])
                if lost>1.e-6:details.append(dict(case=r.case,iso=l.codes[i],diverted_t=lost/T,sale_t=sale/T,
                        contribution_t=(lost-sale)*kg[j,i]*l.V.sum()))
            if r.case=='soy_131_110_182':
                for rec in rows:
                    if rec['objective']!='terminal':continue
                    i=rec['rep']
                    for q in range(2):
                        example.append(dict(policy=rec['regime'],iso=l.codes[m.p[q]],request=z['r'][i,:,q].sum()/T,
                            shared=z['r'][i,m.x,q]/T,received=z['v'][i,:,q].sum()/T,
                            terminal=z['o'][i,-1,m.p[q]],raw=z['d'][i,m.p[q]]))
    save(diagnostics,f'diagnostic_{c}.csv')
    save(details,f'displaced_{c}.parquet')
    if example:save(example,'case_orders.csv')
    print(c,'direct',errors,'count',len(diagnostics),flush=True)
    return dict(crop=c,max_full_error=max(errors),diagnostics=len(diagnostics))

def validate_outputs(c):
    data=pd.read_parquet(OUT/f'games_{c}.parquet')
    assert not data.duplicated(['case','objective','regime']).any()
    assert (data.groupby('case').size()==18).all()
    q=data[data.regime=='NE']
    e=q[q.solutions>0]
    assert (e.regret<=EPS).all()
    q2=pd.read_csv(OUT/f'mixed_{c}.csv')
    assert (q2.status=='mixed').all() and q2.regret.max()<=EPS
    assert len(q2)==len(q)-len(e)
    z=pd.read_csv(OUT/f'paths_{c}.csv')
    assert len(z)==len(data)
    df=z.merge(data,on=['case','objective','regime'],suffixes=('','_profile'))
    assert np.allclose(df.g,df.g_profile.fillna(df.g),atol=1e-12,rtol=1e-10)
    assert (data[data.regime.isin(['joint','global','NE','share','no'])].premium.dropna()>-1.e-12).all()
    assert q.query("objective=='raw'").no_any.sum()==0
    assert (data[data.regime=='limited'].premium.isna()).all()
    d=pd.read_parquet(OUT/f'ledger_{c}.parquet')
    assert (abs(d.raw_gap-d.blocked-d.displaced+d.resale).where(~d.buyer,0.)<=1e-7).all()
    totals=d.groupby(['case','regime','t']).sum(numeric_only=True)
    np.testing.assert_allclose(totals.raw_gap.groupby(level=[0,1]).cumsum(),totals.stock,atol=1e-6)
    assert (pd.read_csv(OUT/f'rolling_{c}.csv').solved==10).all()
    print(c,'profiles',len(data),'pure or mixed checked',len(q))
if __name__=='__main__':
    final=[]
    for c in CROPS:
        validate_outputs(c);final.append(run(c))
    (OUT/'kernel_checks.json').write_text(json.dumps(final,indent=2),encoding='utf8')

