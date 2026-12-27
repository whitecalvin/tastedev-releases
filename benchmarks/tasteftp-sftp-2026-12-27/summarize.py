"""results.jsonl 의 측정 회차(label = measure)를 방향 · 묶음 · 제품별 중앙값과 범위로 모은다."""
import json,statistics as st,sys
rows=[json.loads(l) for l in open(sys.argv[1] if len(sys.argv)>1 else 'results.jsonl',encoding='utf-8')]
bad=[r for r in rows if not r.get('seconds') or r.get('mismatches') or r.get('exitCode',0)]
print('회차',len(rows),'측정',sum(r['label']=='measure' for r in rows),'실패 · 불일치',len(bad))
for d in('download','upload'):
  for s in('big','small'):
    print('\n',d,s)
    for a in('tasteftp','filezilla','winscp','cyberduck'):
      x=[r for r in rows if (r['label'],r['direction'],r['dataset'],r['app'])==('measure',d,s,a)]
      v=[r['seconds'] for r in x if r.get('seconds')]
      if v: print(f"{a:10} n={len(v)} 중앙값 {st.median(v):7.2f} 범위 {min(v):.2f}~{max(v):.2f}  PC 사용률 {[r['pcBusyPercent'] for r in x]}  회차 {[round(i,1) for i in v]}")
