| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| doc3 | doc_to_dict_us | gating | 12 | 0.368 [0.359, 0.379] | 0.984 [0.967, 1.030] (n 12) |
| doc3 | json_list_us | control | 12 | 1.047 [0.936, 1.268] | 0.923 [0.757, 1.206] (n 12) |
| doc3 | result_to_dict_us | info | 12 | 0.485 [0.457, 0.504] | 0.990 [0.982, 1.005] (n 12) |
| doc3 | names_us | info | 12 | 0.387 [0.374, 0.393] | 0.978 [0.960, 1.015] (n 12) |
| doc12 | doc_to_dict_us | gating | 12 | 0.147 [0.141, 0.152] | 0.997 [0.985, 1.006] (n 12) |
| doc12 | json_list_us | control | 12 | 1.032 [0.923, 1.445] | 1.018 [0.864, 1.196] (n 12) |
| doc12 | result_to_dict_us | info | 12 | 0.247 [0.234, 0.249] | 0.997 [0.980, 1.012] (n 12) |
| doc12 | names_us | info | 12 | 0.164 [0.162, 0.165] | 0.996 [0.972, 1.013] (n 12) |
| iter100 | iter_dict_us | gating | 12 | 0.825 [0.746, 0.920] | 0.992 [0.957, 1.065] (n 12) |
| iter100 | json_list_us | control | 12 | 1.021 [0.794, 1.124] | 1.074 [0.911, 1.191] (n 12) |
| iter100 | iter_only_us | info | 12 | 0.951 [0.919, 1.055] | 1.028 [0.948, 1.087] (n 12) |
| iter10000 | iter_dict_us | gating | 11 | 0.478 [0.469, 0.493] | 0.992 [0.989, 1.017] (n 11) |
| iter10000 | json_list_us | control | 11 | 1.301 [1.116, 1.401] | 1.038 [0.834, 1.149] (n 11) |
| iter10000 | iter_only_us | info | 11 | 0.767 [0.757, 0.796] | 1.009 [0.991, 1.031] (n 11) |

gating wins (upper < 0.90): {('doc3', 'doc_to_dict_us'): True, ('doc12', 'doc_to_dict_us'): True, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): True}; gating worse (lower > 1.00): {('doc3', 'doc_to_dict_us'): False, ('doc12', 'doc_to_dict_us'): False, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): False}; control median within (0.95, 1.05): {('doc3', 'json_list_us'): True, ('doc12', 'json_list_us'): True, ('iter100', 'json_list_us'): True, ('iter10000', 'json_list_us'): False}; A/A out of band: ['doc3 json_list_us ZvA median 0.923', 'iter100 json_list_us ZvA median 1.074']
VERDICT: INVALID: the A/A control is not clean (doc3 json_list_us ZvA median 0.923; iter100 json_list_us ZvA median 1.074): rerun, report nothing
ok
