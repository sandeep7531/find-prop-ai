from fastapi import FastAPI, Query
from duckduckgo_search import DDGS
from typing import List, Dict
from urllib.parse import urlparse

app = FastAPI()

# --- Scoring config and function remain the same ---
SCORING_CONFIG = {
    "content_keywords": { "rent": 2, "lease": 2, "sale": 2, "buy": 2, "for rent": 3, "for sale": 3, "bhk": 2, "bedroom": 2, "furnished": 2, "rera": 2, "property": 1, "flat": 1, "apartment": 1, "villa": 1, "house": 1, "sqft": 1 },
    "url_hints": { "99acres": 5, "magicbricks": 5, "nobroker": 5, "housing.com": 5, "makaan": 4, "commonfloor": 4, "olx.in": 2, "quikr.com": 2, "/property-for-rent/": 3, "/property-for-sale/": 3, ".in": 1 },
    "negative_keywords": { "news": -10, "jobs": -10, "career": -10, "trends": -5, "article": -5, "report": -5, "policy": -5, "guide": -4, "blog": -4 }
}

def score_result(result: Dict, config: Dict) -> int:
    score = 0
    text = (result.get("title", "") + " " + result.get("body", "")).lower()
    url = result.get("href", "").lower()
    for keyword, weight in config["content_keywords"].items():
        if keyword in text: score += weight
    for hint, weight in config["url_hints"].items():
        if hint in url: score += weight
    for keyword, penalty in config["negative_keywords"].items():
        if keyword in text: score += penalty
    return score

@app.get("/search")
def ddg_search(q: str = Query(..., description="The smart query from the Node.js orchestrator"),
               max_results: int = Query(7, description="The maximum number of high-quality results to return")):
    
    high_quality_sites = ["site:99acres.com", "site:magicbricks.com", "site:housing.com", "site:nobroker.in"]
    site_query = " OR ".join(high_quality_sites)
    forceful_query = f"({site_query}) {q}"
    
    print(f"✅ Executing search with original query: '{q}'")
    print(f"⚡ Primary (forceful) query: '{forceful_query}'")

    text_results: List[Dict] = []
    image_results: List[Dict] = []

    try:
        with DDGS() as ddgs:
            # --- NEW: Two-Step Search Strategy ---
            # 1. Attempt the high-quality, forceful search first.
            text_results = list(ddgs.text(forceful_query, region="in-en", max_results=max_results * 4))

            # 2. If it fails, run the broader, fallback search.
            if not text_results:
                print("⚠️ Forceful query yielded no results. Trying a broader search...")
                text_results = list(ddgs.text(q, region="in-en", max_results=max_results * 4))
            
            # We can use the broader query for images as it's more likely to find something.
            image_results = list(ddgs.images(q, region="in-en", size="Medium", max_results=20))

    except Exception as e:
        print(f"❌ Error during DDGS search: {e}")
        return {"error": "Failed to fetch search results.", "results": []}

    # The rest of the function remains the same
    image_map = {}
    for img in image_results:
        try:
            domain = urlparse(img['url']).netloc.replace("www.", "")
            if domain not in image_map: image_map[domain] = img['image']
        except Exception: continue

    scored_results = [{"title": r.get("title"), "href": r.get("href"), "body": r.get("body"), "score": score_result(r, SCORING_CONFIG)} for r in text_results]
    relevant_results = [r for r in scored_results if r["score"] > 2]
    sorted_results = sorted(relevant_results, key=lambda x: x["score"], reverse=True)

    final_results = []
    for res in sorted_results[:max_results]:
        try:
            res_domain = urlparse(res['href']).netloc.replace("www.", "")
            res["image_url"] = image_map.get(res_domain, None)
            final_results.append(res)
        except Exception:
            res["image_url"] = None
            final_results.append(res)

    print(f"📊 Found {len(text_results)} text results. Filtered down to {len(final_results)} relevant results.")
    
    return {"results": final_results}

