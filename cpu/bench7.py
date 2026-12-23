from direct7 import *
for q in read(DATA/'processed/dev.jsonl')[:2]:
 for mode in ('M0','M1','M2','M3','M4','M5'):
    query,visible=__import__('src.retrieval.dataset',fromlist=['public_input']).public_input(q,read(DATA/'corpus/geo.jsonl'))
    r=run(query['question'],mode,client=Client(),docs=visible if q['exclude'] or q['inject'] else None)
    print(mode,q['id'],r['elapsed_s'],r['answer'],flush=True)
p.stdin.close();p.wait()
