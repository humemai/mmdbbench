import json,sys
for f in sys.argv[1:]:
    for l in open(f):
        r=json.loads(l)
        if r.get('workload')=='oltp': print(f.split('/')[-1],{k:str(v)[:30] for k,v in r.items() if k in('res_graph_delete_n','res_graph_delete_edges_n','res_graph_delete_digest','hop3f_iters','delete_ops','engine_version','error')})
