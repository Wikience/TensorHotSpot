# (c) A. Trunina, R.A. Rodriges Zalipynis
from __future__ import annotations

import string

import numpy as np
from scipy.sparse.linalg import LinearOperator, svds


def contract(A, Xs):
    lc = string.ascii_lowercase[:len(Xs)]
    rule = "{},{}->{}".format(lc, ",".join(u + l for l, u in zip(lc, lc.upper())), lc.upper())
    return np.einsum(rule, A, *Xs)


class TensorCOO:

    def __init__(self, shape, inds, vals):
        assert len(inds) == len(shape) == 3 and len(vals) == len(inds[0])
        self.shape, self.inds, self.vals = shape, inds, vals

    @staticmethod
    def from_dense(A):
        nz = np.nonzero(A)
        return TensorCOO(A.shape, tuple(np.array(i, dtype=int) for i in nz), A[nz].astype(float))

    def to_dense(self):
        A = np.zeros(self.shape)
        A[self.inds] = self.vals
        return A


def _leading_left_singular_vectors(M, r):
    nrows, ncols = M.shape
    min_dim = min(nrows, ncols)
    k_req = max(1, min(r, min_dim - 1)) if min_dim > 1 else 0

    if k_req >= 1:
        v0 = np.random.default_rng(0).standard_normal(min_dim)
        op = LinearOperator((nrows, ncols), matvec=lambda x: M @ x, rmatvec=lambda y: M.T @ y, dtype=np.float64)
        U, s, _ = svds(op, k=k_req, which="LM", v0=v0)
        U = U[:, np.argsort(-s)]
        U = U * np.sign(U[np.abs(U).argmax(axis=0), np.arange(U.shape[1])])
    else:
        U = np.linalg.svd(M, full_matrices=False)[0][:, :r]

    if U.shape[1] < r:
        U = np.hstack([U, np.zeros((nrows, r - U.shape[1]))])

    return U[:, :r]


def _unfold(X, k):
    return np.moveaxis(X, k, 0).reshape(X.shape[k], -1)


def _project_except(X, Us, k):
    if k == 0:
        Y = np.einsum("itf,ta,fb->iab", X, Us[1], Us[2], optimize=True)
    elif k == 1:
        Y = np.einsum("itf,ia,fb->tab", X, Us[0], Us[2], optimize=True)
    else:
        Y = np.einsum("itf,ia,tb->fab", X, Us[0], Us[1], optimize=True)

    return Y.reshape(Y.shape[0], -1)


def core(X, Us):
    return np.einsum("itf,ia,tb,fc->abc", X, *Us, optimize=True)


def _dense(X):
    return X.to_dense() if isinstance(X, TensorCOO) else np.asarray(X, dtype=np.float64)


def hosvd(X, ranks):
    X = _dense(X)
    Us = tuple(_leading_left_singular_vectors(_unfold(X, k), r) for k, r in enumerate(ranks))
    return core(X, Us), Us


def hooi_sweep(X, Us):
    X = _dense(X)
    return tuple(_leading_left_singular_vectors(_project_except(X, Us, k), Us[k].shape[1]) for k in range(3))


def hooi(X, ranks, iters: int):
    X = _dense(X)
    _, Us = hosvd(X, ranks)
    for _ in range(iters):
        Us = hooi_sweep(X, Us)

    return core(X, Us), Us


def normalize_tensor(X):
    Xn = X.copy()
    for k in range(X.shape[2]):
        Xn[:, :, k] = (X[:, :, k] - X[:, :, k].mean()) / (X[:, :, k].std() + 1e-9)

    return Xn


def relative_error(X, G, Us):
    X = _dense(X)
    return float(np.linalg.norm(X - contract(G, Us)) / (np.linalg.norm(X) + 1e-9))


def compression_ratio(shape, ranks):
    return float(np.prod(shape) / (np.prod(ranks) + sum(n * r for n, r in zip(shape, ranks))))
