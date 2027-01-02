"""
Enhanced LLM Brain / Planner interface for MarketMind.

Key Features:
- Smart, flexible intent classification and planning
- Dynamic agent selection based on user requests
- Support for diverse workflows without rigid sequences
- Proactive and context-aware plan generation

Function:
    propose_plans(goal: str, context: dict, run_id: str, max_candidates: int=2) -> dict

Behavior:
  - Analyzes user intent and creates appropriate workflows
  - Dynamically selects agents based on request type
  - Supports direct agent calls (e.g., competitor research without data analysis)
  - Falls back gracefully through multiple AI providers
"""

import os
import json
import time
import uuid
from typing import Dict, Any, Optional
from memory.enhanced_memory import get_plan_for_run, write_short

import google.generativeai as genai

try:
    import openai
except Exception:
    openai = None

try:
    import requests
except Exception:
    requests = None

# Import config with your Gemini key
from config.settings import config

# Configure Gemini once
genai.configure(api_key=config.GOOGLE_API_KEY)

# -----------------------
# Helpers
# -----------------------
def _log(msg: str, log_func=print):
    ts = time.strftime("%Y-%m-%d %H:%M:%S")
    log_func(f"[LLM-BRAIN] [{ts}] {msg}")

def _safe_json_extract(text: str) -> Optional[dict]:
    if not text:
        return None
    start = text.find("{")
    end = text.rfind("}")
    if start == -1 or end == -1 or end <= start:
        return None
    candidate = text[start:end + 1]
    try:
        return json.loads(candidate)
    except Exception:
        return None

def _validate_plan_schema(plans: Dict[str, Any]) -> bool:
    if not isinstance(plans, dict):
        return False
    if "plan_id" not in plans or "candidates" not in plans:
        return False
    if not isinstance(plans["candidates"], list) or not plans["candidates"]:
        return False
    for c in plans["candidates"]:
        if "candidate_id" not in c or "steps" not in c:
            return False
        if not isinstance(c["steps"], list):
            return False
        for s in c["steps"]:
            if not all(k in s for k in ("step_id", "agent", "action", "params")):
                return False
    return True

# -----------------------
# Gemini caller
# -----------------------
def _call_gemini(prompt: str, model: str = "gemini-1.5-flash") -> str:
    model = genai.GenerativeModel(model)
    response = model.generate_content(prompt)
    return getattr(response, "text", str(response))

# -----------------------
# Enhanced Intent Classification
# -----------------------
def _classify_user_intent(goal: str, context: dict, log_func=print) -> Dict[str, Any]:
    """Enhanced intent classification with context awareness, now with Mastodon and Data Q&A support"""

    goal_lower = goal.lower().strip()

    # Mastodon/social post analysis detection
    mastodon_keywords = [
        "mastodon", "post history", "top hashtags", "best posting times",
        "analyze my mastodon", "mastodon engagement", "mastodon stats"
    ]
    if any(word in goal_lower for word in mastodon_keywords):
        return {
            "intent": "mastodon_analysis",
            "confidence": 0.9,
            "requires_workflow": True,
            "task_type": "mastodon_analysis",
            "primary_agent": "mastodon_agent",
            "workflow_complexity": "simple",
            "suggested_next_steps": [
                "Create Mastodon content",
                "Analyze engagement trends"
            ]
        }

    # Data Q&A detection (after data loaded)
    data_qa_keywords = ["average", "total", "which", "who", "how"]
    if context.get("csv_present") and any(word in goal_lower for word in data_qa_keywords):
        return {
            "intent": "data_qa",
            "confidence": 0.9,
            "requires_workflow": True,
            "task_type": "data_qa",
            "primary_agent": "data_analyst",
            "workflow_complexity": "simple",
            "suggested_next_steps": [
                "Ask another question",
                "Create strategy from insights"
            ]
        }

    # --- Original intent classification logic below ---

    # Greetings
    if any(word in goal_lower for word in ["hi", "hello", "hey", "good morning", "good afternoon", "good evening"]):
        return {
            "intent": "greeting",
            "confidence": 0.9,
            "requires_workflow": False,
            "conversational_response": "Hello! I'm your AI marketing assistant. I can help with data analysis, competitor research, strategy creation, and social media content. What would you like to work on?",
            "task_type": "none",
            "primary_agent": "none",
            "workflow_complexity": "simple",
            "suggested_next_steps": ["Upload data for analysis", "Research competitors", "Create marketing strategy", "Generate social content"]
        }

    # Goodbyes
    elif any(word in goal_lower for word in ["bye", "goodbye", "see you", "thanks", "thank you"]):
        return {
            "intent": "goodbye", 
            "confidence": 0.9,
            "requires_workflow": False,
            "conversational_response": "Goodbye! Feel free to come back anytime for marketing assistance.",
            "task_type": "none",
            "primary_agent": "none",
            "workflow_complexity": "simple",
            "suggested_next_steps": []
        }

    # Direct competitor research requests
    elif any(phrase in goal_lower for phrase in ["competitor", "competition", "who are my competitors", "research competitors", "competitor analysis"]):
        return {
            "intent": "competitor_research",
            "confidence": 0.9,
            "requires_workflow": True,
            "task_type": "research",
            "primary_agent": "google_ads_specialist",
            "workflow_complexity": "simple",
            "suggested_next_steps": ["Create strategy based on research", "Generate competitive content", "Plan marketing campaigns"]
        }

    # Data analysis requests
    elif any(word in goal_lower for word in ["analyze", "analysis", "csv", "data", "sales", "revenue"]):
        # Check if also wants strategy
        if any(word in goal_lower for word in ["strategy", "recommend", "suggest", "plan", "improve"]):
            return {
                "intent": "data_analysis",
                "confidence": 0.9,
                "requires_workflow": True,
                "task_type": "analysis_strategy",
                "primary_agent": "data_analyst",
                "workflow_complexity": "medium",
                "suggested_next_steps": ["Generate marketing strategy", "Create competitor analysis", "Develop social content"]
            }
        else:
            return {
                "intent": "data_analysis",
                "confidence": 0.8,
                "requires_workflow": True,
                "task_type": "analysis",
                "primary_agent": "data_analyst",
                "workflow_complexity": "simple",
                "suggested_next_steps": ["Create strategy from insights", "Research competitors", "Generate content"]
            }

    # Strategy-only requests
    elif any(phrase in goal_lower for phrase in ["marketing strategy", "create strategy", "strategy", "marketing plan"]) and not any(word in goal_lower for word in ["post", "publish", "social"]):
        return {
            "intent": "strategy_only",
            "confidence": 0.8,
            "requires_workflow": True,
            "task_type": "strategy",
            "primary_agent": "creative_strategist",
            "workflow_complexity": "simple",
            "suggested_next_steps": ["Create social media content", "Research competitors", "Plan campaigns"]
        }

    # Content creation and publishing
    elif any(word in goal_lower for word in ["create", "post", "social media", "content", "write", "publish", "generate post"]):
        return {
            "intent": "content_creation",
            "confidence": 0.8,
            "requires_workflow": True, 
            "task_type": "content_generation",
            "primary_agent": "creative_strategist",
            "workflow_complexity": "medium",
            "suggested_next_steps": ["Post to social media", "Create additional content", "Analyze performance"]
        }

    # Full marketing campaigns
    elif any(phrase in goal_lower for phrase in ["campaign", "launch", "marketing campaign", "comprehensive marketing", "full marketing"]):
        return {
            "intent": "marketing_campaign",
            "confidence": 0.8,
            "requires_workflow": True,
            "task_type": "campaign",
            "primary_agent": "google_ads_specialist",
            "workflow_complexity": "complex",
            "suggested_next_steps": ["Execute campaign", "Monitor performance", "Optimize based on results"]
        }

    # Questions and help
    elif any(word in goal_lower for word in ["what", "how", "why", "can you", "help me", "?"]):
        return {
            "intent": "question",
            "confidence": 0.7,
            "requires_workflow": False,
            "conversational_response": "I'm here to help with marketing tasks like:\n• Data analysis (upload CSV files)\n• Competitor research and analysis\n• Marketing strategy creation\n• Social media content generation\n• Campaign planning and execution\n\nWhat specific task would you like help with?",
            "task_type": "none",
            "primary_agent": "none",
            "workflow_complexity": "simple",
            "suggested_next_steps": ["Upload data", "Ask about competitors", "Request strategy", "Create content"]
        }

    # Default casual chat
    else:
        return {
            "intent": "casual_chat",
            "confidence": 0.6,
            "requires_workflow": False,
            "conversational_response": "I'm your marketing AI assistant. I can help with data analysis, competitor research, strategy creation, and content generation. What would you like to work on?",
            "task_type": "none",
            "primary_agent": "none",
            "workflow_complexity": "simple",
            "suggested_next_steps": ["Tell me your business goals", "Upload sales data", "Ask about competitors"]
        }

# -----------------------
# Smart Dynamic Planner
# -----------------------
def _create_smart_plan(goal: str, context: dict, intent_data: dict, run_id: str, log_func) -> Dict[str, Any]:
    """Create smart, dynamic plans based on intent and context, now with Mastodon and Data Q&A support"""

    task_type = intent_data.get("task_type", "")
    primary_agent = intent_data.get("primary_agent", "")
    workflow_complexity = intent_data.get("workflow_complexity", "simple")

    steps = []
    rationale = ""

    # Mastodon analysis branch
    if primary_agent == "mastodon_agent":
        steps.append({
            "step_id": "s1",
            "agent": "mastodon_agent",
            "action": "analyze_and_suggest",
            "params": {"run_id": run_id}
        })
        rationale = "Direct Mastodon post history analysis"

    # Data Q&A branch
    elif primary_agent == "data_analyst" and task_type == "data_qa":
        steps.append({
            "step_id": "s1",
            "agent": "data_analyst",
            "action": "answer_question",
            "params": {"question": goal, "run_id": run_id}
        })
        rationale = "Direct data Q&A workflow"

    # Direct single-agent workflows
    elif workflow_complexity == "simple" and primary_agent != "none":
        if primary_agent == "google_ads_specialist":
            # Direct competitor research
            steps.append({
                "step_id": "s1",
                "agent": "google_ads_specialist",
                "action": "research_campaign",
                "params": {"goal": goal, "run_id": run_id}
            })
            rationale = "Direct competitor research workflow"

        elif primary_agent == "data_analyst":
            # Direct data analysis
            steps.append({
                "step_id": "s1",
                "agent": "data_analyst",
                "action": "analyze_csv",
                "params": {"file": context.get("csv_path"), "run_id": run_id}
            })
            rationale = "Direct data analysis workflow"

        elif primary_agent == "creative_strategist":
            # Direct strategy creation
            steps.append({
                "step_id": "s1",
                "agent": "creative_strategist",
                "action": "generate_strategy",
                "params": {"goal": goal, "context": context.get("context_for_strategist", ""), "run_id": run_id}
            })
            rationale = "Direct strategy creation workflow"

    # Medium complexity workflows
    elif workflow_complexity == "medium":
        if task_type == "analysis_strategy":
            # Analysis + Strategy
            steps.extend([
                {
                    "step_id": "s1",
                    "agent": "data_analyst",
                    "action": "analyze_csv",
                    "params": {"file": context.get("csv_path"), "run_id": run_id}
                },
                {
                    "step_id": "s2",
                    "agent": "creative_strategist",
                    "action": "generate_strategy",
                    "params": {"goal": goal, "context": "Data analysis completed", "run_id": run_id}
                }
            ])
            rationale = "Analysis and strategy workflow"

        elif task_type == "content_generation":
            # Content creation + publishing
            steps.extend([
                {
                    "step_id": "s1",
                    "agent": "creative_strategist",
                    "action": "create_content",
                    "params": {"goal": goal, "context": context.get("context_for_strategist", ""), "run_id": run_id}
                },
                {
                    "step_id": "s2",
                    "agent": "action_agent",
                    "action": "publish",
                    "params": {"run_id": run_id, "requires_user_confirmation": True, "platform_options": ["linkedin", "mastodon"]}
                }
            ])
            rationale = "Content creation and publishing workflow"

    # Complex workflows
    elif workflow_complexity == "complex":
        if task_type == "campaign":
            # Full marketing campaign
            campaign_steps = []

            # Add data analysis if CSV is present
            if context.get("csv_present"):
                campaign_steps.append({
                    "step_id": "s1",
                    "agent": "data_analyst",
                    "action": "analyze_csv",
                    "params": {"file": context.get("csv_path"), "run_id": run_id}
                })

            # Add competitor research
            step_num = len(campaign_steps) + 1
            campaign_steps.append({
                "step_id": f"s{step_num}",
                "agent": "google_ads_specialist",
                "action": "research_campaign",
                "params": {"goal": goal, "run_id": run_id}
            })

            # Add strategy creation
            step_num += 1
            campaign_steps.append({
                "step_id": f"s{step_num}",
                "agent": "creative_strategist",
                "action": "generate_strategy",
                "params": {"goal": goal, "context": "Research completed", "run_id": run_id}
            })

            # Add content creation
            step_num += 1
            campaign_steps.append({
                "step_id": f"s{step_num}",
                "agent": "creative_strategist",
                "action": "create_content",
                "params": {"goal": goal, "context": "Strategy completed", "run_id": run_id}
            })

            # Add publishing
            step_num += 1
            campaign_steps.append({
                "step_id": f"s{step_num}",
                "agent": "action_agent",
                "action": "publish",
                "params": {"run_id": run_id, "requires_user_confirmation": True, "platform_options": ["linkedin", "mastodon"]}
            })

            steps = campaign_steps
            rationale = "Comprehensive marketing campaign workflow"

    # Fallback if no steps were created
    if not steps:
        steps.append({
            "step_id": "s1",
            "agent": "creative_strategist",
            "action": "generate_strategy",
            "params": {"goal": goal, "context": "", "run_id": run_id}
        })
        rationale = "Default strategy workflow"

    return {
        "plan_id": f"smart_{run_id}",
        "candidates": [{
            "candidate_id": f"smart_{run_id}",
            "steps": steps,
            "estimated_cost": 0.1 * len(steps),
            "estimated_risk": "low" if len(steps) <= 2 else "medium",
            "rationale": rationale,
            "workflow_complexity": workflow_complexity,
            "suggested_next_steps": intent_data.get("suggested_next_steps", [])
        }],
        "intent": intent_data.get("intent"),
        "task_type": task_type,
        "primary_agent": primary_agent
    }

# -----------------------
# External LLM callers   
# -----------------------
def _call_openai_chat(prompt: str, model: str = "gpt-4", temperature: float = 0.0) -> str:
    if openai is None:
        raise RuntimeError("openai package not installed")
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        raise RuntimeError("OPENAI_API_KEY not set")
    openai.api_key = key
    resp = openai.ChatCompletion.create(
        model=model,
        messages=[
            {"role": "system", "content": "You are an expert marketing planner that creates smart, flexible workflows based on user intent."},
            {"role": "user", "content": prompt}
        ],
        temperature=temperature,
        max_tokens=1500
    )
    return resp["choices"][0]["message"]["content"]

def _call_ollama(prompt: str, model: str = "llama2", ollama_url: Optional[str] = None) -> str:
    if requests is None:
        raise RuntimeError("requests package not installed")
    url = ollama_url or os.environ.get("OLLAMA_URL") or "http://localhost:11434"
    endpoint = f"{url}/api/generate"
    payload = {"model": model, "prompt": prompt, "stream": False, "max_tokens": 1024}
    r = requests.post(endpoint, json=payload, timeout=60)
    r.raise_for_status()
    data = r.json()
    if isinstance(data, dict) and "response" in data:
        return data["response"]
    if isinstance(data, dict) and "text" in data:
        return data["text"]
    return str(data)

# -----------------------
# Legacy fallback planner
# -----------------------
def _default_propose_plans(goal: str, context: dict, run_id: str, max_candidates: int = 2) -> Dict[str, Any]:
    """Legacy fallback logic with basic workflow, now with Mastodon and Data Q&A support"""

    steps = []

    # Mastodon analysis
    mastodon_keywords = [
        "mastodon", "post history", "top hashtags", "best posting times",
        "analyze my mastodon", "mastodon engagement", "mastodon stats"
    ]
    goal_lower = goal.lower().strip()
    if any(word in goal_lower for word in mastodon_keywords):
        steps.append({
            "step_id": "s1",
            "agent": "mastodon_agent",
            "action": "analyze_and_suggest",
            "params": {"run_id": run_id}
        })
        return {
            "plan_id": f"fallback_{run_id}",
            "candidates": [{
                "candidate_id": f"fallback_{run_id}",
                "steps": steps,
                "estimated_cost": 0.1,
                "estimated_risk": "low",
                "rationale": "Fallback Mastodon analysis"
            }]
        }

    # Data Q&A
    data_qa_keywords = ["average", "total", "which", "who", "how"]
    if context.get("csv_present") and any(word in goal_lower for word in data_qa_keywords):
        steps.append({
            "step_id": "s1",
            "agent": "data_analyst",
            "action": "answer_question",
            "params": {"question": goal, "run_id": run_id}
        })
        return {
            "plan_id": f"fallback_{run_id}",
            "candidates": [{
                "candidate_id": f"fallback_{run_id}",
                "steps": steps,
                "estimated_cost": 0.1,
                "estimated_risk": "low",
                "rationale": "Fallback data Q&A"
            }]
        }

    # Data analysis step (if CSV provided)
    if context.get("csv_present"):
        steps.append({
            "step_id": "s1",
            "agent": "data_analyst",
            "action": "analyze_csv",
            "params": {"file": context.get("csv_path"), "run_id": run_id}
        })

    # Research step (if needed)
    if context.get("needs_research"):
        steps.append({
            "step_id": "s2",
            "agent": "google_ads_specialist", 
            "action": "research_campaign",
            "params": {"goal": goal, "run_id": run_id}
        })

    # Strategy step
    steps.append({
        "step_id": "s3",
        "agent": "creative_strategist",
        "action": "generate_strategy", 
        "params": {"goal": goal, "context": context.get("context_for_strategist", ""), "run_id": run_id}
    })

    return {
        "plan_id": f"fallback_{run_id}",
        "candidates": [{
            "candidate_id": f"fallback_{run_id}",
            "steps": steps,
            "estimated_cost": 0.1,
            "estimated_risk": "low",
            "rationale": "Fallback plan with standard marketing workflow"
        }]
    }

# -----------------------
# Public API
# -----------------------
def propose_plans(goal: str, context: dict, run_id: str, max_candidates: int = 2, log_func=print) -> Dict[str, Any]:
    """Enhanced smart planner that creates dynamic, flexible workflows"""

    if not isinstance(context, dict):
        context = {}

    # STEP 1: Enhanced intent classification with context
    intent_data = _classify_user_intent(goal, context, log_func)

    # STEP 2: If no workflow needed, return conversational response
    if not intent_data.get("requires_workflow", False):
        return {
            "plan_id": f"conversation_{run_id}",
            "intent": intent_data.get("intent"),
            "response_type": "conversational",
            "message": intent_data.get("conversational_response"),
            "requires_workflow": False,
            "suggested_next_steps": intent_data.get("suggested_next_steps", [])
        }

    # STEP 3: Try advanced LLM planning for complex scenarios
    task_type = intent_data.get("task_type", "")
    primary_agent = intent_data.get("primary_agent", "")

    enhanced_prompt = f"""
    Create a smart marketing workflow for: "{goal}"

    Intent Analysis:
    - Intent: {intent_data.get('intent')}
    - Task Type: {task_type}
    - Primary Agent: {primary_agent}
    - Complexity: {intent_data.get('workflow_complexity')}

    Context: {json.dumps(context)}

    Available Agents:
    - data_analyst: CSV analysis, insights generation
    - google_ads_specialist: competitor research, campaign research
    - creative_strategist: strategy creation, content generation
    - mastodon_agent: Mastodon/social post analysis
    - action_agent: social media publishing, user interactions

    Create an efficient workflow that:
    1. Uses only necessary agents for the specific request
    2. Avoids unnecessary steps (e.g., don't analyze data if user only wants competitors)
    3. Provides logical next step suggestions
    4. Supports proactive user engagement

    Return JSON with: 'plan_id', 'candidates' array with 'candidate_id', 'steps' array (step_id, agent, action, params), 'estimated_cost', 'estimated_risk', 'rationale'.
    """

    # Try Gemini first
    try:
        _log("Attempting enhanced Gemini planner...", log_func)
        gem_text = _call_gemini(enhanced_prompt)
        parsed = _safe_json_extract(gem_text)
        if parsed and _validate_plan_schema(parsed):
            _log("Parsed valid smart plan from Gemini.", log_func)
            # Add intent metadata
            parsed["intent"] = intent_data.get("intent")
            parsed["task_type"] = task_type
            parsed["primary_agent"] = primary_agent
            parsed["suggested_next_steps"] = intent_data.get("suggested_next_steps", [])
            write_short(f"{run_id}.plan", parsed)
            return parsed
    except Exception as e:
        _log(f"Gemini call failed: {e}", log_func)

    # Try OpenAI
    use_openai = os.environ.get("USE_OPENAI", "0") == "1" and openai and os.environ.get("OPENAI_API_KEY")
    if use_openai:
        try:
            text = _call_openai_chat(enhanced_prompt, model=os.environ.get("OPENAI_MODEL", "gpt-4"))
            _log("OpenAI returned text; extracting JSON.", log_func)
            parsed = _safe_json_extract(text)
            if parsed and _validate_plan_schema(parsed):
                _log("Parsed valid smart plan from OpenAI.", log_func)
                parsed["intent"] = intent_data.get("intent")
                parsed["task_type"] = task_type
                parsed["primary_agent"] = primary_agent
                parsed["suggested_next_steps"] = intent_data.get("suggested_next_steps", [])
                write_short(f"{run_id}.plan", parsed)
                return parsed
        except Exception as e:
            _log(f"OpenAI call failed: {e}", log_func)

    # Try Ollama
    use_ollama = os.environ.get("USE_OLLAMA", "0") == "1" and requests is not None
    if use_ollama:
        try:
            ollama_url = os.environ.get("OLLAMA_URL")
            text = _call_ollama(enhanced_prompt, model=os.environ.get("OLLAMA_MODEL", "llama2"), ollama_url=ollama_url)
            _log("Ollama returned text; extracting JSON.", log_func)
            parsed = _safe_json_extract(text)
            if parsed and _validate_plan_schema(parsed):
                _log("Parsed valid smart plan from Ollama.", log_func)
                parsed["intent"] = intent_data.get("intent")
                parsed["task_type"] = task_type
                parsed["primary_agent"] = primary_agent
                parsed["suggested_next_steps"] = intent_data.get("suggested_next_steps", [])
                write_short(f"{run_id}.plan", parsed)
                return parsed
        except Exception as e:
            _log(f"Ollama call failed: {e}", log_func)

    # STEP 4: Use smart internal planner
    _log("Using smart internal planner...", log_func)
    smart_result = _create_smart_plan(goal, context, intent_data, run_id, log_func)
    smart_result["intent"] = intent_data.get("intent")
    smart_result["task_type"] = task_type
    smart_result["primary_agent"] = primary_agent
    return smart_result
