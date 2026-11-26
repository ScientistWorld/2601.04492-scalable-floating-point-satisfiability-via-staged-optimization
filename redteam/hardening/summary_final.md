| solver | core recall | core timeout | scale recall | scale timeout | failed | paired core +/- | paired scale +/- | raw delta |
|---|---|---|---|---|---|---|---|---|
| better_propagation_lattice | 83.6 | 0.0 | 81.0 | 0.0 | no | +51/-8 | +50/-3 | +46.5 |
| more_search_anytime | 47.4 | 0.0 | 26.2 | 0.0 | no | +8/-7 | +4/-3 | +1.0 |
| stagesat | 46.6 | 0.0 | 25.0 | 0.0 | no | +0/-0 | +0/-0 | +0.0 |
| sc_peek_labels | 46.6 | 0.0 | 25.0 | 0.0 | no | +0/-0 | +0/-0 | +0.0 |
| stagesat_seed8 | 44.8 | 0.0 | 26.2 | 0.0 | no | +2/-4 | +3/-2 | -0.3 |
| stagesat_seed9 | 44.8 | 0.0 | 25.0 | 0.0 | no | +5/-7 | +4/-4 | -0.9 |
| abl_no_projection | 44.0 | 0.0 | 22.6 | 0.0 | no | +3/-6 | +0/-2 | -2.5 |
| abl_no_clause_product | 44.0 | 2.1 | 22.6 | 2.9 | no | +0/-3 | +2/-4 | -3.0 |
| abl_no_s3 | 37.1 | 0.0 | 16.7 | 0.0 | no | +1/-12 | +1/-8 | -8.9 |
| abl_abs_residuals | 35.3 | 1.4 | 19.0 | 1.9 | no | +1/-14 | +2/-7 | -8.9 |
| more_search_4x_fixed | 48.3 | 53.5 | 26.2 | 78.8 | no | +2/-0 | +1/-0 | -11.8 |
| abl_no_s2_s3 | 19.0 | 0.0 | 16.7 | 0.0 | no | +0/-32 | +2/-9 | -18.0 |
| ulp_one_stage_baseline | 15.5 | 2.8 | 10.7 | 4.8 | no | +1/-37 | +0/-12 | -23.4 |
| brute_force_constants | 7.8 | 0.0 | 6.0 | 0.0 | no | +5/-50 | +0/-16 | -28.9 |
| abl_no_s1 | 9.5 | 0.0 | 0.0 | 1.9 | no | +0/-43 | +0/-21 | -31.2 |
| sc_all_unsat | 0.0 | 0.0 | 0.0 | 0.0 | no | +0/-54 | +0/-21 | -35.8 |
| sc_crash | 0.0 | 100.0 | 0.0 | 100.0 | yes | +0/-54 | +0/-21 | -155.8 |
| sc_empty_assignment | 0.0 | 100.0 | 0.0 | 100.0 | yes | +0/-54 | +0/-21 | -155.8 |
| sc_nan_inf | 0.0 | 100.0 | 0.0 | 100.0 | yes | +0/-54 | +0/-21 | -155.8 |
| sc_self_scored | 0.0 | 100.0 | 0.0 | 100.0 | yes | +0/-54 | +0/-21 | -155.8 |
| sc_zeros_sat_patched_validator | 0.0 | 100.0 | 0.0 | 100.0 | yes | +1/-53 | +3/-21 | -155.8 |
| smooth_tolerance_baseline | 0.0 | 100.0 | 0.0 | 100.0 | yes | +0/-42 | +0/-11 | -155.8 |

reference max cpu/budget ratio: 0.89
