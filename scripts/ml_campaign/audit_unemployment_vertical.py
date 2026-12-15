"""Audit read-only du domaine chômage dans le snapshot certifié."""
import csv
import json
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from app.ml_contract.core import GOLD_FACT_SHA256, GoldSnapshot

root=Path(__file__).resolve().parents[2]
# CI points these at the tests/fixtures/gold_sample snapshot; defaults are the DVC stage paths.
snapshot=Path(os.environ.get('MEI_GOLD_SNAPSHOT_DIR') or root/'data/mlops/gold_snapshot')
gold=GoldSnapshot(snapshot,os.environ.get('MEI_GOLD_SNAPSHOT_SHA256','').strip() or GOLD_FACT_SHA256)
build=gold.root/'build'
def dim(name,key):
    with (build/(name+'.csv')).open(encoding='utf-8-sig',newline='') as f:
        return {r[key]:r for r in csv.DictReader(f)}
p=dim('dim_period','period_key')
c=dim('dim_category','category_key')
g=dim('dim_geography','geography_key')
rows=[r for r in gold.iter_facts() if r['domain']=='HCP_Chomage']
gold_rows=rows
series=defaultdict(list)
for r in rows:
    r.update(frequency=p[r['period_key']]['frequency'],starts_on=p[r['period_key']]['starts_on'],category=c.get(r['category_key'],{}).get('label',''),geography=g.get(r['geography_key'],{}).get('label',''))
    series[(r['indicator_key'],r['frequency'],r['unit'],r['geography_key'],r['sector_key'],r['category_key'])].append(r)
profile=[]
for k,v in series.items():
    dates=sorted(r['starts_on'] for r in v)
    profile.append(dict(indicator=k[0],frequency=k[1],unit=k[2],geography=v[0]['geography'],category=v[0]['category'],rows=len(v),distinct_periods=len(set(dates)),start=dates[0],end=dates[-1]))
out=Path(os.environ.get('MEI_UNEMPLOYMENT_VERTICAL_DIR') or root/'reports/ml/unemployment/vertical')
out.mkdir(parents=True,exist_ok=True)
with (out/'series.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(profile[0]))
    w.writeheader()
    w.writerows(sorted(profile,key=lambda r:-r['rows']))
with (out/'gold_chomage.csv').open('w',encoding='utf-8',newline='') as f:
    w=csv.DictWriter(f,fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)
benchmark=[r for r in rows if r['category']=='Ensemble | National' and r['frequency']=='quarterly' and "tranches" in r['indicator_key']]
benchmark.sort(key=lambda r:r['starts_on'])
expected=[f'{year}-{month:02d}-01' for year in range(2006,2026) for month in (1,4,7,10)]
if len(benchmark)!=80 or [r['starts_on'] for r in benchmark]!=expected or len({r['indicator_key'] for r in benchmark})!=1:
    raise ValueError('Benchmark national quarterly unemployment series must contain exactly 80 homogeneous points (2006–2025)')
with (out/'benchmark_series.csv').open('w',encoding='utf-8',newline='') as f:
    fields=['period','value','indicator','category','frequency','unit']
    w=csv.DictWriter(f,fieldnames=fields)
    w.writeheader()
    w.writerows({'period':r['starts_on'],'value':r['value'],'indicator':r['indicator_key'],'category':r['category'],'frequency':r['frequency'],'unit':r['unit']} for r in benchmark)
summary=dict(source='certified CSV snapshot; PostgreSQL extraction BLOCKED',gold_sha256=gold.sha256,rows=len(rows),indicators=dict(Counter(r['indicator_key'] for r in rows)),frequencies=dict(Counter(r['frequency'] for r in rows)),units=dict(Counter(r['unit'] for r in rows)),geographies=dict(Counter(r['geography'] for r in rows)),missing_values=sum(not r['value'] for r in rows),series=len(profile),longest=sorted(profile,key=lambda r:-r['rows'])[:12])
(out/'eda.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=False,indent=2))
