"""The two models, with fixed seeds so results can be repeated."""
import numpy as np
from lightgbm import LGBMClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler


def make_logistic(C):
    # log1p shrinks huge spenders so a few customers do not dominate.
    # Scaling puts all features on the same footing.
    return make_pipeline(
        FunctionTransformer(np.log1p, feature_names_out="one-to-one"),
        StandardScaler(),
        LogisticRegression(C=C, max_iter=1000),
    )


def make_lightgbm(num_leaves, n_estimators):
    # Small trees and a low learning rate, because we have only a few thousand rows.
    return LGBMClassifier(
        num_leaves=num_leaves,
        n_estimators=n_estimators,
        learning_rate=0.03,
        min_child_samples=50,
        random_state=42,
        n_jobs=4,
        deterministic=True,
        force_row_wise=True,
        verbose=-1,
    )
