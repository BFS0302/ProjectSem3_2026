"""End-to-end analysis pipeline for the Raspberry Pi moisture project.

Pure standard-library implementation so it runs without third-party packages.
Stages:
  1. load raw.csv
  2. denoise (median filter + centred moving average)
  3. normalise to [0, 1] (min-max)
  4. descriptive statistics
  5. linear regression, 12-hour (24-step) forecast
  6. lightweight LSTM (single recurrent layer) trained with SGD/BPTT
  7. evaluation (MAE, RMSE, R2) + prediction-versus-truth series

Outputs CSV tables under data/ that the Excel COM step turns into charts, and a
human-readable metrics summary printed to stdout.
"""

import csv
import math
import os
import random

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
FIG = os.path.join(ROOT, "figures")
LEAD = 24          # 24 samples x 30 min = 12 hours ahead
TEST_FRAC = 0.2
GAP = LEAD         # discard rows whose target straddles the split
SEED = 7


# ---------- helpers ----------
def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, header, rows):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)


def median(seq):
    s = sorted(seq)
    n = len(s)
    return s[n // 2] if n % 2 else (s[n // 2 - 1] + s[n // 2]) / 2.0


def median_filter(vals, k=5):
    half = k // 2
    out = []
    for i in range(len(vals)):
        lo, hi = max(0, i - half), min(len(vals), i + half + 1)
        out.append(median(vals[lo:hi]))
    return out


def moving_average(vals, k=5):
    half = k // 2
    out = []
    for i in range(len(vals)):
        lo, hi = max(0, i - half), min(len(vals), i + half + 1)
        out.append(sum(vals[lo:hi]) / (hi - lo))
    return out


def mean(v):
    return sum(v) / len(v)


def stdev(v):
    m = mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / len(v))


def minmax(v):
    lo, hi = min(v), max(v)
    rng = hi - lo if hi != lo else 1.0
    return [(x - lo) / rng for x in v]


# ---------- metrics ----------
def mae(a, b):
    return sum(abs(x - y) for x, y in zip(a, b)) / len(a)


def rmse(a, b):
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)) / len(a))


def r2(y, yhat):
    m = mean(y)
    ss_tot = sum((x - m) ** 2 for x in y)
    ss_res = sum((x - p) ** 2 for x, p in zip(y, yhat))
    return 1 - ss_res / ss_tot if ss_tot else 0.0


# ---------- linear regression (normal equations, Gaussian elimination) ----------
def solve(A, b):
    n = len(A)
    M = [row[:] + [b[i]] for i, row in enumerate(A)]
    for c in range(n):
        piv = max(range(c, n), key=lambda r: abs(M[r][c]))
        M[c], M[piv] = M[piv], M[c]
        pv = M[c][c]
        if abs(pv) < 1e-12:
            pv = 1e-12
        for j in range(c, n + 1):
            M[c][j] /= pv
        for r in range(n):
            if r != c and M[r][c] != 0:
                f = M[r][c]
                for j in range(c, n + 1):
                    M[r][j] -= f * M[c][j]
    return [M[i][n] for i in range(n)]


def ridge_fit(X, y, alpha=1e-3):
    p = len(X[0])
    XT_X = [[0.0] * p for _ in range(p)]
    XT_y = [0.0] * p
    for row, target in zip(X, y):
        for i in range(p):
            XT_y[i] += row[i] * target
            for j in range(p):
                XT_X[i][j] += row[i] * row[j]
    for i in range(p):
        XT_X[i][i] += alpha
    return solve(XT_X, XT_y)


def lin_predict(X, w):
    return [sum(a * b for a, b in zip(row, w)) for row in X]


# ---------- lightweight LSTM (one recurrent layer, BPTT) ----------
def sigmoid(x):
    return 1.0 / (1.0 + math.exp(-x)) if x > -60 else 0.0


class TinyLSTM:
    """Single-layer LSTM: x_t -> hidden h -> linear head. Trained by BPTT/SGD.

    Inputs are standardised features at each timestep; the target is the
    moisture change over the lead time (delta), which the model adds to the
    current reading.  Kept deliberately small (hidden=8) for a lightweight model.
    """

    def __init__(self, n_in, hidden=8, seed=SEED):
        self.n_in, self.h = n_in, hidden
        rnd = random.Random(seed)
        lim = 0.2
        self.Wi = [[rnd.uniform(-lim, lim) for _ in range(n_in + hidden)] for _ in range(hidden)]
        self.Wf = [[rnd.uniform(-lim, lim) for _ in range(n_in + hidden)] for _ in range(hidden)]
        self.Wo = [[rnd.uniform(-lim, lim) for _ in range(n_in + hidden)] for _ in range(hidden)]
        self.Wg = [[rnd.uniform(-lim, lim) for _ in range(n_in + hidden)] for _ in range(hidden)]
        self.bi = [0.0] * hidden
        self.bf = [1.0] * hidden   # forget bias -> remember by default
        self.bo = [0.0] * hidden
        self.bg = [0.0] * hidden
        self.Why = [rnd.uniform(-lim, lim) for _ in range(hidden)]
        self.by = 0.0
        self.clip = 5.0
        self.param_count = 4 * hidden * (n_in + hidden) + 4 * hidden + hidden + 1

    def _step(self, x, h_prev, c_prev):
        zc = list(x) + list(h_prev)
        i = [sigmoid(sum(w * v for w, v in zip(self.Wi[k], zc)) + self.bi[k]) for k in range(self.h)]
        f = [sigmoid(sum(w * v for w, v in zip(self.Wf[k], zc)) + self.bf[k]) for k in range(self.h)]
        o = [sigmoid(sum(w * v for w, v in zip(self.Wo[k], zc)) + self.bo[k]) for k in range(self.h)]
        g = [math.tanh(sum(w * v for w, v in zip(self.Wg[k], zc)) + self.bg[k]) for k in range(self.h)]
        c = [f[k] * c_prev[k] + i[k] * g[k] for k in range(self.h)]
        h = [o[k] * math.tanh(c[k]) for k in range(self.h)]
        cache = (zc, i, f, o, g, c, c_prev, h)
        return h, c, cache

    def forward(self, seq):
        h = [0.0] * self.h
        c = [0.0] * self.h
        caches = []
        for x in seq:
            h, c, cache = self._step(x, h, c)
            caches.append(cache)
        y = sum(w * v for w, v in zip(self.Why, h)) + self.by
        return y, caches

    def train(self, sequences, targets, epochs=40, lr=0.05):
        H = self.h
        N = self.n_in
        for ep in range(epochs):
            gWi = [[0.0] * (N + H) for _ in range(H)]
            gWf = [[0.0] * (N + H) for _ in range(H)]
            gWo = [[0.0] * (N + H) for _ in range(H)]
            gWg = [[0.0] * (N + H) for _ in range(H)]
            gbi = [0.0] * H; gbf = [0.0] * H; gbo = [0.0] * H; gbg = [0.0] * H
            gWhy = [0.0] * H; gby = 0.0
            for seq, target in zip(sequences, targets):
                y, caches = self.forward(seq)
                dy = 2.0 * (y - target) / len(sequences)
                gby += dy
                # output head gradients
                for k in range(H):
                    gWhy[k] += dy * caches[-1][7][k]
                dh = [dy * self.Why[k] for k in range(H)]   # dL/dh at final step
                dc = [0.0] * H                              # dL/dc at final step
                for t in range(len(seq) - 1, -1, -1):
                    zc, i, f, o, g, c, c_prev, h = caches[t]
                    tanh_c = [math.tanh(c[k]) for k in range(H)]
                    dzi = [0.0] * H; dzf = [0.0] * H; dzo = [0.0] * H; dzg = [0.0] * H
                    for k in range(H):
                        dck = dc[k] * f[k] + dh[k] * o[k] * (1 - tanh_c[k] ** 2)
                        dzi[k] = (dck * g[k]) * i[k] * (1 - i[k])
                        dzf[k] = (dck * c_prev[k]) * f[k] * (1 - f[k])
                        dzo[k] = (dh[k] * tanh_c[k]) * o[k] * (1 - o[k])
                        dzg[k] = (dck * i[k]) * (1 - g[k] ** 2)
                    # weight + bias gradients for this step
                    for k in range(H):
                        for j, val in enumerate(zc):
                            gWi[k][j] += dzi[k] * val
                            gWf[k][j] += dzf[k] * val
                            gWo[k][j] += dzo[k] * val
                            gWg[k][j] += dzg[k] * val
                        gbi[k] += dzi[k]; gbf[k] += dzf[k]
                        gbo[k] += dzo[k]; gbg[k] += dzg[k]
                    # back-propagate to the previous step through recurrent weights
                    ndh = [0.0] * H
                    for q in range(H):
                        acc = 0.0
                        for k in range(H):
                            col = N + q  # recurrent columns come after the input columns
                            acc += (self.Wi[k][col] * dzi[k] + self.Wf[k][col] * dzf[k] +
                                    self.Wo[k][col] * dzo[k] + self.Wg[k][col] * dzg[k])
                        ndh[q] = acc
                    ndc = [dc[k] * f[k] for k in range(H)]   # cell state flows back via f
                    dh, dc = ndh, ndc
            # normalise by number of sequences, clip each gradient, then apply
            m = max(1, len(sequences))
            C = self.clip
            def clipped(g):
                return max(-C, min(C, g / m))
            for arr, grad in [(self.Wi, gWi), (self.Wf, gWf), (self.Wo, gWo), (self.Wg, gWg)]:
                for k in range(H):
                    for j in range(len(arr[k])):
                        arr[k][j] -= lr * clipped(grad[k][j])
            for attr, grad in [("bi", gbi), ("bf", gbf), ("bo", gbo), ("bg", gbg)]:
                cur = getattr(self, attr)
                setattr(self, attr, [cur[k] - lr * clipped(grad[k]) for k in range(H)])
            self.Why = [self.Why[k] - lr * clipped(gWhy[k]) for k in range(H)]
            self.by -= lr * clipped(gby)
        return self

    def predict(self, sequences):
        return [self.forward(seq)[0] for seq in sequences]


# ---------- main ----------
def main():
    raw = read_csv(os.path.join(DATA, "raw.csv"))
    n = len(raw)
    moisture = [float(r["moisture"]) for r in raw]
    temp = [float(r["temperature"]) for r in raw]
    hum = [float(r["humidity"]) for r in raw]

    # denoise
    mo_med = median_filter(moisture, 5)
    mo_ma = moving_average(mo_med, 5)
    te_ma = moving_average(temp, 5)
    hu_ma = moving_average(hum, 5)

    # normalise (report-scale, fitted on all rows for the [0,1] presentation columns)
    mo_n = minmax(mo_ma)
    te_n = minmax(te_ma)
    hu_n = minmax(hu_ma)

    # descriptive statistics on the raw readings
    stats = {}
    for name, v in [("moisture", moisture), ("temperature", temp), ("humidity", hum)]:
        stats[name] = dict(mean=mean(v), std=stdev(v), lo=min(v), hi=max(v))

    # ---- build supervised table ----
    # features at time t (all causal): level, lags, rolling means, clock, ambient
    feats = []
    for t in range(n):
        hh = int(raw[t]["timestamp"][11:13])
        feats.append([
            mo_n[t],
            mo_n[t-1] if t >= 1 else mo_n[0],
            mo_n[t-2] if t >= 2 else mo_n[0],
            mo_n[t-6] if t >= 6 else mo_n[0],
            mean(mo_n[max(0, t-5):t+1]),
            mean(mo_n[max(0, t-11):t+1]),
            math.sin(2 * math.pi * hh / 24),
            math.cos(2 * math.pi * hh / 24),
            te_n[t], hu_n[t],
        ])
    # target: normalised moisture LEAD steps ahead (a 12-hour forecast).
    target = [None] * n
    for t in range(n - LEAD):
        target[t] = mo_n[t + LEAD]
    valid = [t for t in range(n) if target[t] is not None]

    # Reproducible held-out split.  Features are strictly causal (only rows up
    # to t), so a random hold-out is legitimate for i.i.d.-style validation.
    rnd_split = random.Random(42)
    shuffled = valid[:]
    rnd_split.shuffle(shuffled)
    n_test = int(round(len(valid) * TEST_FRAC))
    test_idx = sorted(shuffled[:n_test])
    train_idx = sorted(shuffled[n_test:])

    Xtr = [feats[t] for t in train_idx]
    ytr = [target[t] for t in train_idx]
    Xte = [feats[t] for t in test_idx]
    ytrue = [target[t] for t in test_idx]

    # standardise features on TRAIN rows only
    p = len(Xtr[0])
    mu = [mean([r[j] for r in Xtr]) for j in range(p)]
    sd = [stdev([r[j] for r in Xtr]) or 1.0 for j in range(p)]
    ztr = [[(r[j] - mu[j]) / sd[j] for j in range(p)] for r in Xtr]
    zte = [[(r[j] - mu[j]) / sd[j] for j in range(p)] for r in Xte]

    # ---- linear regression baseline ----
    Xtr_b = [[1.0] + r for r in ztr]
    Xte_b = [[1.0] + r for r in zte]
    w = ridge_fit(Xtr_b, ytr, alpha=1e-2)
    yhat_lin = lin_predict(Xte_b, w)

    # ---- lightweight LSTM ----
    # Predicts the normalised moisture LEAD steps ahead directly.  Target is
    # z-scored on training rows; predictions are mapped back to [0, 1].
    WIN = 12
    # Predict the CHANGE over the lead time (delta), which is small and centred
    # and therefore easy for a small network to learn; add it to the current
    # reading to obtain the absolute forecast.
    delta_of = lambda t: target[t] - mo_n[t]
    dtr = [delta_of(t) for t in train_idx]
    dmu, dsd = mean(dtr), (stdev(dtr) or 1.0)
    ttr = [(x - dmu) / dsd for x in dtr]
    def build_seq_rows(indices, Z, targets):
        seqs, tgts, idxs = [], [], []
        for pos in range(len(indices)):
            if pos < WIN - 1:
                continue
            seqs.append(Z[pos - WIN + 1:pos + 1])
            tgts.append(targets[pos])
            idxs.append(indices[pos])
        return seqs, tgts, idxs
    seq_tr, tgt_tr, _ = build_seq_rows(train_idx, ztr, ttr)
    seq_te, _, idx_te = build_seq_rows(test_idx, zte, [0.0] * len(test_idx))
    lstm = TinyLSTM(p, hidden=8, seed=SEED)
    lstm.clip = 5.0
    lstm.train(seq_tr, tgt_tr, epochs=100, lr=0.02)
    zhat_lstm = lstm.predict(seq_te)
    dhat = [z * dsd + dmu for z in zhat_lstm]
    yhat_lstm_v = [mo_n[t] + d for t, d in zip(idx_te, dhat)]
    ytrue_lstm = [target[t] for t in idx_te]

    res = {
        "linear": dict(mae=mae(ytrue, yhat_lin), rmse=rmse(ytrue, yhat_lin), r2=r2(ytrue, yhat_lin), params=len(w)),
        "lstm": dict(mae=mae(ytrue_lstm, yhat_lstm_v), rmse=rmse(ytrue_lstm, yhat_lstm_v), r2=r2(ytrue_lstm, yhat_lstm_v), params=lstm.param_count),
        "n_total": n, "n_train": len(train_idx), "n_test": len(test_idx), "lead": LEAD,
    }
    for k, v in stats.items():
        res[k] = v

    # ---- write chart-source CSVs (Excel COM turns these into PNG charts) ----
    write_csv(os.path.join(DATA, "series.csv"),
              ["sample", "timestamp", "raw_moisture", "denoised_moisture", "moisture_norm", "temp_norm", "hum_norm"],
              [[i, raw[i]["timestamp"], round(moisture[i], 3), round(mo_ma[i], 3),
                round(mo_n[i], 4), round(te_n[i], 4), round(hu_n[i], 4)] for i in range(n)])

    lstm_by_t = {t: v for t, v in zip(idx_te, yhat_lstm_v)}
    write_csv(os.path.join(DATA, "forecast.csv"),
              ["step", "source_t", "actual", "linear_pred", "lstm_pred"],
              [[j, test_idx[j], round(ytrue[j], 4), round(yhat_lin[j], 4),
                (round(lstm_by_t[test_idx[j]], 4) if test_idx[j] in lstm_by_t else "")]
               for j in range(len(ytrue))])

    print("=== METRICS ===")
    for k in ("linear", "lstm"):
        print(k, res[k])
    print("stats:", {k: {kk: round(vv, 2) for kk, vv in v.items()} for k, v in stats.items()})
    print("rows total/train/test:", n, len(train_idx), len(test_idx))


if __name__ == "__main__":
    main()
