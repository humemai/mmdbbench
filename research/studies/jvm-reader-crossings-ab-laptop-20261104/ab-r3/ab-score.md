| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| doc3 | doc_to_dict_us | gating | 12 | 0.307 [0.303, 0.311] | 0.997 [0.964, 1.002] (n 12) |
| doc3 | conv_ctl_us | control | 12 | 0.996 [0.992, 0.997] | 1.001 [0.998, 1.003] (n 12) |
| doc3 | json_list_us | info | 12 | 1.046 [1.012, 1.067] | 1.014 [0.989, 1.048] (n 12) |
| doc3 | result_to_dict_us | info | 12 | 0.415 [0.411, 0.418] | 1.003 [0.991, 1.011] (n 12) |
| doc3 | names_us | info | 12 | 0.354 [0.350, 0.359] | 1.000 [0.964, 1.008] (n 12) |
| doc12 | doc_to_dict_us | gating | 12 | 0.133 [0.132, 0.135] | 1.000 [0.991, 1.005] (n 12) |
| doc12 | conv_ctl_us | control | 12 | 0.987 [0.981, 0.997] | 0.992 [0.989, 1.000] (n 12) |
| doc12 | json_list_us | info | 12 | 0.949 [0.919, 0.979] | 0.989 [0.958, 1.022] (n 12) |
| doc12 | result_to_dict_us | info | 12 | 0.215 [0.213, 0.217] | 1.003 [0.992, 1.005] (n 12) |
| doc12 | names_us | info | 12 | 0.151 [0.148, 0.152] | 0.996 [0.990, 1.011] (n 12) |
| iter100 | iter_dict_us | gating | 12 | 0.657 [0.649, 0.664] | 0.995 [0.976, 1.014] (n 12) |
| iter100 | conv_ctl_us | control | 12 | 0.993 [0.989, 1.006] | 1.002 [0.992, 1.007] (n 12) |
| iter100 | json_list_us | info | 12 | 0.970 [0.912, 1.067] | 1.019 [0.946, 1.039] (n 12) |
| iter100 | iter_only_us | info | 12 | 0.933 [0.895, 0.960] | 0.985 [0.965, 1.013] (n 12) |
| iter10000 | iter_dict_us | gating | 12 | 0.474 [0.454, 0.480] | 1.001 [0.992, 1.005] (n 12) |
| iter10000 | conv_ctl_us | control | 12 | 1.000 [0.994, 1.010] | 1.006 [0.995, 1.009] (n 12) |
| iter10000 | json_list_us | info | 12 | 0.948 [0.900, 0.993] | 0.960 [0.913, 1.047] (n 12) |
| iter10000 | iter_only_us | info | 12 | 0.760 [0.753, 0.777] | 0.987 [0.968, 1.019] (n 12) |

gating wins (upper < 0.90): {('doc3', 'doc_to_dict_us'): True, ('doc12', 'doc_to_dict_us'): True, ('iter100', 'iter_dict_us'): True, ('iter10000', 'iter_dict_us'): True}; gating worse (lower > 1.00): {('doc3', 'doc_to_dict_us'): False, ('doc12', 'doc_to_dict_us'): False, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): False}; control median within (0.95, 1.05): {('doc3', 'conv_ctl_us'): True, ('doc12', 'conv_ctl_us'): True, ('iter100', 'conv_ctl_us'): True, ('iter10000', 'conv_ctl_us'): True}; A/A out of band: []
VERDICT: SHIP: every gating interval is below 0.90 and every conv_ctl_us control median is within [0.95, 1.05]
ok
