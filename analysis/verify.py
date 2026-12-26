# independent recompute in pandas, straight from raw files (no SQL reuse)
import pandas as pd, numpy as np, sys
d=sys.argv[1]
o=pd.read_csv(d+'/orders.csv'); raw=len(o)
utc=o.source_system.eq('legacy_pos')
t=pd.to_datetime(o.created_at.str[:19].str.replace('T',' '))
o['t']=t.where(~utc,t+pd.Timedelta('5h30min'))
o['c']=o.city.str.strip().str.lower().map({'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'})
assert o.c.notna().all()
k=o.drop_duplicates(['order_id','t','gmv','c','customer_id']); assert k.order_id.is_unique
k=k[~k.is_test]
ref=k[k.status=='REFUNDED']; ref=pd.Series(-ref.gmv.values,index=ref.order_id.str[:-2])
x=k[k.status=='DELIVERED'].copy(); x['r']=x.order_id.map(ref).fillna(0)
p=x[x.t>='2026-09-28'].copy(); p['n']=p.t.dt.hour<4
rc=pd.read_csv(d+'/cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
p['m']=.22*(p.gmv-p.discount)+p.delivery_fee-p.t.dt.hour.map(rc)-7
st=16*56*2300
print('q1',len(x)); print('q2',(p.groupby('c').gmv.sum()-p.groupby('c').r.sum()).sort_values(ascending=False).round(2).to_dict())
print('q3',p.n.mean()*100); print('q4',p.groupby('n').gmv.mean().to_dict()); print('q5',p.assign(o=p.delivered_minutes<=p.promised_minutes).groupby('n').o.mean().to_dict())
print('q6',(p[p.n].m.sum()-st)/p.n.sum(),p[~p.n].m.mean()); print('q7',((p[p.n].groupby('c').m.sum()-st/4)/p[p.n].groupby('c').size()).to_dict())
v=p[p.n].customer_id.value_counts(); print('q8',(v>=2).mean()*100)
g=p.groupby('n'); print('q9',(g.r.sum()/g.gmv.sum()).to_dict()); print('q10',raw-o.order_id.nunique(),'q11',utc.sum())
e=pd.read_csv(d+'/experiment_assignment.csv'); s=p[p.n].customer_id.map(e.set_index('customer_id').experiment_group).value_counts()/e.experiment_group.value_counts(); print('q12',s.to_dict(),s.free_delivery/s.control-1)
# sensitivity: refunds deducted from margin
for night in (True,False):
    q=p[p.n==night]; base=q.m.sum()-(st if night else 0)
    print('night' if night else 'day','full refund',(base-q.r.sum())/len(q),'refund at 22%',(base-.22*q.r.sum())/len(q))
cu=pd.read_csv(d+'/customers.csv').set_index('customer_id').city
print('order city != customer home city', (x.c!=x.customer_id.map(cu)).sum())
