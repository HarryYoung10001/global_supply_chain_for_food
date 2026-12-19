"""Exact finite-menu Nash and constrained planner comparisons on the full network."""
from season import *
from itertools import product
from functools import lru_cache
OBJ=['raw','prod','terminal']
EPS=1e-10
@lru_cache(40)
def coeff(l,h):
    k=l.K[:h]
    return k.sum(0)/h, np.einsum('t,t...->...',np.arange(h-1,-1,-1),k)/h

def aggregate(l,d,n,h=T):
    # Returns loss in annual-rate units (sum of h physical tranches if h=T).
    A,B=coeff(l,h)
    return (d+(h-1)*n)/h,(d@A.reshape(-1,l.N).T+n@B.reshape(-1,l.N).T).reshape(len(d),-1,l.N)

def propagate(l,path):
    return np.stack([np.einsum('tsij,tj->si',l.K[:t+1],path[t::-1]) for t in range(len(path))])

def stage_score(stage,method):
    if method=='weak': return stage.max(1)
    if method=='geo': return 1-np.prod(np.clip(1-stage,0,1),1)**(1/stage.shape[1])
    if method=='late': return np.average(stage,axis=1,weights=2.**np.arange(stage.shape[1]))
    return stage.mean(1)

def scores(l,d,o,group=None,method='avg'):
    y=l.Y; v=l.V; u=l.u
    if group is not None:
        d=d[:,group]; o=o[:,:,group];y=y[:,group];v=v[group];u=u[group]
    if method=='country':
        stages=ratio(o[:,:-1],y).sum(-1)/(y>1e-10).sum(1)
    else:
        stages=ratio(o[:,:-1].sum(2),y.sum(1))
    return np.column_stack((d.sum(1)/u.sum(),stage_score(stages,method),o[:,-1].sum(1)/v.sum()))

def profiles(m,k,a):
    menus=[]; names=[]
    for i in range(a):
        z,n=m.choices(i,k)
        menus.append(z);names.append(n)
    shape=tuple(map(len,menus))
    coords=np.indices(shape).reshape(a,-1).T
    # Non-autonomous customers keep their single share-based request in every comparison.
    r=np.broadcast_to(m.auto,(len(coords)+2,*m.auto.shape)).copy()
    for i,z in enumerate(menus):r[:-2,:,i]=z[coords[:,i]]
    r[-2,:,:a]=0
    r[-1,:,:a]=m.local[:,:a]
    distance=(abs(r[:-2,:,:a]-m.auto[None,:,:a]).sum(1)/m.d[:a]).sum(1)
    return shape,coords,r,distance,names

def bestsets(values,group,world,shape,focus):
    # All unilateral action changes in declared menus. Players minimize loss.
    n=np.prod(shape)
    dep=np.zeros(n)
    for i in range(len(shape)):
        q=values[:n,i,focus].reshape(shape)
        dep=np.maximum(dep,(q-q.min(i,keepdims=True)).ravel())
    sets={'NE':np.flatnonzero(dep<=EPS)}
    for key,g in [('joint',group),('global',world)]:
        v=g[:n,focus]; sets[key]=np.flatnonzero(v<=v.min()+1.e-14)
    sets.update(no=np.array([n]),share=np.array([0]),limited=np.array([n+1]))
    return sets,dep

def pick(ids,dist):
    return int(ids[0] if len(ids)==1 else ids[dist[ids].argmin()])

def grade(l,d,o,p,method):
    x=np.stack([ratio(d[:,p],l.u[p]),stage_score(ratio(o[:,:-1,p],l.Y[:,p]),method),
                ratio(o[:,-1,p],l.V[p])],-1)
    return x,scores(l,d,o,p,method),scores(l,d,o,None,method)

def records(l,m,meta,a=2,k=3,h=T,method='avg',keep=False,variant='main',continuation=0.,details=None):
    p=m.p[:a]
    codes=l.codes[p]
    shape,co,r,dist,labels=profiles(m,k,a)
    n=len(co)
    first,nxt,(lost,v,sale)=m.path(r)
    if continuation:
        # At t>=2 release covers the whole residual gap within the route capacities.
        g=first+sale
        first,_,sale=m.batch(g,np.full(len(g),continuation))
    d,o=aggregate(l,first,nxt,h)
    if np.min(o)<-1e-8 or np.min(l.Y-o[:,:-1])<-1e-5 or np.min(l.V-o[:,-1])<-1e-5:
        raise ArithmeticError('output bounds')
    x,group,world=grade(l,d,o,p,method)
    orig=scores(l,d,o,p[:2],method) if a>2 else group
    full=scores(l,d,o,m.p,method) if a<len(m.p) else group
    if method in ('geo','weak'):
        # Nonlinear stage aggregation is applied WITHIN each date.
        assert a==2 and len(m.p)==2
        x[:,:,1]=0;group[:,1]=0;world[:,1]=0
        carry=np.zeros_like(o[:1])
        for t in range(h):
            if t: carry+=(nxt@l.K[t-1].reshape(-1,l.N).T).reshape(1,-1,l.N)
            ot=(first@l.K[t].reshape(-1,l.N).T).reshape(len(d),-1,l.N)+carry
            xx,gg,ww=grade(l,first,ot,p,method)
            x[:,:,1]+=xx[:,:,1]/h
            group[:,1]+=gg[:,1]/h
            world[:,1]+=ww[:,1]/h
    ans=[]
    for j,ob in enumerate(OBJ):
        sets,regret=bestsets(x,group,world,shape,j)
        if details is not None:
            details[ob]=(sets,regret)
        for regime,ids in sets.items():
            key=dict(**meta,variant=variant,players='|'.join(codes),a=a,grid=k,h=h,
                     shock_t=m.H,n_hit=len(m.p),objective=ob,regime=regime,profiles=n,solutions=len(ids),
                     min_regret=regret.min(),eligible_PE=bool(len(sets['NE'])))
            if len(ids)==0:
                ans.append(key)
                continue
            b=pick(ids,dist)
            key.update(rep=b,regret=(regret[b] if b<n else np.nan),
                g=world[b,j],local=group[b,j],g_min=world[ids,j].min(),g_max=world[ids,j].max(),
                local_min=group[ids,j].min(),local_max=group[ids,j].max(),A=x[b,0,j],B=x[b,1,j],
                premium=world[b,j]-world[:n,j].min() if regime!='limited' else np.nan,
                poolgap=group[b,j]-group[:n,j].min() if regime!='limited' else np.nan,
                current_bought=v[b].sum(),resold=sale[b].sum(),stock1=(continuation+first[b].sum())/T,
                stock_end=(continuation+d[b].sum()*h)/T,first_impact=first[b].sum()/T,
                raw_t=d[b].sum(),raw_local_t=d[b,p].sum(),raw_other_t=d[b].sum()-d[b,p].sum(),
                terminal_t=o[b,-1].sum(),terminal_local_t=o[b,-1,p].sum(),terminal_other_t=o[b,-1].sum()-o[b,-1,p].sum(),
                order_X='|'.join(f'{z:.10g}' for z in r[b,m.x,:a]),order_total='|'.join(f'{z:.10g}' for z in r[b,:,:a].sum(0)))
            for idx,name in enumerate(OBJ):
                key['global_'+name]=world[b,idx];key['local_'+name]=group[b,idx]
                key['original_'+name]=orig[b,idx];key['hit_'+name]=full[b,idx]
            for base,bi in [('no',n),('share',0)]:
                impro=group[ids,j]<group[bi,j]-EPS
                harm=world[ids,j]>world[bi,j]+EPS
                good=world[ids,j]<world[bi,j]-EPS
                con=impro&harm
                key[base+'_all']=bool(con.all());key[base+'_any']=bool(con.any())
                key[base+'_rep']=bool(group[b,j]<group[bi,j]-EPS and world[b,j]>world[bi,j]+EPS)
                key[base+'_jointgain']=bool((impro&good).all())
                key[base+'_lgain']=group[bi,j]-group[b,j]
                key[base+'_gharm']=world[b,j]-world[bi,j]
                key[base+'_unanimous']=bool((harm & (x[ids,:,j]<x[bi,:,j]-EPS).all(1)).all())
            ans.append(key)
    if keep:
        return ans,dict(r=r,first=first,nxt=nxt,lost=lost,v=v,sale=sale,shape=shape,d=d,o=o,
                         x=x,group=group,world=world,co=co,dist=dist,labels=labels)
    return ans

def metadata(l,r):
    return dict(crop=l.crop,case=r.case,source=r.source,shared=r.shared,category=r.category,
                tension=r.tension,source_id=r.s,x_id=r.x)
def solve(l,r,variant='main',k=3,h=T,method='avg',**kwargs):
    m=Market(l,r.s,[r.i,r.j],r.x,**kwargs)
    return records(l,m,metadata(l,r),2,k,h,method,variant=variant)

def select_panel(df):
    # All tight pairs plus equal number of slack cases sampled before looking at losses.
    z=df[df.category=='tight']
    controls=df[df.category=='slack'].sample(n=len(z),random_state=821)
    return pd.concat([z,controls]).sort_values('case')
def make_base(crop):
    import time
    t=time.perf_counter()
    l=Layer(crop).response()
    df=screen(l);use=select_panel(df)
    df['sample']=df.case.isin(use.case)
    save(df,'pairs_'+crop+'.csv')
    save([l.base],'accounts_'+crop+'.csv')
    full=[]
    for i,r in enumerate(use.itertuples()):
        full.extend(solve(l,r))
        if not i%100:print(crop,i,round(time.perf_counter()-t,1),flush=True)
    save(full,'games_'+crop+'.parquet')
    print(crop,'complete',len(full),time.perf_counter()-t,flush=True)
if __name__=='__main__':
    for crop in CROPS:make_base(crop)

