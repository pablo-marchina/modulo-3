| model                     | role      | configuration                                 |   cv_test_mae |   cv_event_count_mae |   cv_poisson_deviance |   cv_mae_std |   train_validation_gap |
|:--------------------------|:----------|:----------------------------------------------|--------------:|---------------------:|----------------------:|-------------:|-----------------------:|
| stratified_rate_benchmark | benchmark | none (lookup table)                           |       1.10232 |             0.510946 |               14.1675 |     0.407141 |               0.769213 |
| hgb_poisson               | candidate | {"learning_rate": 0.05, "max_leaf_nodes": 31} |       1.10702 |             0.544194 |               12.0077 |     0.437254 |               0.745031 |
| poisson_regression        | candidate | {"alpha": 0.0001}                             |       1.13849 |             0.549318 |               12.1766 |     0.369423 |               0.637959 |
| decision_tree             | candidate | {"max_depth": 8, "min_samples_leaf": 20}      |       1.25409 |             0.70713  |               12.261  |     0.556957 |               0.889992 |
| random_forest             | candidate | {"max_depth": null, "min_samples_leaf": 20}   |       1.35029 |             0.731376 |               12.3407 |     0.386493 |               0.630513 |
| gradient_boosting         | candidate | {"learning_rate": 0.05, "max_depth": 3}       |       1.54074 |             0.798004 |               12.5306 |     0.335521 |               0.658426 |
