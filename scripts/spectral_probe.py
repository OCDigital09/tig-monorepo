"""Spectral representation probe (Ring 255).

Question: does a CONTINUOUS-space representation (spectral embedding of the
hypergraph, rounded to k parts) reach a better cut than the incumbent solver?

Rationale: the incumbent survives 35.7M non-greedy discrete moves. If a different
REPRESENTATION produces a better partition, the wall is representation-specific.
If it does not, the incumbent is near-optimal across representations too.

Run offline in Python: if a representation cannot beat the incumbent here, it will
not beat it in Rust either. Minutes instead of a build cycle.
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

PATH = r"C:\Users\Brent\tig\hypergraph\.bench\instance_dump.STALE.bin"


def load(path):
    a = np.fromfile(path, dtype="<u4")
    n = int(a[0]); m = int(a[1]); p = 2
    he_off = a[p:p + m + 1].astype(np.int64); p += m + 1
    npins = int(he_off[m])
    he_nodes = a[p:p + npins].astype(np.int64); p += npins
    wt = a[p:p + n].astype(np.int64); p += n
    part = a[p:p + n].astype(np.int64); p += n
    return n, m, he_off, he_nodes, wt, part


def cut_count(he_off, he_nodes, part, m):
    owner = part[he_nodes]
    c = 0
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        if t > s and owner[s:t].min() != owner[s:t].max():
            c += 1
    return c


def main():
    n, m, he_off, he_nodes, wt, part = load(PATH)
    k = int(part.max()) + 1
    cap = int(np.ceil(1.03 * n / k))
    base = cut_count(he_off, he_nodes, part, m)
    print(f"instance: n={n} m={m} k={k} cap={cap}")
    print(f"INCUMBENT cut = {base}")

    # star expansion: connect every pair of pins within each hyperedge
    rows, cols = [], []
    for e in range(m):
        s, t = he_off[e], he_off[e + 1]
        pins = he_nodes[s:t]
        if len(pins) < 2:
            continue
        for i in range(len(pins)):
            for j in range(i + 1, len(pins)):
                rows.append(pins[i]); cols.append(pins[j])
                rows.append(pins[j]); cols.append(pins[i])
    print(f"affinity pairs: {len(rows)}")
    A = sp.csr_matrix((np.ones(len(rows), dtype=np.float64), (rows, cols)), shape=(n, n))
    A.data[:] = 1.0
    deg = np.asarray(A.sum(axis=1)).ravel()
    deg[deg == 0] = 1.0
    Dm = sp.diags(1.0 / np.sqrt(deg))
    L = sp.eye(n) - Dm @ A @ Dm          # normalized Laplacian
    print("computing eigenvectors...")
    vals, vecs = spla.eigsh(L, k=k, which="SM", maxiter=5000, tol=1e-4)
    print(f"eigenvalues: {np.round(vals[:6], 4)} ... {np.round(vals[-3:], 4)}")

    # round the embedding: k-means with k clusters
    X = vecs / np.maximum(np.linalg.norm(vecs, axis=1, keepdims=True), 1e-12)
    rng = np.random.default_rng(12345)
    idx = rng.choice(n, size=k, replace=False).tolist()
    C = X[idx].copy()
    for _ in range(60):
        dist = np.linalg.norm(X[:, None, :] - C[None, :, :], axis=2)
        lab = dist.argmin(axis=1)
        for j in range(k):
            sel = lab == j
            if sel.any():
                C[j] = X[sel].mean(axis=0)
    print("clusters assigned")

    # repair to satisfy the cap (move nodes out of over-full parts)
    lab = lab.astype(np.int64)
    sizes = np.bincount(lab, minlength=k)
    for j in range(k):
        while sizes[j] > cap:
            cand = np.where(lab == j)[0]
            v = int(cand[rng.integers(len(cand))])
            best, bestsz = -1, 1 << 30
            for t in range(k):
                if t != j and sizes[t] < bestsz:
                    bestsz = sizes[t]; best = t
            lab[v] = best
            sizes[j] -= 1; sizes[best] += 1
    print(f"repair done; feasible={bool((sizes>=1).all() and (sizes<=cap).all())} "
          f"min={sizes.min()} max={sizes.max()}")

    spec_cut = cut_count(he_off, he_nodes, lab, m)
    print(f"SPECTRAL cut = {spec_cut}")
    print(f"delta vs incumbent = {spec_cut - base:+d}  ({(spec_cut-base)/base*100:+.2f}%)")


main()
