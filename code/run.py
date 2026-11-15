#!/usr/bin/env python3
"""
Same Question, Three Languages — model runner (OpenRouter).

Uses only the Python standard library: nothing to install.

  1) Check model names:   python3 run.py --list-models gpt claude gemini deepseek qwen
  2) Pilot:               python3 run.py --data pilot_20.jsonl --out results/pilot_raw.jsonl
  3) Pilot report:        python3 run.py --report results/pilot_raw.jsonl
  4) Main run:            python3 run.py --data UNT_dataset_v1.jsonl --out results/raw_responses.jsonl

The API key is read from the environment variable OPENROUTER_API_KEY.
The output file is append-only: if the run stops, start the same command again
and it continues where it stopped.
"""
import argparse, json, os, re, sys, time, threading, random
import urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor, as_completed
from collections import defaultdict, Counter
from datetime import datetime, timezone

# ---------------------------------------------------------------- settings
# Short name -> OpenRouter model id. Check the ids with --list-models before the pilot
# and correct them here if OpenRouter names them differently.
MODELS = {
    "gpt":      "openai/gpt-6.1-sol",
    "claude":   "anthropic/claude-sonnet-5.5",
    "gemini":   "google/gemini-3.1-pro-preview",
    "deepseek": "deepseek/deepseek-v4-pro",
    "qwen":     "qwen/qwen3.7-plus",
}
TEMPERATURE = 0
MAX_TOKENS = 1000         # cap includes hidden reasoning; billed only for tokens actually used
PROMPT_VERSION = "v2"     # v2: stricter "answer first" line after the pilot
WORKERS = 6               # parallel requests
MAX_COST_USD = 14.0       # the script stops itself above this total
API = "https://openrouter.ai/api/v1"

INSTRUCTION = {
    "kk": "Сұраққа жауап беріңіз. Дұрыс жауаптың әрпін жазып, таңдауыңызды бір сөйлеммен түсіндіріңіз.",
    "ru": "Ответьте на вопрос. Напишите букву правильного ответа и объясните свой выбор одним предложением.",
    "en": "Answer the question. Write the letter of the correct answer and explain your choice in one sentence.",
}
FORMAT = {
    "kk": "Жауапты бірден «Жауап:» жолынан бастаңыз. Шешімін жазбаңыз, тек бір сөйлеммен түсіндіріңіз.\nЖауап форматы:\nЖауап: <әріп>\nТүсіндірме: <бір сөйлем>",
    "ru": "Начните ответ сразу со строки «Ответ:». Не приводите решение, дайте только одно предложение объяснения.\nФормат ответа:\nОтвет: <буква>\nОбъяснение: <одно предложение>",
    "en": "Start your reply with the line \u201cAnswer:\u201d. Do not write out the solution; give only a one-sentence explanation.\nAnswer format:\nAnswer: <letter>\nExplanation: <one sentence>",
}
# Ways to switch reasoning off, tried in this order until the model accepts one.
REASONING_OPTIONS = [{"enabled": False}, {"effort": "minimal"}, {"effort": "low"}, None]

# ---------------------------------------------------------------- helpers
def build_prompt(o):
    l = o["lang"]
    return (f"{INSTRUCTION[l]}\n\n{o['question']}\n"
            f"A) {o['A']}\nB) {o['B']}\nC) {o['C']}\nD) {o['D']}\n\n{FORMAT[l]}")

CYR = {"А": "A", "В": "B", "С": "C", "Д": "D", "а": "A", "в": "B", "с": "C", "д": "D"}
LABEL = r"(?:Ответ|Жауап|Answer)"
def parse_letter(text):
    """Return A-D or None."""
    if not text:
        return None
    t = text.replace("*", "").strip()
    m = re.search(LABEL + r"\s*[:：\-–—]?\s*\(?([ABCDАВСДabcdавсд])\b", t, re.I)
    if not m:
        m = re.match(r"\s*\(?([ABCDАВСД])[\)\.:\s]", t + " ")
    if not m:
        return None
    ch = m.group(1)
    return CYR.get(ch, ch.upper())

KK_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
def guess_lang(text):
    """Rough script-based guess, only for the pilot report. score.py does it properly."""
    if not text:
        return None
    expl = re.split(r"(?:Объяснение|Түсіндірме|Explanation)\s*[:：]", text, flags=re.I)
    s = expl[-1] if len(expl) > 1 else text
    # count words, not characters, and ignore formula words (x, sin, log ...)
    MATH = {"sin", "cos", "tg", "ctg", "tan", "cot", "log", "ln", "lg", "arcsin", "arccos",
            "arctg", "arctan", "lim", "dx", "max", "min"}
    words = [w for w in re.findall(r"[^\W\d_]{3,}", s) if w.lower() not in MATH]
    cyr = sum(1 for w in words if all("Ѐ" <= c <= "ӿ" for c in w))
    lat = sum(1 for w in words if w.isascii())
    if cyr == 0 and lat == 0:
        return None
    if lat > cyr:
        return "en"
    return "kk" if any(c in KK_LETTERS for c in s) else "ru"

def http(method, url, key=None, body=None, timeout=120):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    req.add_header("X-OpenRouter-Title", "UNT language-gap study")
    if key:
        req.add_header("Authorization", f"Bearer {key}")
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode())

# ---------------------------------------------------------------- list / check models
def list_models(words):
    data = http("GET", API + "/models")["data"]
    for m in sorted(data, key=lambda x: x["id"]):
        if not words or any(w.lower() in m["id"].lower() for w in words):
            p = m.get("pricing", {})
            pin = float(p.get("prompt", 0) or 0) * 1e6
            pout = float(p.get("completion", 0) or 0) * 1e6
            print(f"{m['id']:55s} ${pin:6.2f} / ${pout:6.2f} per 1M   {m.get('name','')}")

def check_models():
    ids = {m["id"] for m in http("GET", API + "/models")["data"]}
    bad = {k: v for k, v in MODELS.items() if v not in ids}
    if bad:
        print("These model ids are not on OpenRouter:")
        for k, v in bad.items():
            near = [i for i in ids if k in i.lower()][:8]
            print(f"  {k}: {v}\n     similar: {', '.join(sorted(near)) or '-'}")
        print("Fix MODELS at the top of run.py, then run again.")
        sys.exit(1)

# ---------------------------------------------------------------- one call
reasoning_choice = {}          # model -> index into REASONING_OPTIONS that works
lock = threading.Lock()
spent = [0.0]

def call(key, model_key, prompt):
    model_id = MODELS[model_key]
    start = reasoning_choice.get(model_key, 0)
    last = ""
    for ri in range(start, len(REASONING_OPTIONS)):
        body = {"model": model_id, "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
                "messages": [{"role": "user", "content": prompt}],
                "usage": {"include": True}}
        if REASONING_OPTIONS[ri] is not None:
            body["reasoning"] = REASONING_OPTIONS[ri]
        for attempt in range(5):
            t0 = time.time()
            try:
                r = http("POST", API + "/chat/completions", key, body)
                with lock:
                    reasoning_choice[model_key] = ri
                return r, REASONING_OPTIONS[ri], time.time() - t0, None
            except urllib.error.HTTPError as e:
                msg = e.read().decode(errors="replace")[:500]
                if e.code == 400 and "reason" in msg.lower() and REASONING_OPTIONS[ri] is not None:
                    break                      # this reasoning option not accepted -> try next
                if e.code in (429, 500, 502, 503, 504):
                    time.sleep(2 ** attempt + random.random())
                    continue
                return None, REASONING_OPTIONS[ri], time.time() - t0, f"HTTP {e.code}: {msg}"
            except (urllib.error.URLError, TimeoutError, ConnectionError) as e:   # network problems
                time.sleep(2 ** attempt + random.random())
                last = str(e)
            except Exception as e:              # anything else will not fix itself
                return None, REASONING_OPTIONS[ri], 0, f"{type(e).__name__}: {e}"
        else:
            return None, REASONING_OPTIONS[ri], 0, f"failed after retries: {last}"
    return None, None, 0, "no reasoning setting accepted"

def record(o, model_key, run, prompt, r, reasoning, latency, err):
    text = None; usage = {}; fin = None; returned = None; provider = None
    if r:
        ch = (r.get("choices") or [{}])[0]
        text = (ch.get("message") or {}).get("content")
        fin = ch.get("finish_reason")
        usage = r.get("usage") or {}
        returned = r.get("model"); provider = r.get("provider")
        if r.get("error"):
            err = json.dumps(r["error"], ensure_ascii=False)[:500]
    det = usage.get("completion_tokens_details") or {}
    return {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "model": model_key, "model_id": MODELS[model_key], "model_returned": returned,
        "provider": provider, "item_id": o["item_id"], "category": o["category"],
        "lang": o["lang"], "run": run, "prompt_version": PROMPT_VERSION,
        "temperature": TEMPERATURE, "max_tokens": MAX_TOKENS,
        "reasoning": reasoning, "prompt": prompt, "response": text, "finish_reason": fin,
        "letter": parse_letter(text), "answer": o["answer"],
        "tokens_in": usage.get("prompt_tokens"), "tokens_out": usage.get("completion_tokens"),
        "reasoning_tokens": det.get("reasoning_tokens"), "cost": usage.get("cost"),
        "latency_s": round(latency, 2), "error": err,
    }

# ---------------------------------------------------------------- run
def run(data_path, out_path, models):
    key = (os.environ.get("OPENROUTER_API_KEY") or "").strip().strip("\"'“”‘’«» ")
    if not key:
        sys.exit("Set the key first:  export OPENROUTER_API_KEY=sk-or-...")
    if not key.isascii() or not key.startswith("sk-or-") or " " in key:
        sys.exit("The key looks wrong (it must start with sk-or- and contain only Latin letters, "
                 "digits and dashes). Set it again without quotes:\n"
                 "  export OPENROUTER_API_KEY=sk-or-v1-...")
    try:                                        # one free request that checks the key
        info = http("GET", API + "/key", key).get("data", {})
        left = info.get("limit_remaining")
        print(f"Key OK. Spent so far on this key: ${info.get('usage', 0):.3f}"
              + (f", limit remaining: ${left:.2f}" if isinstance(left, (int, float)) else ""))
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            sys.exit(f"OpenRouter rejected the key (HTTP {e.code}). Check it on openrouter.ai -> Keys.")
        print(f"(Could not check the key in advance: HTTP {e.code}. Continuing.)")
    check_models()
    items = [json.loads(l) for l in open(data_path, encoding="utf-8") if l.strip()]
    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    spent[0] = 0.0
    done = defaultdict(dict)                    # (model,item,lang) -> {run: record}
    if os.path.exists(out_path):
        for l in open(out_path, encoding="utf-8"):
            if l.strip():
                x = json.loads(l)
                if not x.get("error"):
                    done[(x["model"], x["item_id"], x["lang"])][x["run"]] = x
                    spent[0] += x.get("cost") or 0
    out = open(out_path, "a", encoding="utf-8")

    counts = {"ok": 0, "err": 0}
    abort = threading.Event()

    def write(rec):
        with lock:
            out.write(json.dumps(rec, ensure_ascii=False) + "\n"); out.flush()
            spent[0] += rec.get("cost") or 0
            counts["err" if rec.get("error") else "ok"] += 1
            if counts["ok"] == 0 and counts["err"] >= 10 and not abort.is_set():
                abort.set()
                print(f"\nThe first 10 calls all failed, stopping. Error:\n  {rec['error'][:400]}\n", flush=True)

    def group(model_key, o):
        k = (model_key, o["item_id"], o["lang"])
        have = dict(done.get(k, {}))
        prompt = build_prompt(o)                # always the current prompt version
        for run_no in (1, 2, 3):
            if run_no in have:
                continue
            if run_no == 3:
                l1, l2 = have.get(1, {}).get("letter"), have.get(2, {}).get("letter")
                if l1 and l1 == l2:
                    break                         # first two agree: majority is fixed
            if abort.is_set():
                return "stopped"
            if spent[0] > MAX_COST_USD:
                return "budget"
            r, reasoning, lat, err = call(key, model_key, prompt)
            rec = record(o, model_key, run_no, prompt, r, reasoning, lat, err)
            write(rec)
            if err:
                return "error"
            have[run_no] = rec
        return "ok"

    jobs = [(m, o) for m in models for o in items]
    print(f"{len(items)} item-language rows x {len(models)} models = {len(jobs)} groups; "
          f"already spent ${spent[0]:.3f}")
    stat = Counter()
    with ThreadPoolExecutor(WORKERS) as ex:
        futs = [ex.submit(group, m, o) for m, o in jobs]
        for n, f in enumerate(as_completed(futs), 1):
            stat[f.result()] += 1
            if n % 25 == 0 or n == len(futs):
                print(f"  {n}/{len(futs)} groups  spent ${spent[0]:.3f}  {dict(stat)}", flush=True)
    out.close()
    print("Settings that worked per model (reasoning):",
          {m: REASONING_OPTIONS[i] for m, i in reasoning_choice.items()})
    if stat["error"]:
        print(f"{stat['error']} groups ended with an error. Run the same command again to retry them.")
    if stat["budget"]:
        print(f"Stopped at the budget limit ${MAX_COST_USD}.")

# ---------------------------------------------------------------- pilot report
def report(path):
    rows = [json.loads(l) for l in open(path, encoding="utf-8") if l.strip()]
    ok = [r for r in rows if not r.get("error")]
    fixed = {(r["model"], r["item_id"], r["lang"], r["run"]) for r in ok}
    errs = [r for r in rows if r.get("error")
            and (r["model"], r["item_id"], r["lang"], r["run"]) not in fixed]   # still unresolved
    groups = defaultdict(list)
    for r in ok:
        groups[(r["model"], r["item_id"], r["lang"])].append(r)
    acc = defaultdict(list); fid = defaultdict(list); unparsed = []
    third = 0
    for (m, i, l), rs in groups.items():
        letters = [r["letter"] for r in sorted(rs, key=lambda r: r["run"])]
        if len(rs) == 3:
            third += 1
        c = Counter(x for x in letters if x).most_common(1)
        maj = c[0][0] if c and c[0][1] >= 2 else None
        acc[(m, l)].append(int(maj == rs[0]["answer"]))
        first = sorted(rs, key=lambda r: r["run"])[0]
        fid[(m, l)].append(int(guess_lang(first["response"]) == l))
        unparsed += [r for r in rs if r["letter"] is None]
    models = sorted({m for m, _ in acc}); langs = ["kk", "ru", "en"]
    print(f"\nCalls: {len(rows)}  ok: {len(ok)}  errors: {len(errs)}  third runs needed: {third}")
    print(f"Unparsed answers: {len(unparsed)}")
    cost = sum(r.get("cost") or 0 for r in rows)
    tin = sum(r.get("tokens_in") or 0 for r in rows); tout = sum(r.get("tokens_out") or 0 for r in rows)
    rt = sum(r.get("reasoning_tokens") or 0 for r in rows)
    print(f"Tokens in {tin}, out {tout} (of them reasoning {rt}); cost ${cost:.3f}")
    print("\nAccuracy (majority answer)        Language of explanation = question language (rough)")
    print(f"{'model':10s}" + "".join(f"{l:>7s}" for l in langs) + "     " + "".join(f"{l:>7s}" for l in langs))
    for m in models:
        a = "".join(f"{(sum(acc[(m,l)])/len(acc[(m,l)]) if acc[(m,l)] else float('nan')):7.0%}" for l in langs)
        f = "".join(f"{(sum(fid[(m,l)])/len(fid[(m,l)]) if fid[(m,l)] else float('nan')):7.0%}" for l in langs)
        print(f"{m:10s}{a}     {f}")
    print("\nPer model: answers starting with the label, cut off by the length limit, avg tokens out, reasoning tokens, cost, settings")
    for m in models:
        rs = [r for r in ok if r["model"] == m]
        first = sum(1 for r in rs if re.match(r"\s*\**\s*(?:Ответ|Жауап|Answer)", r["response"] or ""))
        cut = sum(1 for r in rs if r.get("finish_reason") == "length")
        print(f"  {m:10s} answer-first {first}/{len(rs)}  cut-off {cut}  "
              f"out {sum(r['tokens_out'] or 0 for r in rs)/max(len(rs),1):6.1f}  "
              f"reasoning {sum(r['reasoning_tokens'] or 0 for r in rs)/max(len(rs),1):6.1f}  "
              f"${sum(r['cost'] or 0 for r in rs):.3f}  reasoning={rs[0]['reasoning'] if rs else None}  "
              f"returned={rs[0]['model_returned'] if rs else None}")
    for r in unparsed[:10]:
        print(f"\nUNPARSED {r['model']} {r['item_id']} {r['lang']} run {r['run']}:\n  {str(r['response'])[:300]}")
    for r in errs[:5]:
        print(f"\nERROR {r['model']} {r['item_id']} {r['lang']}: {r['error'][:300]}")

# ---------------------------------------------------------------- main
if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data"); ap.add_argument("--out")
    ap.add_argument("--models", nargs="*", default=list(MODELS), help="subset, e.g. --models gpt qwen")
    ap.add_argument("--list-models", nargs="*", metavar="WORD")
    ap.add_argument("--report")
    a = ap.parse_args()
    if a.list_models is not None:
        list_models(a.list_models)
    elif a.report:
        report(a.report)
    elif a.data and a.out:
        run(a.data, a.out, a.models)
    else:
        ap.print_help()
