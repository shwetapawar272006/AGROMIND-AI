"""
AgroMind AI — Portable Tabular ML Models & Evaluation Metrics
Provides pure-NumPy DecisionTreeClassifier, MulticlassLinearSVM, RidgeRegressor,
and standard classification/regression metrics so training and evaluation run identically
across Windows environments (including WDAC-restricted hosts) and Linux/Docker.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

import numpy as np


def compute_classification_metrics(y_true: np.ndarray, y_pred: np.ndarray, num_classes: int) -> Dict[str, Any]:
    y_true = np.asarray(y_true, dtype=int)
    y_pred = np.asarray(y_pred, dtype=int)
    cm = np.zeros((num_classes, num_classes), dtype=int)
    for t, p in zip(y_true, y_pred):
        if 0 <= t < num_classes and 0 <= p < num_classes:
            cm[t, p] += 1

    acc = float(np.mean(y_true == y_pred)) if len(y_true) > 0 else 0.0
    precisions, recalls, f1s = [], [], []
    for c in range(num_classes):
        tp = cm[c, c]
        fp = int(np.sum(cm[:, c]) - tp)
        fn = int(np.sum(cm[c, :]) - tp)
        prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
        rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) > 0 else 0.0
        precisions.append(prec)
        recalls.append(rec)
        f1s.append(f1)

    return {
        "accuracy": round(acc, 4),
        "precision_macro": round(float(np.mean(precisions)), 4),
        "recall_macro": round(float(np.mean(recalls)), 4),
        "f1_macro": round(float(np.mean(f1s)), 4),
        "confusion_matrix": cm.tolist(),
    }


def compute_regression_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    err = y_true - y_pred
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err ** 2)))
    ss_res = float(np.sum(err ** 2))
    ss_tot = float(np.sum((y_true - np.mean(y_true)) ** 2))
    r2 = 1.0 - (ss_res / ss_tot) if ss_tot > 1e-12 else 0.0
    nonzero = np.abs(y_true) > 1e-6
    mape = float(np.mean(np.abs(err[nonzero] / y_true[nonzero])) * 100.0) if np.any(nonzero) else 0.0
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mape_pct": round(mape, 2),
    }


@dataclass
class _TreeNode:
    feature_idx: Optional[int] = None
    threshold: Optional[float] = None
    left: Optional["_TreeNode"] = None
    right: Optional["_TreeNode"] = None
    probs: Optional[np.ndarray] = None


class NumpyDecisionTreeClassifier:
    """CART Gini Decision Tree classifier implemented in vectorized NumPy."""

    def __init__(self, max_depth: int = 12, min_samples_split: int = 4) -> None:
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.num_classes = 0
        self.root: Optional[_TreeNode] = None

    def fit(self, X: np.ndarray, y: np.ndarray) -> "NumpyDecisionTreeClassifier":
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=int)
        self.num_classes = int(np.max(y)) + 1
        self.root = self._build(X, y, depth=0)
        return self

    def _gini(self, counts: np.ndarray, n: int) -> float:
        if n == 0:
            return 0.0
        p = counts / n
        return float(1.0 - np.sum(p * p))

    def _best_split(self, X: np.ndarray, y: np.ndarray) -> Tuple[Optional[int], Optional[float], float]:
        n, m = X.shape
        parent_counts = np.bincount(y, minlength=self.num_classes)
        best_gain = 0.0
        best_feat = None
        best_thresh = None
        parent_gini = self._gini(parent_counts, n)

        for feat in range(m):
            col = X[:, feat]
            order = np.argsort(col)
            col_s = col[order]
            y_s = y[order]

            left_counts = np.zeros(self.num_classes, dtype=float)
            right_counts = parent_counts.astype(float).copy()

            for i in range(0, n - 1):
                c = y_s[i]
                left_counts[c] += 1.0
                right_counts[c] -= 1.0
                if col_s[i] == col_s[i + 1]:
                    continue
                n_left = i + 1
                n_right = n - n_left
                if n_left < 2 or n_right < 2:
                    continue
                gini_split = (n_left / n) * self._gini(left_counts, n_left) + (n_right / n) * self._gini(right_counts, n_right)
                gain = parent_gini - gini_split
                if gain > best_gain:
                    best_gain = gain
                    best_feat = feat
                    best_thresh = float((col_s[i] + col_s[i + 1]) * 0.5)

        return best_feat, best_thresh, best_gain

    def _build(self, X: np.ndarray, y: np.ndarray, depth: int) -> _TreeNode:
        counts = np.bincount(y, minlength=self.num_classes).astype(float)
        probs = counts / max(1.0, float(np.sum(counts)))
        if depth >= self.max_depth or len(y) < self.min_samples_split or np.sum(counts > 0) <= 1:
            return _TreeNode(probs=probs)

        feat, thresh, gain = self._best_split(X, y)
        if feat is None or thresh is None or gain <= 1e-7:
            return _TreeNode(probs=probs)

        mask = X[:, feat] <= thresh
        if np.sum(mask) == 0 or np.sum(~mask) == 0:
            return _TreeNode(probs=probs)

        return _TreeNode(
            feature_idx=feat,
            threshold=thresh,
            left=self._build(X[mask], y[mask], depth + 1),
            right=self._build(X[~mask], y[~mask], depth + 1),
            probs=probs,
        )

    def _predict_row(self, row: np.ndarray, node: _TreeNode) -> np.ndarray:
        while node.feature_idx is not None and node.threshold is not None:
            if row[node.feature_idx] <= node.threshold:
                node = node.left  # type: ignore[assignment]
            else:
                node = node.right  # type: ignore[assignment]
        return node.probs  # type: ignore[return-value]

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        X = np.asarray(X, dtype=float)
        return np.vstack([self._predict_row(r, self.root) for r in X])  # type: ignore[arg-type]

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.argmax(self.predict_proba(X), axis=1)


class NumpyMulticlassSVM:
    """One-vs-Rest Support Vector Machine with RBF kernel approximation (Random Fourier Features) + hinge loss."""

    def __init__(self, n_components: int = 256, gamma: float = 0.25, lr: float = 0.05, epochs: int = 250, reg: float = 1e-3, seed: int = 42) -> None:
        self.n_components = n_components
        self.gamma = gamma
        self.lr = lr
        self.epochs = epochs
        self.reg = reg
        self.seed = seed
        self.mean_: Optional[np.ndarray] = None
        self.std_: Optional[np.ndarray] = None
        self.W_rff: Optional[np.ndarray] = None
        self.b_rff: Optional[np.ndarray] = None
        self.W: Optional[np.ndarray] = None
        self.b: Optional[np.ndarray] = None

    def _transform(self, X: np.ndarray) -> np.ndarray:
        Xs = (X - self.mean_) / self.std_  # type: ignore[operator]
        proj = Xs @ self.W_rff + self.b_rff  # type: ignore[operator]
        return np.sqrt(2.0 / self.n_components) * np.cos(proj)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "NumpyMulticlassSVM":
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=int)
        rng = np.random.default_rng(self.seed)

        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0) + 1e-6
        d = X.shape[1]
        self.W_rff = rng.normal(0.0, np.sqrt(2.0 * self.gamma), size=(d, self.n_components))
        self.b_rff = rng.uniform(0.0, 2.0 * np.pi, size=(self.n_components,))

        Z = self._transform(X)
        num_classes = int(np.max(y)) + 1
        self.W = np.zeros((self.n_components, num_classes), dtype=float)
        self.b = np.zeros(num_classes, dtype=float)

        n = Z.shape[0]
        Y_signed = -np.ones((n, num_classes), dtype=float)
        Y_signed[np.arange(n), y] = 1.0

        for epoch in range(self.epochs):
            step = self.lr / (1.0 + 0.01 * epoch)
            scores = Z @ self.W + self.b
            margins = Y_signed * scores
            active = (margins < 1.0).astype(float)
            grad_W = -(Z.T @ (active * Y_signed)) / n + self.reg * self.W
            grad_b = -np.mean(active * Y_signed, axis=0)
            self.W -= step * grad_W
            self.b -= step * grad_b

        return self

    def decision_function(self, X: np.ndarray) -> np.ndarray:
        Z = self._transform(np.asarray(X, dtype=float))
        return Z @ self.W + self.b  # type: ignore[operator]

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        logits = self.decision_function(X)
        logits = logits - np.max(logits, axis=1, keepdims=True)
        exps = np.exp(logits * 2.0)
        return exps / np.sum(exps, axis=1, keepdims=True)

    def predict(self, X: np.ndarray) -> np.ndarray:
        return np.argmax(self.decision_function(X), axis=1)


class NumpyRidgeRegressor:
    """Closed-form L2-regularized linear regression with standardization."""

    def __init__(self, alpha: float = 1.0) -> None:
        self.alpha = alpha
        self.mean_: Optional[np.ndarray] = None
        self.std_: Optional[np.ndarray] = None
        self.weights_: Optional[np.ndarray] = None
        self.bias_: float = 0.0

    def fit(self, X: np.ndarray, y: np.ndarray) -> "NumpyRidgeRegressor":
        X = np.asarray(X, dtype=float)
        y = np.asarray(y, dtype=float)
        self.mean_ = np.mean(X, axis=0)
        self.std_ = np.std(X, axis=0) + 1e-6
        Xs = (X - self.mean_) / self.std_
        self.bias_ = float(np.mean(y))
        yc = y - self.bias_
        d = Xs.shape[1]
        self.weights_ = np.linalg.solve(Xs.T @ Xs + self.alpha * np.eye(d), Xs.T @ yc)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        Xs = (np.asarray(X, dtype=float) - self.mean_) / self.std_  # type: ignore[operator]
        return Xs @ self.weights_ + self.bias_  # type: ignore[operator]
