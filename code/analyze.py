#!/usr/bin/env python3
"""
Same Question, Three Languages: scoring and analysis.

  python3 analyze.py raw_responses.jsonl UNT_dataset_v1.jsonl OUT_DIR [EXCLUDE_IDS]

EXCLUDE_IDS (optional): comma-separated item IDs for an exclusion sensitivity analysis,
e.g. "K067". By default no item is excluded and all 200 items are scored with the
answer key recorded in the dataset.

Writes:
  OUT_DIR/scored_calls.csv     one row per model call (letter, correct, explanation language)
  OUT_DIR/scored_items.csv     one row per model x item x language (majority answer)
  OUT_DIR/summary.xlsx         all result tables + tests + error examples + manual check sheet
  OUT_DIR/fig*.png             charts for the paper
Uses numpy, scipy, pandas, scikit-learn, matplotlib, openpyxl only.
"""
import json, re, sys, os
from collections import Counter, defaultdict
import numpy as np, pandas as pd
from scipy import stats

RAW, DATA, OUT = sys.argv[1], sys.argv[2], sys.argv[3]
os.makedirs(OUT, exist_ok=True)
rng = np.random.default_rng(2026)
B = 5000                                    # bootstrap resamples
LANGS = ["kk", "ru", "en"]
LANG_NAME = {"kk": "Kazakh", "ru": "Russian", "en": "English"}
MODEL_NAME = {"gpt": "GPT-6.1 Sol", "claude": "Claude Sonnet 5.5", "gemini": "Gemini 3.1 Pro",
              "qwen": "Qwen 3.7 Plus", "deepseek": "DeepSeek V4 Pro"}
MODELS = ["gpt", "gemini", "claude", "deepseek", "qwen"]
EXCLUDE_ITEMS = {x.strip() for x in sys.argv[4].split(",") if x.strip()} if len(sys.argv) > 4 else set()

rows = [json.loads(l) for l in open(RAW, encoding="utf-8") if l.strip()]
data = {(d["item_id"], d["lang"]): d for d in (json.loads(l) for l in open(DATA, encoding="utf-8"))}

# ------------------------------------------------------------- language of the explanation
KK = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
KK_WORDS = {"және", "мен", "бұл", "үшін", "деп", "болып", "ретінде", "сондықтан", "болады", "тең",
            "жылы", "арқылы", "оның", "бойынша", "кезде", "емес", "ал", "бар", "жоқ", "осы", "сол"}
RU_WORDS = {"и", "в", "на", "это", "что", "как", "так", "для", "является", "был", "была", "были",
            "году", "поэтому", "который", "которая", "значит", "при", "из", "по", "от", "не", "с"}
MATH = {"sin", "cos", "tg", "ctg", "tan", "cot", "log", "ln", "lg", "arcsin", "arccos", "arctg",
        "arctan", "lim", "dx", "max", "min", "sqrt", "frac", "cdot", "pi"}

def explanation(text):
    t = (text or "").replace("*", "")
    p = re.split(r"(?:Объяснение|Түсіндірме|Explanation)\s*[:：]", t, flags=re.I)
    if len(p) > 1:
        return p[-1].strip()
    return re.sub(r"^\s*(?:Ответ|Жауап|Answer)\s*[:：\-–—]?\s*\(?[A-DА-Д]\)?\.?", "", t, flags=re.I).strip()

def detect(text):
    """Return (label, uncertain). label in kk / ru / en / mixed / none."""
    s = re.sub(r"\$[^$]*\$|\\\(.*?\\\)|\\\[.*?\\\]", " ", text)          # drop LaTeX
    words = [w for w in re.findall(r"[^\W\d_]{2,}", s) if w.lower() not in MATH]
    lat = [w for w in words if w.isascii()]
    cyr = [w for w in words if all("Ѐ" <= c <= "ӿ" for c in w)]
    n = len(lat) + len(cyr)
    if n == 0:
        return "none", True
    if len(lat) / n >= 0.6:
        return "en", n < 4
    if len(cyr) / n < 0.6:
        return "mixed", True
    kk_share = sum(1 for w in cyr if KK & set(w)) / len(cyr)
    kk_hits = sum(1 for w in cyr if w.lower() in KK_WORDS)
    ru_hits = sum(1 for w in cyr if w.lower() in RU_WORDS)
    is_kk = kk_share >= 0.15 or (kk_hits >= 2 and kk_hits > ru_hits)
    uncertain = len(cyr) < 5 or 0.05 <= kk_share < 0.25
    return ("kk" if is_kk else "ru"), uncertain

# ------------------------------------------------------------- per call
calls = []
for r in rows:
    ex = explanation(r["response"])
    lab, unc = detect(ex)
    calls.append({"model": r["model"], "model_id": r["model_returned"], "item_id": r["item_id"],
                  "category": r["category"], "group": "Math" if r["category"] == "Math" else "Kazakhstan",
                  "lang": r["lang"], "run": r["run"], "letter": r["letter"], "key": r["answer"],
                  "correct": int(r["letter"] == r["answer"]), "expl_lang": lab,
                  "lang_uncertain": unc, "fidelity": int(lab == r["lang"]),
                  "finish_reason": r["finish_reason"], "tokens_in": r["tokens_in"],
                  "tokens_out": r["tokens_out"], "reasoning_tokens": r["reasoning_tokens"] or 0,
                  "cost": r["cost"] or 0.0, "explanation": ex, "response": r["response"]})
C = pd.DataFrame(calls)
C.drop(columns=["response"]).to_csv(f"{OUT}/scored_calls.csv", index=False)

# ------------------------------------------------------------- per item (majority)
items = []
for (m, i, l), g in C.groupby(["model", "item_id", "lang"]):
    g = g.sort_values("run")
    cnt = Counter(x for x in g["letter"] if x).most_common()
    maj = cnt[0][0] if cnt and cnt[0][1] >= 2 else None
    first = g.iloc[0]
    items.append({"model": m, "item_id": i, "category": first["category"], "group": first["group"],
                  "lang": l, "runs": len(g), "letters": "".join(x or "-" for x in g["letter"]),
                  "majority": maj, "key": first["key"], "correct": int(maj == first["key"]),
                  "fidelity_run1": int(first["fidelity"]), "expl_run1": first["explanation"]})
I = pd.DataFrame(items)
I.to_csv(f"{OUT}/scored_items.csv", index=False)
assert len(I) == len(MODELS) * 200 * 3, len(I)

# ------------------------------------------------------------- helpers
def wilson(k, n):
    if n == 0:
        return (np.nan, np.nan)
    ci = stats.binomtest(int(k), int(n)).proportion_ci(method="wilson")
    return ci.low, ci.high

def wide(df, col="correct"):
    """item x lang matrix for one model (rows = items)."""
    return df.pivot(index="item_id", columns="lang", values=col)[LANGS]

def cochran_q(X):
    X = np.asarray(X, dtype=float); k = X.shape[1]
    col = X.sum(0); row = X.sum(1); N = X.sum()
    den = k * N - (row ** 2).sum()
    if den == 0:
        return np.nan, np.nan
    q = (k - 1) * (k * (col ** 2).sum() - N ** 2) / den
    return q, stats.chi2.sf(q, k - 1)

def mcnemar(a, b):
    b01 = int(((a == 1) & (b == 0)).sum()); b10 = int(((a == 0) & (b == 1)).sum())
    if b01 + b10 == 0:
        return b01, b10, 1.0
    return b01, b10, stats.binomtest(b01, b01 + b10, 0.5).pvalue

def holm(ps):
    ps = np.asarray(ps, dtype=float); order = np.argsort(ps); m = len(ps)
    adj = np.empty(m); run = 0.0
    for rank, idx in enumerate(order):
        run = max(run, min(1.0, (m - rank) * ps[idx])); adj[idx] = run
    return adj

def boot_gap(X, a, b):
    """paired bootstrap over items of mean(X[a]) - mean(X[b]); X is items x langs (DataFrame)."""
    d = (X[a] - X[b]).to_numpy(dtype=float); n = len(d)
    idx = rng.integers(0, n, (B, n))
    bs = d[idx].mean(1)
    return d.mean(), np.percentile(bs, 2.5), np.percentile(bs, 97.5)

def scope(df, name):
    if name == "All":
        return df
    if name == "All without excluded items":
        return df[~df["item_id"].isin(EXCLUDE_ITEMS)]
    return df[df["group"] == name]

SCOPES = ["Math", "Kazakhstan", "All"]

# ------------------------------------------------------------- 1. accuracy
acc_rows = []
for m in MODELS:
    for sc in SCOPES + (["All without excluded items"] if EXCLUDE_ITEMS else []):
        for l in LANGS:
            d = scope(I[(I.model == m) & (I.lang == l)], sc)
            k, n = d["correct"].sum(), len(d); lo, hi = wilson(k, n)
            acc_rows.append({"Model": MODEL_NAME[m], "Items": sc, "Language": LANG_NAME[l],
                             "Correct": int(k), "N": n, "Accuracy %": 100 * k / n,
                             "95% CI low": 100 * lo, "95% CI high": 100 * hi})
ACC = pd.DataFrame(acc_rows)
ACCW = ACC[ACC.Items.isin(SCOPES)].pivot_table(index=["Model", "Items"], columns="Language",
                                               values="Accuracy %").reindex(columns=["Kazakh", "Russian", "English"])
ACCW = ACCW.reindex([(MODEL_NAME[m], s) for m in MODELS for s in SCOPES]).round(1).reset_index()

# ------------------------------------------------------------- 2. RQ1 tests: Cochran Q + McNemar (Holm within model)
t_rows = []
for m in MODELS:
    for sc in SCOPES:
        X = wide(scope(I[I.model == m], sc))
        q, p = cochran_q(X.to_numpy())
        pairs = [("kk", "ru"), ("kk", "en"), ("ru", "en")]
        mc = [mcnemar(X[a].to_numpy(), X[b].to_numpy()) for a, b in pairs]
        adj = holm([x[2] for x in mc])
        t_rows.append({"Model": MODEL_NAME[m], "Items": sc, "Test": "Cochran's Q (kk, ru, en)",
                       "Statistic": q, "df": 2, "p": p, "p (Holm)": np.nan, "Note": ""})
        for (a, b), (b01, b10, pv), pa in zip(pairs, mc, adj):
            t_rows.append({"Model": MODEL_NAME[m], "Items": sc, "Test": f"McNemar {a} vs {b}",
                           "Statistic": np.nan, "df": np.nan, "p": pv, "p (Holm)": pa,
                           "Note": f"right only in {a}: {b01}, right only in {b}: {b10}"})
TESTS = pd.DataFrame(t_rows)

# ------------------------------------------------------------- 3. gaps with paired bootstrap CIs (RQ1/RQ2)
g_rows = []
for m in MODELS:
    for sc in SCOPES:
        X = wide(scope(I[I.model == m], sc))
        for other in ["ru", "en"]:
            est, lo, hi = boot_gap(X, other, "kk")
            g_rows.append({"Model": MODEL_NAME[m], "Items": sc, "Gap": f"{LANG_NAME[other]} minus Kazakh",
                           "Points": 100 * est, "95% CI low": 100 * lo, "95% CI high": 100 * hi})
GAP = pd.DataFrame(g_rows)

# H2: difference in differences (Kazakhstan gap minus Math gap), bootstrap within groups
did_rows = []
for m in MODELS + ["all"]:
    sub = I if m == "all" else I[I.model == m]
    Xm = wide(scope(sub, "Math").groupby(["item_id", "lang"], as_index=False)["correct"].mean())
    Xk = wide(scope(sub, "Kazakhstan").groupby(["item_id", "lang"], as_index=False)["correct"].mean())
    for other in ["ru", "en"]:
        dm = (Xm[other] - Xm["kk"]).to_numpy(); dk = (Xk[other] - Xk["kk"]).to_numpy()
        est = dk.mean() - dm.mean()
        bs = dk[rng.integers(0, len(dk), (B, len(dk)))].mean(1) - dm[rng.integers(0, len(dm), (B, len(dm)))].mean(1)
        did_rows.append({"Model": "All five models (mean)" if m == "all" else MODEL_NAME[m],
                         "Comparison": f"{LANG_NAME[other]} minus Kazakh",
                         "Gap, Math (points)": 100 * dm.mean(), "Gap, Kazakhstan (points)": 100 * dk.mean(),
                         "Difference (Kazakhstan - Math)": 100 * est,
                         "95% CI low": 100 * np.percentile(bs, 2.5), "95% CI high": 100 * np.percentile(bs, 97.5)})
DID = pd.DataFrame(did_rows)

# ------------------------------------------------------------- 4. logistic regression: correct ~ model + lang * group
from sklearn.linear_model import LogisticRegression
def design(df):
    X = pd.DataFrame({
        "ru": (df.lang == "ru").astype(float), "en": (df.lang == "en").astype(float),
        "kazakhstan": (df.group == "Kazakhstan").astype(float)})
    X["ru x kazakhstan"] = X["ru"] * X["kazakhstan"]; X["en x kazakhstan"] = X["en"] * X["kazakhstan"]
    for m in MODELS[1:]:
        X[f"model_{m}"] = (df.model == m).astype(float)
    return X
TERMS = ["ru", "en", "kazakhstan", "ru x kazakhstan", "en x kazakhstan"]
def fit(df):
    lr = LogisticRegression(C=100.0, max_iter=5000)        # light ridge: Gemini is at 100% (separation)
    X = design(df); lr.fit(X, df.correct)
    return dict(zip(X.columns, lr.coef_[0]))
coef = fit(I)
item_ids = I.item_id.unique(); by_item = {i: g for i, g in I.groupby("item_id")}
math_ids = [i for i in item_ids if i.startswith("M")]; kz_ids = [i for i in item_ids if i.startswith("K")]
boots = []
for b in range(400):                                       # cluster bootstrap over items, stratified by group
    pick = list(rng.choice(math_ids, len(math_ids))) + list(rng.choice(kz_ids, len(kz_ids)))
    boots.append(fit(pd.concat([by_item[i] for i in pick], ignore_index=True)))
LOGIT = pd.DataFrame([{"Term": t, "Log-odds": coef[t], "Odds ratio": np.exp(coef[t]),
                       "OR 95% CI low": np.exp(np.percentile([x[t] for x in boots], 2.5)),
                       "OR 95% CI high": np.exp(np.percentile([x[t] for x in boots], 97.5))} for t in TERMS])
LOGIT["Meaning"] = ["Russian vs Kazakh, mathematics items", "English vs Kazakh, mathematics items",
                    "Kazakhstan vs mathematics items, in Kazakh",
                    "Extra Russian-vs-Kazakh effect on Kazakhstan items (H2)",
                    "Extra English-vs-Kazakh effect on Kazakhstan items (H2)"]

# ------------------------------------------------------------- 5. fidelity (RQ3)
f_rows = []
for m in MODELS:
    for l in LANGS:
        d = C[(C.model == m) & (C.lang == l)]
        k, n = d.fidelity.sum(), len(d); lo, hi = wilson(k, n)
        other = Counter(d.loc[d.fidelity == 0, "expl_lang"])
        f_rows.append({"Model": MODEL_NAME[m], "Language": LANG_NAME[l], "Answers": n,
                       "In the question language": int(k), "Fidelity %": 100 * k / n,
                       "95% CI low": 100 * lo, "95% CI high": 100 * hi,
                       "Other languages": ", ".join(f"{a}: {b}" for a, b in other.most_common()) or "-"})
FID = pd.DataFrame(f_rows)
FIDW = FID.pivot(index="Model", columns="Language", values="Fidelity %")[["Kazakh", "Russian", "English"]]
FIDW = FIDW.reindex([MODEL_NAME[m] for m in MODELS]).round(1).reset_index()
ft = []
for m in MODELS:
    X = wide(I[I.model == m], "fidelity_run1")
    q, p = cochran_q(X.to_numpy())
    ft.append({"Model": MODEL_NAME[m], "Cochran's Q (fidelity, run 1)": q, "p": p})
FIDT = pd.DataFrame(ft)

# ------------------------------------------------------------- 6. consistency
c_rows = []
for m in MODELS:
    for sc in SCOPES:
        d = scope(I[I.model == m], sc).pivot(index="item_id", columns="lang", values="majority")
        same = (d["kk"] == d["ru"]) & (d["ru"] == d["en"]) & d["kk"].notna()
        key = scope(I[(I.model == m) & (I.lang == "kk")], sc).set_index("item_id")["key"]
        allright = same & (d["kk"] == key.reindex(d.index))
        lo, hi = wilson(same.sum(), len(d))
        c_rows.append({"Model": MODEL_NAME[m], "Items": sc, "N items": len(d),
                       "Same answer in all three languages": int(same.sum()),
                       "Consistency %": 100 * same.mean(), "95% CI low": 100 * lo, "95% CI high": 100 * hi,
                       "Same and correct": int(allright.sum()), "Same but wrong": int(same.sum() - allright.sum())})
CONS = pd.DataFrame(c_rows)

# ------------------------------------------------------------- 7. error examples (right in ru/en, wrong in kk and vice versa)
ex_rows = []
for m in MODELS:
    d = I[I.model == m].set_index(["item_id", "lang"])
    for i in I.item_id.unique():
        c = {l: d.loc[(i, l), "correct"] for l in LANGS}
        if len(set(c.values())) > 1:
            q = data[(i, "en")]
            ex_rows.append({"Model": MODEL_NAME[m], "Item": i, "Group": d.loc[(i, "kk"), "group"],
                            "Key": d.loc[(i, "kk"), "key"],
                            "Kazakh": d.loc[(i, "kk"), "majority"] or "-", "Russian": d.loc[(i, "ru"), "majority"] or "-",
                            "English": d.loc[(i, "en"), "majority"] or "-",
                            "Pattern": "wrong only in Kazakh" if c["kk"] == 0 and c["ru"] == 1 and c["en"] == 1
                            else "right only in Kazakh" if c["kk"] == 1 and c["ru"] == 0 and c["en"] == 0 else "mixed",
                            "Question (English)": q["question"][:300],
                            "Explanation in Kazakh (run 1)": d.loc[(i, "kk"), "expl_run1"][:400]})
EX = pd.DataFrame(ex_rows)
EXSUM = EX.groupby(["Model", "Group", "Pattern"]).size().unstack(fill_value=0).reset_index()

# item difficulty: how many of the 15 model-language cells are wrong
hard = I.groupby(["item_id", "group"]).correct.apply(lambda s: int((1 - s).sum())).reset_index(name="Wrong cells (of 15)")
hard = hard.sort_values("Wrong cells (of 15)", ascending=False)
hard["Question (English)"] = [data[(i, "en")]["question"][:200] for i in hard.item_id]
hard["Key"] = [data[(i, "en")]["answer"] for i in hard.item_id]
hard["Note"] = ["excluded in sensitivity analysis" if i in EXCLUDE_ITEMS else "" for i in hard.item_id]
HARD = hard[hard["Wrong cells (of 15)"] >= 4].rename(columns={"item_id": "Item", "group": "Group"})

# ------------------------------------------------------------- 8. manual fidelity check sample (20% of kk/ru-labelled answers)
cand = C[C.expl_lang.isin(["kk", "ru"])].copy()
sample = cand.sample(frac=0.20, random_state=2026)
extra = C[(C.fidelity == 0) | (C.lang_uncertain)]
CHK = pd.concat([sample, extra]).drop_duplicates(subset=["model", "item_id", "lang", "run"])
CHK = CHK.sort_values(["lang", "model", "item_id", "run"])[["model", "item_id", "lang", "run", "expl_lang",
                                                             "lang_uncertain", "fidelity", "explanation"]]
CHK["in sample"] = CHK.index.isin(sample.index)
CHK["manual language (kk/ru/en/mixed)"] = ""

# ------------------------------------------------------------- 9. cost and run facts
COST = C.groupby("model").agg(Calls=("run", "size"), Third_runs=("run", lambda s: int((s == 3).sum())),
                              Tokens_in=("tokens_in", "sum"), Tokens_out=("tokens_out", "sum"),
                              Reasoning_tokens=("reasoning_tokens", "sum"), Cost_USD=("cost", "sum"),
                              Cut_off=("finish_reason", lambda s: int((s == "length").sum()))).reindex(MODELS)
COST.index = [MODEL_NAME[m] for m in COST.index]
COST.loc["Total"] = COST.sum(numeric_only=True)
COST = COST.reset_index().rename(columns={"index": "Model"})

# ------------------------------------------------------------- save tables for the workbook
pd.to_pickle({"ACC": ACC, "ACCW": ACCW, "TESTS": TESTS, "GAP": GAP, "DID": DID, "LOGIT": LOGIT,
              "FID": FID, "FIDW": FIDW, "FIDT": FIDT, "CONS": CONS, "EX": EX, "EXSUM": EXSUM,
              "HARD": HARD, "CHK": CHK, "COST": COST,
              "meta": {"calls": len(C), "first": min(r["timestamp"] for r in rows),
                       "last": max(r["timestamp"] for r in rows),
                       "models": {m: sorted(set(C[C.model == m].model_id)) for m in MODELS}}},
             f"{OUT}/tables.pkl")
print("ok", len(C), "calls,", len(I), "item cells")