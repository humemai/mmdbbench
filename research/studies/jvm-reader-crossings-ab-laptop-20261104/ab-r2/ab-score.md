| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| doc3 | doc_to_dict_us | gating | 12 | 0.322 [0.312, 0.332] | 1.002 [0.949, 1.032] (n 12) |
| doc3 | json_list_us | control | 12 | 1.341 [1.219, 1.475] | 0.992 [0.931, 1.108] (n 12) |
| doc3 | result_to_dict_us | info | 12 | 0.437 [0.422, 0.452] | 1.001 [0.984, 1.008] (n 12) |
| doc3 | names_us | info | 12 | 0.364 [0.353, 0.368] | 1.001 [0.934, 1.033] (n 12) |
| doc12 | doc_to_dict_us | gating | 12 | 0.133 [0.132, 0.135] | 1.001 [0.997, 1.009] (n 11) |
| doc12 | json_list_us | control | 12 | 0.966 [0.931, 1.076] | 1.014 [0.976, 1.043] (n 11) |
| doc12 | result_to_dict_us | info | 12 | 0.213 [0.212, 0.216] | 1.004 [0.992, 1.019] (n 11) |
| doc12 | names_us | info | 12 | 0.152 [0.150, 0.153] | 1.006 [0.991, 1.015] (n 11) |
| iter100 | iter_dict_us | gating | 12 | 0.627 [0.610, 0.635] | 1.002 [0.984, 1.030] (n 12) |
| iter100 | json_list_us | control | 12 | 1.028 [0.984, 1.066] | 1.075 [1.037, 1.152] (n 12) |
| iter100 | iter_only_us | info | 12 | 0.898 [0.859, 0.948] | 1.016 [0.991, 1.073] (n 12) |
| iter10000 | iter_dict_us | gating | 12 | 0.467 [0.456, 0.472] | 0.999 [0.996, 1.009] (n 12) |
| iter10000 | json_list_us | control | 12 | 0.913 [0.848, 0.979] | 0.997 [0.919, 1.075] (n 12) |
| iter10000 | iter_only_us | info | 12 | 0.764 [0.755, 0.784] | 1.017 [1.007, 1.031] (n 12) |

gating wins (upper < 0.90): {('doc3', 'doc_to_dict_us'): True, ('doc12', 'doc_to_dict_us'): True, ('iter100', 'iter_dict_us'): True, ('iter10000', 'iter_dict_us'): True}; gating worse (lower > 1.00): {('doc3', 'doc_to_dict_us'): False, ('doc12', 'doc_to_dict_us'): False, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): False}; control median within (0.95, 1.05): {('doc3', 'json_list_us'): False, ('doc12', 'json_list_us'): True, ('iter100', 'json_list_us'): True, ('iter10000', 'json_list_us'): False}; A/A out of band: ['iter100 json_list_us ZvA median 1.075']
VERDICT: INVALID: the A/A control is not clean (iter100 json_list_us ZvA median 1.075): rerun, report nothing
ok
