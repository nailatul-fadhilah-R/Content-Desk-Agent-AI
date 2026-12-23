"""Planner -> Researcher -> Writer -> Reviewer content agent (Ollama, stdlib only)."""
import json, os, re, sys, time, urllib.parse, urllib.request
from pathlib import Path

ROOT = Path(__file__).parent
OLLAMA = os.getenv("OLLAMA_HOST_URL", "http://127.0.0.1:11434")
MODEL = os.getenv("OLLAMA_MODEL", "qwen3.5:2b")
MAX_REVISIONS = 2


def http_json(url, payload=None, timeout=600):
    data = json.dumps(payload).encode() if payload else None
    req = urllib.request.Request(url, data, {"Content-Type": "application/json",
                                             "User-Agent": "ContentAgent/1.0 (local demo)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


class Run:
    """State of one run. Every tool goes through tool(), so every call is logged."""
    def __init__(self, run_id, out_dir=ROOT / "runs"):
        self.dir = Path(out_dir) / run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.state = {"id": run_id, "status": "running", "stage": "planner", "logs": [],
                      "catches": [], "plan": {}, "sources": [], "pack": {}, "error": ""}

    def tool(self, agent, name, fn, **args):
        entry = {"n": len(self.state["logs"]) + 1, "time": time.strftime("%H:%M:%S"),
                 "agent": agent, "tool": name, "args": args, "status": "ok"}
        start = time.time()
        try:
            result = fn(**args)
            entry["result"] = str(result)[:1500]
            return result
        except Exception as e:
            entry.update(status="error", result=f"{type(e).__name__}: {e}")
            raise
        finally:
            entry["seconds"] = round(time.time() - start, 2)
            self.state["logs"].append(entry)
            with open(self.dir / "tool_calls.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(entry, ensure_ascii=False) + "\n")


# ---------- tools ----------
def llm_generate(prompt, schema=None):
    body = {"model": MODEL, "prompt": prompt, "stream": False, "think": False,
            "options": {"temperature": 0.3, "num_ctx": 8192}}
    if schema:
        body["format"] = schema
    text = http_json(f"{OLLAMA}/api/generate", body)["response"]
    text = re.sub(r"<think>.*?</think>", "", text, flags=re.S).strip()
    if not text:
        raise ValueError("Model returned an empty answer")
    return json.loads(text) if schema else text


def wikipedia_search(query):
    params = {"action": "query", "format": "json", "generator": "search", "gsrsearch": query,
              "gsrlimit": 2, "prop": "extracts", "exintro": 1, "explaintext": 1}
    data = http_json("https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(params), timeout=30)
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p["index"])
    return [{"title": p["title"], "text": p["extract"][:900],
             "url": "https://en.wikipedia.org/?curid=%d" % p["pageid"]} for p in pages if p.get("extract")]


# ---------- citation checker (deterministic) ----------
CLAIM = re.compile(r"\d|%|\b(best|first|leading|most|proven|stud(y|ies)|research|scientists?|experts?|"
                   r"boosts?|improves?|reduces?|increases?|helps?|prevents?|cures?|health\w*|benefits?|"
                   r"guarantee\w*|certified|award\w*|organic|rich in|contains?|originat\w+)\b", re.I)
CITE = re.compile(r"\[S(\d+)\]")


def sentences(line):
    line = re.sub(r"([.!?])\s*((?:\[S\d+\]\s*)+)", lambda m: " " + m[2].strip() + m[1] + " ", line)
    return [s for s in re.split(r"(?<=[.!?])\s+", line.strip()) if s]


def words(text):
    return {w[:5] for w in re.findall(r"[a-z]{4,}", text.lower())}


def problem_with(sentence, sources):
    ids = [int(i) for i in CITE.findall(sentence)]
    bare = CITE.sub("", sentence)
    if any(i < 1 or i > len(sources) for i in ids):
        return "cites a source that does not exist"
    if not ids:
        return "claim has no source" if CLAIM.search(bare) else None
    cited = " ".join(sources[i - 1]["text"] for i in ids)
    if set(re.findall(r"\d+", bare)) - set(re.findall(r"\d+", cited)):
        return "number is not in the cited source"
    if len(words(bare) & words(cited)) < 2:
        return "cited source does not match the sentence"


def check_citations(text, sources):
    return [{"sentence": s, "reason": r} for line in text.splitlines()
            for s in sentences(line) if (r := problem_with(s, sources))]


def remove_unsupported(text, sources):
    out = []
    for line in text.splitlines():
        kept = [s for s in sentences(line) if not problem_with(s, sources)]
        if kept or not line.strip():
            out.append(" ".join(kept))
    return "\n".join(out).strip()


# ---------- agents ----------
def obj(**props):
    return {"type": "object", "properties": props, "required": list(props)}


STR = {"type": "string"}
LIST = lambda n: {"type": "array", "items": STR, "minItems": n, "maxItems": n}


def planner(run, brand, topic):
    return run.tool("planner", "llm_generate", llm_generate, schema=obj(angle=STR, blog_title=STR, queries=LIST(3)),
                    prompt=f"Plan one week of content for {brand['name']} about '{topic}'. Audience: {brand['audience']}. "
                           "Return JSON: angle, blog_title (no numbers), queries (3 short Wikipedia search terms).")


def researcher(run, brand, topic, plan):
    sources = run.tool("researcher", "load_brand_facts", lambda: list(brand["facts"]))
    for query in [topic] + plan["queries"]:
        try:
            for hit in run.tool("researcher", "wikipedia_search", wikipedia_search, query=query):
                if len(sources) < 8 and hit["url"] not in {s["url"] for s in sources}:
                    sources.append(hit)
        except Exception:
            pass  # already logged; other queries can still succeed
    if len(sources) == len(brand["facts"]):
        raise RuntimeError("Web research returned nothing. Check the internet connection and the topic.")
    return sources


def rules(brand, sources):
    notes = "\n".join(f"[S{i}] {s['title']}: {s['text']}" for i, s in enumerate(sources, 1))
    return (f"You write for {brand['name']}. Voice: {brand['voice']}. Write in English.\n"
            "RULES: Use only facts from SOURCES. End every factual sentence with its tag, like [S1]. "
            f"Never invent numbers or health claims.\nSOURCES:\n{notes}\n\n")


def writer(run, brand, plan, sources):
    base = rules(brand, sources) + f"Angle: {plan['angle']}\n"
    gen = lambda p, **k: run.tool("writer", "llm_generate", llm_generate, prompt=base + p, **k)
    posts = gen("Write 3 different social media posts, under 50 words each. Return JSON {posts:[...]}.",
                schema=obj(posts=LIST(3)))["posts"]
    pack = {"blog": gen(f"Write a blog draft of 250-350 words in Markdown titled '{plan['blog_title']}' with 3 subheadings.")}
    pack.update({f"social_{i}": p for i, p in enumerate(posts, 1)})
    pack["newsletter"] = gen("Write an email newsletter of about 150 words. First line: 'Subject: ...'. End with a call to action.")
    return pack


def reviewer(run, brand, sources, pack):
    for key in pack:
        for round_no in range(MAX_REVISIONS + 1):
            issues = run.tool("reviewer", "check_citations", check_citations, text=pack[key], sources=sources)
            if round_no == 0:  # second opinion from the LLM (advisory only, never deletes)
                try:
                    found = run.tool("reviewer", "llm_fact_review", llm_generate, schema=obj(unsupported={"type": "array", "items": STR}),
                                     prompt="Copy exactly each factual sentence below that has no [S#] tag. "
                                            "Ignore greetings, opinions and calls to action.\n\n" + pack[key])["unsupported"]
                    known = {i["sentence"] for i in issues}
                    issues += [{"sentence": s, "reason": "LLM reviewer: possible unsourced claim"} for s in found
                               if len(s) > 20 and s in pack[key] and not CITE.search(s) and s not in known]
                except Exception:
                    pass  # logged; rule checker remains the gate
            if not issues:
                break
            last = round_no == MAX_REVISIONS
            action = "removed" if last else "sent back to writer"
            run.state["catches"] += [{**i, "piece": key, "round": round_no + 1,
                                      "action": "advisory" if last and i["reason"].startswith("LLM") else action} for i in issues]
            if last:
                pack[key] = run.tool("reviewer", "remove_unsupported", remove_unsupported, text=pack[key], sources=sources)
                break
            listed = "\n".join(f"- {i['sentence']} ({i['reason']})" for i in issues)
            pack[key] = run.tool("writer", "llm_revise", llm_generate, prompt=rules(brand, sources) +
                                 f"Fix these problems by adding a correct [S#] tag or deleting the sentence:\n{listed}\n\n"
                                 f"Return only the corrected text.\nTEXT:\n{pack[key]}")
        if not pack[key].strip():
            pack[key] = "(Nothing in this piece passed review. Please run again.)"
    return pack


def to_markdown(state):
    body = [f"# Weekly content pack: {state['topic']}"]
    body += [f"## {k.replace('_', ' ').title()}\n\n{v}" for k, v in state["pack"].items()]
    body.append("## Sources\n\n" + "\n".join(f"- [S{i}] {s['title']} - {s['url']}" for i, s in enumerate(state["sources"], 1)))
    body.append("## Reviewer catches\n\n" + ("\n".join(
        f"- {c['piece']} (round {c['round']}, {c['action']}): {c['reason']}: \"{c['sentence']}\"" for c in state["catches"]) or "None."))
    return "\n\n".join(body) + "\n"


def run_pipeline(run, topic, audit=False, brand=None):
    s = run.state
    s["topic"] = topic
    try:
        brand = brand or json.loads((ROOT / "brand.json").read_text(encoding="utf-8"))
        s["plan"] = planner(run, brand, topic)
        s["stage"] = "researcher"
        s["sources"] = researcher(run, brand, topic, s["plan"])
        s["stage"] = "writer"
        pack = writer(run, brand, s["plan"], s["sources"])
        if audit:  # clearly logged test sentence that the reviewer must catch
            planted = "Studies prove our tea improves focus by 87%."
            pack["blog"] = run.tool("audit", "inject_test_claim", lambda claim: f"{pack['blog']}\n\n{claim}", claim=planted)
        s["stage"] = "reviewer"
        s["pack"] = reviewer(run, brand, s["sources"], pack)
        run.tool("system", "save_file", lambda filename: (run.dir / filename).write_text(to_markdown(s), encoding="utf-8"), filename="content_pack.md")
        s.update(status="done", stage="done", markdown=to_markdown(s))
    except Exception as e:
        s.update(status="error", error=f"{type(e).__name__}: {e}")
    return s


if __name__ == "__main__":
    result = run_pipeline(Run(time.strftime("%Y%m%d-%H%M%S")), " ".join(sys.argv[1:]) or "cold brew tea")
    print(result.get("markdown") or result["error"])
