import csv
import json
import os
import sys
import time
from pathlib import Path

import matplotlib
import numpy as np

matplotlib.use('Agg')
import matplotlib.pyplot as plt

sys.path.insert(0,str(Path(__file__).resolve().parent))
from run_forecast_pilot import forecast, grid, metrics

root=Path(__file__).resolve().parents[2]
out=Path(os.environ.get('MEI_UNEMPLOYMENT_VERTICAL_DIR') or root/'reports/ml/unemployment/vertical')
rows=list(csv.DictReader((out/'gold_chomage.csv').open(encoding='utf-8')))
a=[r for r in rows if r['category']=='Ensemble | National' and r['frequency']=='quarterly' and "tranches" in r['indicator_key']]
a.sort(key=lambda r:r['starts_on'])
assert len(a)==80 and len({r['starts_on'] for r in a})==80
assert all((int(r['starts_on'][:4])*4+(int(r['starts_on'][5:7])-1)//3)==2006*4+i for i,r in enumerate(a))
y=np.array([float(r['value']) for r in a])
labels=[r['starts_on'] for r in a]
results=[]
predictions=[]
for name in ['naive','sarima','ridge']:
    candidates=[]
    for params in grid(name,4,8):
        try:
            scores=[metrics(y[o:o+1],np.array(forecast(name,params,y[:o],1,4)),y[:o],4)['mae'] for o in range(48,68)]
            candidates.append((float(np.mean(scores)),params,scores))
        except Exception as e:
            print(name,params,type(e).__name__,str(e))
    if not candidates:
        continue
    val,params,scores=min(candidates,key=lambda x:x[0])
    start=time.perf_counter()
    pred=np.array([forecast(name,params,y[:o],1,4)[0] for o in range(68,80)])
    m=metrics(y[68:],pred,y[:68],4)
    results.append(dict(model=name,params=params,validation_mae=val,validation_std=float(np.std(scores)),test=m,seconds=time.perf_counter()-start))
    for i,v in enumerate(pred,68):
        predictions.append(dict(model=name,period=labels[i],actual=float(y[i]),prediction=float(v),residual=float(y[i]-v)))
    plt.plot(labels[68:],pred,label=name)
plt.plot(labels[68:],y[68:],label='observé',color='black')
plt.xticks(rotation=60)
plt.legend()
plt.tight_layout()
plt.savefig(out/'predictions.png')
plt.close()
for name in ['naive','sarima','ridge']:
    r=[r for r in predictions if r['model']==name]
    if r:
        plt.plot([x['period'] for x in r],[x['residual'] for x in r],label=name)
plt.axhline(0,color='black')
plt.xticks(rotation=60)
plt.legend()
plt.tight_layout()
plt.savefig(out/'residuals.png')
plt.close()
(out/'benchmark.json').write_text(json.dumps(dict(horizon=1,train='2006Q1–2017Q4',validation='2018Q1–2022Q4',test='2023Q1–2025Q4',protocol='expanding windows; parameters chosen on validation; test diagnostic only; no promotion',results=results),indent=2),encoding='utf-8')
with (out/'predictions.csv').open('w',newline='',encoding='utf-8') as f:
    w=csv.DictWriter(f,fieldnames=list(predictions[0]))
    w.writeheader()
    w.writerows(predictions)
print(json.dumps(results,indent=2))
