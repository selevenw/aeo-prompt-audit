#!/usr/bin/env python3
"""AEO analyzer: turns saved ChatGPT conversation JSON and Perplexity thread JSON
into one analysis.json plus readable tables.

Usage:
  python3 -I analyze.py --raw DIR [DIR ...] --brand-regex "<brand regex>" --brand-domain <brand domain> --out OUT_DIR

Every number in the deliverable must come from this script's output, not from memory.
"""
import argparse, collections, glob, json, os, re
from urllib.parse import urlparse

# Generic: nothing in this file is brand- or category-specific; the brand comes from --brand-regex/--brand-domain.
ROUNDUP_RX = re.compile(r"\b(best|top \d+|review|vs\.?|guide|ranked|tested|picks|compared|alternatives?|gift)\b", re.I)
PLATFORMS = ["amazon.com", "reddit.com", "youtube.com", "tiktok.com", "instagram.com", "facebook.com"]
CITE_RX = re.compile(r"turn\d+[a-z]+\d+")


def host(u):
    try:
        h = urlparse(u).hostname or ""
        return h[4:] if h.startswith("www.") else h
    except Exception:
        return ""


def page(u):
    try:
        p = urlparse(u)
        h = p.hostname or ""
        h = h[4:] if h.startswith("www.") else h
        return (h + p.path).rstrip("/")
    except Exception:
        return ""


def clean_text(t):
    t = re.sub(r"<Cite[^>]*/>", "", t)
    t = re.sub(r"<[^>]+>", " ", t)
    t = re.sub(r"\{[^}]*\}", " ", t)
    t = re.sub(r"\]\([^)]*\)", "]", t)
    t = re.sub(r"https?://\S+", "", t)
    return re.sub(r"\s+", " ", t).strip()


def parse_name(fn):
    # {Client}_AEO_{date}_{engine}_r{n}_p{nn}_{slug}.json
    m = re.match(r"(?P<client>[^_]+)_AEO_(?P<date>\d{4}-\d{2}-\d{2})_(?P<engine>[a-z-]+)_r(?P<run>\d+)_p(?P<pid>\d+)_(?P<slug>.+)\.json$", os.path.basename(fn))
    return m.groupdict() if m else {"engine": "unknown", "run": "1", "pid": "00", "slug": os.path.basename(fn), "date": ""}


def load_chatgpt(j):
    msgs = [n.get("message") for n in j.get("mapping", {}).values() if n.get("message")]
    msgs.sort(key=lambda m: m.get("create_time") or 0)
    user = next((m for m in msgs if m["author"]["role"] == "user"), None)
    prompt = (user["content"].get("parts") or [""])[0] if user else ""
    entries, idx, queries = [], {}, []
    for m in msgs:
        md = m.get("metadata") or {}
        for g in md.get("search_result_groups") or []:
            for e in g.get("entries") or []:
                entries.append(e)
                r = e.get("ref_id")
                if r:
                    idx[f"turn{r['turn_index']}{r['ref_type']}{r['ref_index']}"] = e
        # older format kept the fan-out queries
        def walk(o):
            if isinstance(o, dict):
                for k, v in o.items():
                    if k == "search_query" and isinstance(v, list):
                        queries.extend(q.get("q") for q in v if isinstance(q, dict) and q.get("q"))
                    elif k in ("queries", "search_queries") and isinstance(v, list):
                        queries.extend(q for q in v if isinstance(q, str))
                    walk(v)
            elif isinstance(o, list):
                for x in o:
                    walk(x)
        walk(md)
        if m.get("recipient", "").startswith("web") and m["content"].get("parts"):
            queries.extend(re.findall(r'"q"\s*:\s*"([^"]+)"', "".join(p for p in m["content"]["parts"] if isinstance(p, str))))
    finals = [m for m in msgs if m["author"]["role"] == "assistant" and m["content"].get("content_type") == "text"]
    # first user turn's answer only: the longest assistant text before any second user turn
    second_user = next((m for m in msgs if m["author"]["role"] == "user" and m is not user), None)
    if second_user:
        finals = [m for m in finals if (m.get("create_time") or 0) < (second_user.get("create_time") or 1e18)]
    answer = max(("".join(p for p in m["content"].get("parts", []) if isinstance(p, str)) for m in finals), key=len, default="")
    refs = list(dict.fromkeys(CITE_RX.findall(answer)))
    cited = [idx[r]["url"] for r in refs if r in idx]
    return {
        "prompt": prompt,
        "answer_raw": answer,
        "retrieved": [{"url": e.get("url", ""), "title": e.get("title", ""), "snippet": e.get("snippet", "")} for e in entries],
        "cited": cited,
        "cite_refs": len(refs),
        "cite_unmapped": len([r for r in refs if r not in idx]),
        "queries": list(dict.fromkeys(q for q in queries if q)),
        "memory": (j.get("memory_scope") or ""),
        "product_cards": len(re.findall(r"turn\d+product\d+", answer)),
        "card_merchants": re.findall(r'"merchants?"\s*:\s*"([^"]{2,40})"', json.dumps(j)),
        "brand_in_cards": None,
    }


def load_perplexity(j):
    e = (j.get("entries") or [{}])[0]
    web = []
    def walk(o):
        if isinstance(o, dict):
            for k, v in o.items():
                if k == "web_results" and isinstance(v, list):
                    web.extend(v)
                walk(v)
        elif isinstance(o, list):
            for x in o:
                walk(x)
    walk(e.get("blocks") or [])
    answer = ""
    for b in e.get("blocks") or []:
        mb = b.get("markdown_block")
        if mb and mb.get("answer"):
            answer = mb["answer"] if len(mb["answer"]) > len(answer) else answer
    steps = []
    for b in e.get("blocks") or []:
        pb = b.get("plan_block") or {}
        for s in pb.get("steps") or []:
            for k in ("search_web_content", "web_search_content"):
                c = s.get(k) or {}
                for q in c.get("queries") or []:
                    steps.append(q.get("query") if isinstance(q, dict) else q)
    seen, uniq = set(), []
    for w in web:
        u = w.get("url", "")
        if u and u not in seen:
            seen.add(u)
            uniq.append({"url": u, "title": w.get("name", ""), "snippet": w.get("snippet", "")})
    # Perplexity cites its web results by index [1]..[n]; treat cited = results referenced in the answer
    nums = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
    cited = [uniq[n - 1]["url"] for n in sorted(nums) if 0 < n <= len(uniq)] or [w["url"] for w in uniq]
    return {
        "prompt": e.get("query_str", ""),
        "answer_raw": answer,
        "retrieved": uniq,
        "cited": cited,
        "cite_refs": len(nums),
        "cite_unmapped": 0,
        "queries": [q for q in steps if q],
        "memory": "personalized" if e.get("personalized") else "off",
        "product_cards": 0, "card_merchants": [], "brand_in_cards": None,
    }


def numbered_picks(answer):
    picks = []
    for m in re.finditer(r"\*\*(\d+)\.\s*(?:<Entity[^>]*value=\"([^\"]+)\"[^>]*/>|\[([^\]]+)\]|([^*<\n]+))", answer):
        name = (m.group(2) or m.group(3) or m.group(4) or "").strip()
        picks.append((int(m.group(1)), re.sub(r"\(.*$", "", name).strip()))
    return picks


def labels(answer):
    out = []
    rx = re.compile(r"\*\*\d+\.\s*(?:<Entity[^>]*value=\"([^\"]+)\"[^>]*/>|\[([^\]]+)\]|([^*<\n]+))\*\*[\s\S]{0,160}?(?:size=\"sm\">|<caption>|— )([^<\n{]{4,80})")
    for m in rx.finditer(answer):
        name = (m.group(1) or m.group(2) or m.group(3) or "").strip()
        lab = m.group(4).strip()
        if lab and not lab.startswith("{"):
            out.append({"product": name, "label": lab})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", nargs="+", required=True)
    ap.add_argument("--brand-regex", required=True)
    ap.add_argument("--brand-domain", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    brx = re.compile(a.brand_regex, re.I)
    os.makedirs(a.out, exist_ok=True)

    rows = []
    for d in a.raw:
        for fn in sorted(glob.glob(os.path.join(d, "*.json"))):
            j = json.load(open(fn))
            meta = parse_name(fn)
            if "mapping" in j:
                r = load_chatgpt(j)
            elif "entries" in j:
                r = load_perplexity(j)
            else:
                continue
            r.update(meta)
            r["file"] = os.path.basename(fn)
            rows.append(r)

    dom = collections.defaultdict(lambda: {"chats_read": 0, "chats_cited": 0, "cited_without_brand": 0, "reads": 0})
    brand_pages = collections.defaultdict(lambda: {"reads": 0, "chats_read": 0, "chats_cited": 0})
    other_pages = collections.defaultdict(lambda: {"title": "", "chats_cited": 0, "prompts": set()})
    roundups = collections.defaultdict(lambda: {"chats": set(), "brand": False})
    comp = collections.Counter()
    plat = collections.Counter()
    all_labels, objections, per_prompt = [], [], []
    merch = collections.Counter()

    for r in rows:
        ans = r["answer_raw"]
        brand_in = bool(brx.search(ans))
        picks = numbered_picks(ans)
        brand_rank = next((n for n, name in picks if brx.search(name)), None)
        read_hosts = {host(x["url"]) for x in r["retrieved"]}
        cited_hosts = {host(u) for u in r["cited"]}
        for x in r["retrieved"]:
            h = host(x["url"])
            dom[h]["reads"] += 1
            for p in PLATFORMS:
                # amazon.com retail only (music./aws./wfm. are not product pages); other platforms any subdomain
                if h == p or (p != "amazon.com" and h.endswith("." + p)):
                    plat[p] += 1
            if a.brand_domain in h:
                brand_pages[page(x["url"])]["reads"] += 1
            if ROUNDUP_RX.search(x["title"] or "") and "/products/" not in x["url"] and a.brand_domain not in h:
                k = (h, (x["title"] or "")[:90])
                roundups[k]["chats"].add(r["file"])
                if brx.search((x["title"] or "") + " " + (x["snippet"] or "")):
                    roundups[k]["brand"] = True
        for h in read_hosts:
            dom[h]["chats_read"] += 1
        for h in cited_hosts:
            dom[h]["chats_cited"] += 1
            if not brand_in:
                dom[h]["cited_without_brand"] += 1
        for pg in {page(x["url"]) for x in r["retrieved"] if a.brand_domain in host(x["url"])}:
            brand_pages[pg]["chats_read"] += 1
        for pg in {page(u) for u in r["cited"]}:
            if a.brand_domain in pg:
                brand_pages[pg]["chats_cited"] += 1
            else:
                other_pages[pg]["chats_cited"] += 1
                other_pages[pg]["prompts"].add(r["prompt"][:40])
        for x in r["retrieved"]:
            pg = page(x["url"])
            if pg in other_pages and not other_pages[pg]["title"]:
                other_pages[pg]["title"] = (x["title"] or "")[:80]
        for n, name in picks:
            if not brx.search(name):
                comp[" ".join(name.split()[:3])] += 1
        for lab in labels(ans):
            lab["prompt"] = r["prompt"][:60]
            lab["is_brand"] = bool(brx.search(lab["product"]))
            all_labels.append(lab)
        if brand_in:
            for s in re.split(r"(?<=[.!?])\s+", clean_text(ans)):
                if brx.search(s):
                    if re.search(r"\b(however|but|downside|drawback|less|lower|weak|modest|not ideal|only|expensive|pric|sugar|melt|wrapper|insufficient|no water|requires)\b", s, re.I):
                        objections.append({"prompt": r["prompt"][:60], "text": s[:260]})
        per_prompt.append({
            "file": r["file"], "engine": r["engine"], "run": r["run"], "pid": r["pid"], "prompt": r["prompt"],
            "memory": r["memory"], "brand_in_answer": brand_in, "brand_rank": brand_rank,
            "top_picks": [name for _, name in picks[:5]],
            "retrieved": len(r["retrieved"]), "domains_read": len(read_hosts), "cited": len(r["cited"]),
            "brand_pages_read": sum(1 for x in r["retrieved"] if a.brand_domain in host(x["url"])),
            "brand_pages_cited": sum(1 for u in r["cited"] if a.brand_domain in host(u)),
            "queries": r["queries"],
            "product_cards": r.get("product_cards", 0),
        })
        for mname in r.get("card_merchants", []):
            merch[mname] += 1

    out = {
        "brand_regex": a.brand_regex, "brand_domain": a.brand_domain,
        "chats": len(rows),
        "summary": {
            "brand_in_answer": sum(p["brand_in_answer"] for p in per_prompt),
            "brand_rank_1": sum(1 for p in per_prompt if p["brand_rank"] == 1),
            "brand_ranked_any": sum(1 for p in per_prompt if p["brand_rank"]),
            "chats_with_queries": sum(1 for p in per_prompt if p["queries"]),
        },
        "per_prompt": per_prompt,
        "domains": sorted(({"domain": k, **v} for k, v in dom.items()), key=lambda x: (-x["chats_cited"], -x["chats_read"])),
        "brand_pages": sorted(({"page": k, **v} for k, v in brand_pages.items()), key=lambda x: (-x["chats_cited"], -x["chats_read"])),
        "competitor_pages_cited": sorted(({"page": k, "title": v["title"], "chats_cited": v["chats_cited"], "prompts": sorted(v["prompts"])} for k, v in other_pages.items()), key=lambda x: -x["chats_cited"])[:80],
        "roundups": sorted(({"domain": k[0], "title": k[1], "chats": len(v["chats"]), "brand_present": v["brand"]} for k, v in roundups.items()), key=lambda x: -x["chats"]),
        "competitor_picks": comp.most_common(60),
        "labels": all_labels,
        "objections": objections,
        "platforms": dict(plat),
        "shopping_cards": {"chats_with_cards": sum(1 for p in per_prompt if p["product_cards"]), "merchants": merch.most_common(20)},
        "read_never_cited": sorted(({"domain": k, "chats_read": v["chats_read"]} for k, v in dom.items() if v["chats_cited"] == 0 and v["chats_read"] >= 3), key=lambda x: -x["chats_read"]),
    }
    json.dump(out, open(os.path.join(a.out, "analysis.json"), "w"), indent=1, default=list)
    s = out["summary"]
    print(f"chats={out['chats']} brand_in_answer={s['brand_in_answer']} rank1={s['brand_rank_1']} ranked={s['brand_ranked_any']} with_queries={s['chats_with_queries']}")


if __name__ == "__main__":
    main()
