"""A strictly nested extension when additional routes can be targeted individually."""
from variants import *
class Separate(Market):
    def choices(self,i,k):
        original,names=super().choices(i,k)
        actions=list(original)
        cap=self.cap[:,i].copy()
        cap[self.x]=0.
        y=np.argmax(cap)
        if cap[y]<1.e-9:return original,names
        ycap=cap[y];cap[y]=0.
        for u in np.linspace(0,min(self.cap[self.x,i],self.d[i]),k):
            for v in np.linspace(0,min(ycap,self.d[i]-u),k):
                for w in np.linspace(0,max(0,min(cap.sum(),self.d[i]-u-v)),k):
                    r=proportional(cap,self.q[:,self.p[i]],w)
                    r[self.x]=u;r[y]=v
                    if not any(abs(a-r).max()<1e-6 for a in actions):
                        actions.append(r)
                        names.append(f'{u:.8g}/{v:.8g}/{w:.8g}')
        return np.array(actions),names
def run(c):
    l=Layer(c).response()
    panel=read_panel(c)
    ans=[]
    for r in panel.itertuples():
        m=Separate(l,r.s,[r.i,r.j],r.x)
        ans.extend(records(l,m,metadata(l,r),variant='separate'))
    save(ans,c+'_separate.parquet')
    print('finished',c,flush=True)
if __name__=='__main__':
    for c in CROPS:run(c)

