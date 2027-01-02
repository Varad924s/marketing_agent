import json
import re
from typing import List, Dict, Optional, Any
from serpapi import GoogleSearch
from config.settings import config  # ✅ import your config file


# --- TOOL DEFINITIONS ---
def google_search_tool(query: str, manager_log_func: callable, num_results: int = 3) -> List[Dict[str, str]]:
    """A tool to perform a Google Search using the Serper API with robust logging."""
    manager_log_func(f"Executing Google Search for: '{query}'")
    try:
        # ✅ Always use key from config
        api_key = config.SERPER_API_KEY
        if not api_key or api_key.strip() == "":
            raise ValueError("Serper API key not configured in config.system")

        params = {"q": query, "api_key": api_key, "engine": "google"}
        search = GoogleSearch(params)
        results = search.get_dict()

        if "error" in results:
            raise ValueError(f"Serper API returned an error: {results['error']}")

        if "organic_results" in results:
            manager_log_func("Search successful. Found organic results.")
            return [
                {
                    "title": r.get("title", "No Title"),
                    "snippet": r.get("snippet", "No Snippet"),
                    "link": r.get("link", "")
                }
                for r in results["organic_results"][:num_results]
            ]
        
        manager_log_func("Search successful, but no organic results found.")
        return []
    except Exception as e:
        error_message = f"Google Search tool failed: {e}"
        manager_log_func(f"ERROR: {error_message}")
        return [{"title": "Search Failed", "snippet": error_message}]


def _extract_json_from_llm(text: str) -> Optional[Dict[str, Any]]:
    """Robustly extracts a JSON object from a string that might contain other text."""
    match = re.search(r'\{.*\}', text, re.DOTALL)
    if not match:
        return None
    try:
        return json.loads(match.group(0))
    except json.JSONDecodeError:
        return None
