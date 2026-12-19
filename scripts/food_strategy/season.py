"""2013 domestic-input response kernels and one-batch order clearing.
Tonnage in the solver is an annual rate. The actual mass of a shipment is rate/T.
"""
import os, sys
from pathlib import Path
for k in ("OPENBLAS_NUM_THREADS","MKL_NUM_THREADS","OMP_NUM_THREADS"):
    os.environ[k]="1"
import numpy as np
import pandas as pd
from functools import lru_cache
from itertools import combinations
ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/"outputs"/"food_strategy"
OUT.mkdir(exist_ok=True,parents=True)
sys.path.insert(0,str(ROOT/"scripts"/"food"))
from network_model import Network
T=10
CROPS={"maize":(51,[82,83],54),"soy":(106,[104,77,76],101)}
# Fixed harvested crops. Processing remains endogenous.
FARMS=[0,2,5,6,7,18,21,22,23,24,26,27,28,35,37,38,41,42,43,45,46,47,50,51,52,54,55,58,59,60,62,64,65,66,69,73,74,75,76,79,83,84,88,89,90,91,92,97,98,99,101,102,103,104,107,109,111,112,113,114,115,117]
def ratio(a,b):
    return np.divide(a,b,where=np.asarray(b)>1e-10,out=np.zeros(np.broadcast_shapes(np.shape(a),np.shape(b))))
def save(df,name):
    df=pd.DataFrame(df)
    if name.endswith(".parquet"):
        df.to_parquet(OUT/name,index=False,compression="zstd")
    else: df.to_csv(OUT/name,index=False,encoding="utf-8-sig")
@lru_cache(None)
def network():
    return Network()

class Layer:
    def __init__(self,crop):
        n=network()
        self.crop=crop
        self.j,self.chain,self.farm=CROPS[crop]
        self.codes=np.array(n.codes)
        self.N=N=len(n.areas)
        j=self.j
        s=slice(j,None,125)
        self.raw=np.arange(j,n.n_i,125)
        self.q=n.trade[s,s].toarray().T*(n.x0*n.exp)[s,None]
        self.exports=self.q.sum(1)
        self.u=(n.x0*(1-n.exp))[s]
        self.prod0=n.alpha@(n.nu@(n.x0*n.prod))+n.beta@np.ones(n.n_p)
        self.Y=np.stack([self.prod0[i::125] for i in self.chain])
        self.V=(n.x0*(1-n.exp))[self.chain[-1]::125]
        self.valid=(self.Y>1e-8).all(0)&(self.V>1e-8)&(self.u>1e-8)
        self.seed=ratio(n.nu[self.farm::118,s].diagonal()*n.prod[s],1-n.exp[s])
        self.harvest=self.prod0[s]
        self.residual=n.x0-self.prod0-n.stock-n.trade@(n.x0*n.exp)
        assert np.min(self.u-self.q.sum(0))>-1e-6
        np.testing.assert_allclose(self.exports,(n.x0*n.exp)[s],atol=1e-6,rtol=1e-11)
        assert np.min(n.prod)>-1e-12 and np.min(n.exp)>-1e-12
        self.banned=np.isin(np.arange(n.n_p)%118,FARMS)
        self.base=dict(crop=crop,N=N,products=n.n_i,processes=n.n_p,raw_U=self.u.sum(),
                       annual_Q=self.q.sum(),harvest=self.harvest.sum(),raw_fixed_balance=self.residual[s].sum(),
                       terminal_U=self.V.sum(),seed_input=(self.seed*self.u).sum(),seed_areas=int((self.seed>0).sum()),
                       origins=int((self.exports>0).sum()),buyers=int((self.q.sum(0)>0).sum()),
                       active_items=int(n.active_i.sum()),active_processes=int(n.active_p.sum()))
    def response(self):
        """Rows of K[lag] are output regions, columns are affected input regions."""
        n=network()
        N=self.N
        z=np.zeros((n.n_i,N))
        z[self.raw]=np.diag(ratio(1,1-n.exp[self.raw]))
        K=np.zeros((T,len(self.chain)+1,N,N))
        for lag in range(1,T):
            f=n.nu@(n.prod[:,None]*z)
            f[self.banned]=0
            prod=n.alpha@f
            z=prod+(n.trade@(n.exp[:,None]*z) if lag>1 else 0)
            assert abs(z[self.raw]).max()<1e-10
            for s,h in enumerate(self.chain): K[lag,s]=prod[h::125]
            K[lag,-1]=(1-n.exp[self.chain[-1]::125,None])*z[self.chain[-1]::125]
        assert K.min()>=-1e-10
        self.K=K
        return self
    def direct(self,raw):
        """Independent full-dimensional propagation for one path. No cached impulse matrices."""
        n=network()
        z=np.zeros_like(n.x0)
        out=[]
        for d in raw:
            f=n.nu@(n.prod*z)
            f[self.banned]=0
            y=n.alpha@f
            sent=n.exp*z
            sent[self.raw]=0.
            z=y+n.trade@sent
            assert abs(z[self.raw]).max()<1e-7
            z[self.raw]=ratio(d,1-n.exp[self.raw])
            assert np.min(self.prod0-y)>-1e-5
            assert np.min(n.x0-z)>-1e-5
            out.append(np.stack([y[h::125] for h in self.chain]+[(z*(1-n.exp))[self.chain[-1]::125]]))
        return np.array(out)

def screen(l,threshold=10000.):
    """Pre-outcome design. One origin; two separately hit buyers; public supply budgets."""
    q=l.q
    rows=[]
    for s,row in enumerate(q):
        for i,j in combinations(np.where(row>=threshold)[0],2):
            p=[i,j]
            u=q[:,p]
            d=.2*row[p]
            v=.1*np.maximum(0,l.exports-u.sum(1))
            w=np.minimum(np.minimum(v[:,None],u*.1),d)
            w[s]=0
            over=w.sum(1)-v
            score=np.minimum(w.min(1),over)
            spare=w.sum(0)-w
            ok=(spare>=.05*d).all(1)&(w.min(1)>.01*d.min())
            label='missing_stage'
            x=score.argmax()
            if l.valid[p].all():
                if not ok.any(): label='no_comparable_routes'
                else:
                    tight=ok&(score>.01*d.min())
                    slack=ok&(over<=1e-8)
                    if tight.any():
                        label='tight'
                        x=np.where(tight,score,-np.inf).argmax()
                    elif slack.any() and not (over>1e-7).any():
                        label='slack'
                        x=np.where(slack,w.min(1),-np.inf).argmax()
                    else: label='border'
            rows.append(dict(crop=l.crop,s=int(s),i=int(i),j=int(j),x=int(x),source=l.codes[s],
                      A=l.codes[i],B=l.codes[j],shared=l.codes[x],case=f"{l.crop}_{s}_{i}_{j}",
                      initial=d.sum(),minshock=d.min(),category=label,tension=over[x],
                      shared_budget=v[x],shared_cap_A=w[x,0],shared_cap_B=w[x,1],
                      alt_A=spare[x,0],alt_B=spare[x,1],ratio=ratio(over[x],d.min()).item()))
    return pd.DataFrame(rows)

def proportional(cap,w,total):
    """One buyer's split at published limits. No retry after actual allocation."""
    left=float(total)
    y=np.zeros_like(cap)
    for _ in range(len(w)+1):
        openw=np.where(cap-y>1e-9,w,0.)
        if left<=1e-8 or openw.sum()==0: break
        inc=np.minimum(cap-y,openw*(left/openw.sum()))
        y+=inc
        left-=inc.sum()
    return y

def ration(r,w,b):
    """Profiles x sellers x buyers. Weighted max-min with hard individual request caps."""
    a=r.copy()
    idx=np.flatnonzero(np.any(r.sum(-1)>b[None,:]+1e-9,axis=0))
    if len(idx):
        c=r[:,idx,:]
        y=np.zeros_like(c)
        for _ in range(r.shape[-1]+1):
            remaining=np.maximum(0,b[None,idx,None]-y.sum(2,keepdims=True))
            v=np.where(c-y>1e-9,w[None,idx,:],0.)
            y+=np.minimum(c-y,v*ratio(remaining,v.sum(2,keepdims=True)))
        a[:,idx,:]=y
    assert np.allclose(a.sum(-1),np.minimum(r.sum(-1),b[None]),atol=1e-6,rtol=1e-11)
    return a

class Market:
    def __init__(self,l,s,buyers,x,cut=.2,history=False,release=True,fresh=.5,route=.1,budget=.1,pulse=False):
        self.l=l
        self.s=int(s);self.x=int(x)
        self.p=p=np.array(buyers,int)
        self.q=q=l.q
        assert self.s not in p and self.x!=self.s and len(set(p))==len(p)
        self.d=d=q[s,p]*cut
        self.H=d.sum()
        assert (d>0).all() and (d<=q[s,p]+1e-7).all()
        pool=q.copy(); pool[:,p]=0;pool[s]=0
        self.pool=pool
        self.b=budget*pool.sum(1)
        self.routes=q[:,p]*route
        self.routes[s]=0
        self.cap=np.minimum(self.routes,self.b[:,None])
        self.weight=q[:,p] if history else np.broadcast_to(d,self.cap.shape)
        self.resale=q[s].copy()*route
        self.resale[p]=0
        self.distrib=ratio(pool,pool.sum(1)[:,None])
        self.auto=np.stack([proportional(c,v,h) for c,v,h in zip(self.cap.T,q[:,p].T,d)],1)
        self.local=np.stack([proportional(c,v,h) for c,v,h in zip(self.routes.T,q[:,p].T,d)],1)
        self.fresh=fresh; self.release=release; self.pulse=pulse
        self.active=np.where(self.routes.sum(1)>0)[0]
        self.xpos=np.where(self.active==x)[0][0]
    def choices(self,i,k):
        # Feasible aggregate orders on focal supplier and proportional basket of other routes.
        v=self.cap[:,i].copy()
        mx=min(v[self.x],self.d[i]);v[self.x]=0
        actions=[self.auto[:,i].copy()]
        labels=['share']
        for x in np.linspace(0,mx,k):
            m=min(v.sum(),self.d[i]-x)
            for y in np.linspace(0,m,k):
                a=proportional(v,self.q[:,self.p[i]],y);a[self.x]=x
                if not any(abs(a-b).max()<1e-6 for b in actions):
                    labels.append(f'{x:.8g}/{y:.8g}')
                    actions.append(a)
        return np.array(actions),labels
    def clear(self,orders,local=False):
        """Return new raw gaps before resale, outward diversions and rationing."""
        idx=self.active
        r=orders[:,idx]
        assert (r>=-1e-7).all() and (r<=self.routes[idx][None]+1e-6).all()
        assert (r.sum(1)<=self.d[None]+1e-6).all()
        v=ration(r,self.weight[idx],self.b[idx])
        lost=v.sum(2)@self.distrib[idx]
        g=lost.copy();g[:,self.p]=np.maximum(0,self.d[None]-v.sum(1))
        assert np.allclose(g.sum(1),self.H,atol=1e-6,rtol=1e-10)
        assert np.min(self.l.u-g)>-1e-6
        return g,lost,v
    def batch(self,g,stock):
        """Fixed sale priority to displaced customers. No redirected shipment can be resold."""
        available=self.H*self.fresh+(stock if self.release else 0.)
        eligible=np.minimum(g,self.resale[None])
        sale=eligible*np.minimum(1,ratio(available,eligible.sum(1)))[:,None]
        short=np.maximum(0,g-sale)
        end=stock+self.H-sale.sum(1)
        assert np.allclose(short.sum(1),end-stock,atol=1e-6,rtol=1e-11)
        return short,end,sale
    def first(self,r):
        g,lost,v=self.clear(r)
        d,end,sale=self.batch(g,np.zeros(len(r)))
        return d,end,(lost,v,sale)
    def path(self,r):
        d,end,extra=self.first(r)
        if self.pulse: nxt=np.zeros_like(d[:1])
        else:
            # fresh >= 1/2 guarantees sufficient old plus new salable stock after batch one.
            assert self.fresh>=.5
            g,_,_=self.clear(self.auto[None])
            nxt,_,_=self.batch(g,np.array([self.H*(1-self.fresh)]))
        return d,nxt,extra

