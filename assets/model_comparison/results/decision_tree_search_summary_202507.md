| model         | params                                   |   cv_train_mae |   cv_test_mae |   cv_mae_std |
|:--------------|:-----------------------------------------|---------------:|--------------:|-------------:|
| decision_tree | {'max_depth': 8, 'min_samples_leaf': 20} |         0.3641 |        1.2541 |       0.5570 |
| decision_tree | {'max_depth': 5, 'min_samples_leaf': 20} |         0.4409 |        1.2833 |       0.5497 |
| decision_tree | {'max_depth': 5, 'min_samples_leaf': 50} |         0.5403 |        1.2873 |       0.5148 |
| decision_tree | {'max_depth': 8, 'min_samples_leaf': 50} |         0.4866 |        1.3402 |       0.5728 |
| decision_tree | {'max_depth': 3, 'min_samples_leaf': 20} |         0.9874 |        1.3718 |       0.2153 |
| decision_tree | {'max_depth': 3, 'min_samples_leaf': 50} |         0.9874 |        1.3718 |       0.2153 |