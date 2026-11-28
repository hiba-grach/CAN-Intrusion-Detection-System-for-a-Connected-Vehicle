# Model card

| Item | HCRL development model | Deployed bench model |
|---|---|---|
| File | ml/models/ids_tree.h | ml/models/ids_tree_bench.h |
| Features | 9 (see features_spec.md) | 9 |
| Window / gap | 100 ms / 100,000 us | __ ms / 500,000 us |
| Depth, nodes | __ , __ | __ , __ |
| Trained on | HCRL, bursts 0-59% | bench sessions S1+S2 (real recordings) |
| Tested on | HCRL, bursts 80-100% | bench session S3 |
| Test metrics | see ml/results/model_test_*.csv | see ml/results/bench_test_*.csv |
| Known limits | HCRL is easy; spoofing is a flood of identical frames | detects attack types seen in training only |
| Date, git commit | __ | __ |