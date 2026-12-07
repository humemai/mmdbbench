| unit | figure | role | BvA clean pairs | BvA B/A median [95% CI] | ZvA A/A median [CI] (n) |
|---|---|---|---|---|---|
| doc3 | doc_to_dict_us | gating | 1 | - | - (n 1) |
| doc3 | conv_ctl_us | control | 1 | - | - (n 1) |
| doc3 | json_list_us | info | 1 | - | - (n 1) |
| doc3 | result_to_dict_us | info | 1 | - | - (n 1) |
| doc3 | names_us | info | 1 | - | - (n 1) |
| doc12 | doc_to_dict_us | gating | 1 | - | - (n 1) |
| doc12 | conv_ctl_us | control | 1 | - | - (n 1) |
| doc12 | json_list_us | info | 1 | - | - (n 1) |
| doc12 | result_to_dict_us | info | 1 | - | - (n 1) |
| doc12 | names_us | info | 1 | - | - (n 1) |
| iter100 | iter_dict_us | gating | 1 | - | - (n 1) |
| iter100 | conv_ctl_us | control | 1 | - | - (n 1) |
| iter100 | json_list_us | info | 1 | - | - (n 1) |
| iter100 | iter_only_us | info | 1 | - | - (n 1) |
| iter10000 | iter_dict_us | gating | 1 | - | - (n 1) |
| iter10000 | conv_ctl_us | control | 1 | - | - (n 1) |
| iter10000 | json_list_us | info | 1 | - | - (n 1) |
| iter10000 | iter_only_us | info | 1 | - | - (n 1) |

gating wins (upper < 0.90): {('doc3', 'doc_to_dict_us'): False, ('doc12', 'doc_to_dict_us'): False, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): False}; gating worse (lower > 1.00): {('doc3', 'doc_to_dict_us'): False, ('doc12', 'doc_to_dict_us'): False, ('iter100', 'iter_dict_us'): False, ('iter10000', 'iter_dict_us'): False}; control median within (0.95, 1.05): {('doc3', 'conv_ctl_us'): False, ('doc12', 'conv_ctl_us'): False, ('iter100', 'conv_ctl_us'): False, ('iter10000', 'conv_ctl_us'): False}; A/A out of band: []
VERDICT: WEAK: fewer than 10 clean pairs on a deciding figure; more rounds or a rerun, never report
WEAK
