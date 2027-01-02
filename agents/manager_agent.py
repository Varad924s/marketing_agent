import sys
print("[DEBUG] sys.path:", sys.path)
from config.settings import config
print("[DEBUG] manager_agent sees config.MASTODON_TOKEN:", config.MASTODON_TOKEN)
print("[DEBUG] manager_agent config id:", id(config))

import os
import json
import time
import tempfile
from typing import List, Dict, Any, Optional
import pandas as pd

from .data_analyst_agent import DataAnalystAgent
from .creative_strategist_agent import CreativeStrategistAgent
from .google_ads_specialist_agent import GoogleAdsSpecialistAgent
from .action_agent import ActionAgent
from .mastodon_agent import MastodonAgent
from .plan_executor import PlanExecutor

from memory.enhanced_memory import memory_store
from brain.intelligent_brain import intent_classifier
from brain.llm_brain import propose_plans, _default_propose_plans
from agents.proactive_agent import proactive_agent

print("[DEBUG] Using intelligent_brain intent_classifier and llm_brain propose_plans")

def _load_json_file(path: str) -> dict:
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}

TOOLS_REGISTRY = _load_json_file("tools/tools_registry.json")
POLICIES = _load_json_file("policies/policies.json")

class ManagerAgent:
    """
    ✅ COMPLETE ENHANCED ManagerAgent with all button functionality fixed:
    
    - Seamless integration with phase-based app.py proactiveness
    - Mastodon integration for historical post analysis
    - Updated Data Analyst with Q&A capability
    - Improved Google Ads Specialist with beautiful formatting
    - Proper regeneration handling
    - Ollama Mistral chatbot fallback
    - MarketMind personality
    - Learning from feedback via ProactiveAgent
    - ✅ ALL PROACTIVE BUTTONS NOW PROPERLY WIRED
    """

    def __init__(self, google_api_key: Optional[str] = None,
                 mastodon_instance: Optional[str] = None,
                 mastodon_token: Optional[str] = None,
                 socketio: Optional[Any] = None):
        
        self.name = "Marketing Manager"
        self.agent_log: List[str] = []
        self.chatbot_name = "MarketMind"
        
        # Initialize all agents
        self.data_analyst = DataAnalystAgent(socketio=socketio)
        self.creative_strategist = CreativeStrategistAgent()
        self.google_ads_specialist = GoogleAdsSpecialistAgent(
            city_file="data/cities.json",
            socketio=socketio
        )
        
        self.mastodon_agent = None
        self.mastodon_instance = mastodon_instance if mastodon_instance else config.MASTODON_INSTANCE
        self.mastodon_token = mastodon_token if mastodon_token else config.MASTODON_TOKEN
        
        print("[DEBUG] mastodon_instance:", self.mastodon_instance)
        print("[DEBUG] mastodon_token:", self.mastodon_token)
        
        if self.mastodon_instance and self.mastodon_token:
            try:
                self.mastodon_agent = MastodonAgent(
                    access_token=self.mastodon_token,
                    api_base_url=self.mastodon_instance
                )
                self._log("✅ Mastodon agent initialized successfully")
            except Exception as e:
                self._log(f"⚠️ Could not initialize Mastodon agent: {e}")
                print("[DEBUG] MastodonAgent initialization error:", e)
        else:
            print("[DEBUG] Mastodon credentials missing:")
            print(f"  - instance present: {bool(self.mastodon_instance)}")
            print(f"  - token present: {bool(self.mastodon_token)}")
        
        try:
            self.action_agent = ActionAgent(self._log)
        except TypeError:
            self.action_agent = ActionAgent()

        if google_api_key:
            os.environ['GOOGLE_API_KEY'] = google_api_key

        self.socketio = socketio

        # ✅ Agent registry with all agents
        self.agent_registry = {
            "data_analyst": self.data_analyst,
            "google_ads_specialist": self.google_ads_specialist,
            "creative_strategist": self.creative_strategist,
            "action_agent": self.action_agent,
            "mastodon_agent": self.mastodon_agent
        }

        print("[DEBUG] ManagerAgent registry keys:", list(self.agent_registry.keys()))
        print("[DEBUG] ManagerAgent mastodon_agent instance:", self.mastodon_agent)
        print("[DEBUG] ManagerAgent mastodon_agent is None?", self.mastodon_agent is None)

        import memory.memory_store as memory_module
        self.executor = PlanExecutor(
            agent_registry=self.agent_registry,
            memory_module=memory_module,
            socketio_instance=self.socketio
        )

    def set_socketio(self, socketio_instance: Any, namespace: Optional[str] = None):
        self.socketio = socketio_instance
        if hasattr(self, "executor") and self.executor is not None:
            try:
                self.executor.set_socketio(socketio_instance, namespace)
            except Exception:
                pass

    def log(self, message: str):
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{ts}] {message}"
        print(entry)
        self.agent_log.append(entry)

    def _log(self, message: str):
        """Internal logging method"""
        ts = time.strftime("%Y-%m-%d %H:%M:%S")
        entry = f"[{ts}] {message}"
        print(entry)
        self.agent_log.append(entry)

    def _get_ollama_mistral_response(self, prompt: str) -> str:
        """Get response from Ollama Mistral LLM for general statements"""
        try:
            import ollama
            self._log(f"🤖 Calling Ollama Mistral for: '{prompt[:50]}...'")
            
            response = ollama.chat(
                model='mistral',
                messages=[{"role": "user", "content": prompt}],
                stream=False
            )
            return response['message']['content']
        except Exception as e:
            self._log(f"❌ Ollama error: {e}")
            return f"I apologize, I encountered an issue: {str(e)}"

    def _handle_greeting_or_identification(self, goal: str) -> Optional[str]:
        """Handle greetings, name questions, and personal identification"""
        goal_lower = goal.lower().strip()
        
        # Greeting patterns
        greetings = ["hi", "hello", "hey", "greetings", "sup", "what's up", "how are you"]
        for greeting in greetings:
            if greeting in goal_lower:
                return f"👋 Hey there! I'm **{self.chatbot_name}**, your AI-powered marketing assistant. I can help you create social media campaigns, analyze business data, generate content strategies, and much more! What can I help you with today?"
        
        # Name/Identity questions
        identity_questions = [
            "who are you", "what is your name", "what's your name",
            "tell me about yourself", "introduce yourself", "who am i talking to",
            "what should i call you", "your name"
        ]
        for question in identity_questions:
            if question in goal_lower:
                return f"🎯 I'm **{self.chatbot_name}**, your intelligent marketing and business analysis assistant. I specialize in:\n\n• 📊 Data analysis and business insights\n• 💡 Creative content strategy and generation\n• 📱 Social media campaign planning\n• 🔍 Google Ads research and strategy\n• 🐘 Mastodon social media integration\n\nI use AI-powered agents to help businesses make data-driven decisions and create compelling marketing campaigns. How can I assist you?"
        
        # Polite refusals or acknowledgments
        polite_patterns = [
            ("thanks", "You're welcome! 😊 Is there anything else I can help you with?"),
            ("thank you", "You're welcome! 😊 Is there anything else I can help you with?"),
            ("bye", "Goodbye! Feel free to reach out anytime you need marketing or business insights. 👋"),
            ("goodbye", "Goodbye! Feel free to reach out anytime you need marketing or business insights. 👋"),
            ("help", "I'm here to help! 🤝 I can assist with:\n• Marketing strategy and campaign creation\n• Data analysis from uploaded CSVs\n• Social media content generation\n• Business insights and recommendations\n\nWhat would you like to work on?"),
        ]
        for pattern, response in polite_patterns:
            if pattern in goal_lower:
                return response
        
        return None

    def receive_goal(self, goal: str, context: dict) -> dict:
        run_id = f"run_{int(time.time())}"
        self.log(f"[Received goal: '{goal}' (run_id={run_id})]")
        
        plans = propose_plans(goal, context, run_id, max_candidates=2, log_func=self.log)
        chosen = plans["candidates"][0]
        rationale = plans.get("rationale", "No rationale provided")
        
        memory_store.write_short(f"{run_id}.plan_candidates", plans)
        memory_store.write_short(f"{run_id}.chosen_plan", chosen)
        memory_store.write_short(f"{run_id}.rationale", rationale)
        
        self.log(f"Chosen plan: {chosen['candidate_id']}")
        self.log(f"Rationale: {rationale}")
        
        return {
            "run_id": run_id,
            "goal": goal,
            "plans": plans,
            "chosen": chosen,
            "rationale": rationale
        }

    def handle_user_response(self, run_id: str, user_response: str, memory_key: str) -> Dict[str, Any]:
        """Handle user responses for platform selection and other interactions"""
        self._log(f"📥 Received user response: '{user_response}' for key: {memory_key}")
        
        # Save the response to memory
        memory_store.write_short(memory_key, user_response.lower())
        
        # Get the original goal and plan
        goal = memory_store.read_short(f"{run_id}.goal")
        chosen_plan = memory_store.read_short(f"{run_id}.chosen_plan")
        
        # Handle different response types
        if "selected_platform" in memory_key:
            return self._handle_platform_selection(run_id, user_response.lower(), goal)
        
        # For other clarifications, resume normal workflow
        return {"status": "resumed", "message": "Workflow resumed"}

    def _handle_platform_selection(self, run_id: str, platform: str, goal: str) -> Dict[str, Any]:
        """Handle platform selection response with proper regeneration logic"""
        self._log(f"🎯 Platform selected: {platform}")
        
        # Handle special options
        if platform == "regenerate":
            self._log("🔄 Regenerating content...")
            return self._regenerate_content(run_id, goal)
        
        if platform == "i will do":
            self._log("✋ User will post manually")
            content = memory_store.read_short(f"{run_id}.creative_content")
            return {
                "status": "manual_posting",
                "message": "Content ready for manual posting",
                "content": content.get("content") if isinstance(content, dict) else str(content)
            }
        
        # For LinkedIn or Mastodon, continue to posting
        if platform in ["linkedin", "mastodon"]:
            return self._execute_posting(run_id, platform)
        
        return {"status": "error", "message": f"Unknown platform: {platform}"}

    def _regenerate_content(self, run_id: str, goal: str) -> Dict[str, Any]:
        """
        Regenerate content and emit proper events in correct order
        CRITICAL: Emit new content FIRST, then re-prompt platform selection, THEN resume workflow
        """
        try:
            self._log("🔄 Restarting content generation...")
            
            # Call creative strategist to generate new content
            creative_result = self.creative_strategist.run(
                action="create_content",
                params={"goal": goal, "context": "User requested regeneration", "run_id": run_id},
                memory=memory_store
            )
            
            # Check for errors
            if creative_result.get("status") == "error":
                self._log(f"❌ Content generation failed: {creative_result.get('message')}")
                return creative_result
            
            # Store new content in memory
            memory_store.write_short(f"{run_id}.creative_content", creative_result)
            self._log("✅ New content generated successfully")
            
            # ✅ CRITICAL: Emit the new content to frontend FIRST
            if self.socketio:
                self._log("📤 [1/3] Emitting regenerated content to frontend...")
                self.socketio.emit("step_result", {
                    "run_id": run_id,
                    "step_id": f"regenerate_{int(time.time())}",
                    "agent": "creative_strategist",
                    "action": "create_content",
                    "status": "done",
                    "result": creative_result,
                    "display_message": "creative_strategist task complete"
                })
                time.sleep(0.5)
            
            # ✅ THEN: Re-prompt for platform selection
            self._log("📤 [2/3] Re-prompting for platform selection...")
            self._prompt_platform_selection(run_id)
            
            # ✅ FINALLY: Emit workflow_resumed to un-pause the frontend
            if self.socketio:
                self._log("📤 [3/3] Emitting workflow_resumed to un-pause frontend...")
                self.socketio.emit("workflow_resumed", {
                    "run_id": run_id,
                    "message": "Ready for platform selection!"
                })
            
            return {
                "status": "regeneration_complete",
                "message": "Content regenerated successfully! Please select a platform."
            }
            
        except Exception as e:
            self._log(f"❌ Regeneration error: {e}")
            import traceback
            traceback.print_exc()
            return {"status": "error", "message": str(e)}

    def _prompt_platform_selection(self, run_id: str) -> Dict[str, Any]:
        """Prompt user for platform selection with accurate messaging"""
        if self.socketio:
            self.socketio.emit("step_result", {
                "run_id": run_id,
                "step_id": "platform_select",
                "agent": "action_agent",
                "action": "publish",
                "status": "done",
                "result": {
                    "status": "waiting_input",
                    "message": "Which platform would you like to post on?",
                    "options": ["linkedin", "mastodon", "regenerate", "i will do"],
                    "memory_key": f"{run_id}.selected_platform",
                    "run_id": run_id
                },
                "display_message": "action_agent task complete"
            })
        
        return {
            "status": "waiting_input",
            "message": "Platform selection prompted"
        }

    def _execute_posting(self, run_id: str, platform: str) -> Dict[str, Any]:
        """Execute posting to selected platform with proper messaging"""
        try:
            self._log(f"🚀 Posting to {platform}...")
            
            # Get the content
            content_data = memory_store.read_short(f"{run_id}.creative_content")
            if not content_data:
                self._log("❌ No content found in memory")
                return {"status": "error", "message": "No content available for posting"}
            
            content = content_data.get("content") if isinstance(content_data, dict) else str(content_data)
            
            # Execute posting via action agent
            result = self.action_agent.run(
                action="publish",
                params={
                    "content": content,
                    "run_id": run_id,
                    "platform": platform
                },
                memory=memory_store
            )
            
            self._log(f"✅ Posted to {platform} successfully")
            
            # ✅ NEW: Call ProactiveAgent to learn from successful posting
            proactive_agent.learn_from_feedback("successful_post", "yes", run_id)
            
            # Update session context for future suggestions
            proactive_agent.update_session_context(run_id, {
                'posted_to_platform': True,
                'last_platform': platform,
                'last_post_time': time.time()
            })
            
            # Emit result to frontend
            if self.socketio:
                self.socketio.emit("step_result", {
                    "run_id": run_id,
                    "step_id": "post",
                    "agent": "action_agent",
                    "action": "publish",
                    "status": "done",
                    "result": result,
                    "display_message": "action_agent task complete"
                })
                
                self.socketio.emit("workflow_complete", {
                    "run_id": run_id,
                    "message": f"✅ Posted to {platform}"
                })
            
            return result
            
        except Exception as e:
            self._log(f"❌ Posting error: {e}")
            import traceback
            traceback.print_exc()
            return {"status": "error", "message": str(e)}

    def run_workflow(self, goal: str, data: Optional[pd.DataFrame]) -> Dict[str, Any]:
        """Enhanced workflow with phase-aware proactiveness integration"""
        
        self.agent_log = []
        run_id = f"run_{int(time.time())}"
        self._log(f"Received goal: '{goal}' (run_id={run_id})")
        
        memory_store.write_short(f"{run_id}.goal", goal)
        memory_store.write_short(f"{run_id}.status", "planning")
        
        # ✅ Check for greeting or identification requests FIRST
        greeting_response = self._handle_greeting_or_identification(goal)
        if greeting_response:
            self._log(f"💬 Greeting/Identification detected: responding with chatbot reply")
            if self.socketio:
                self.socketio.emit("step_result", {
                    "run_id": run_id,
                    "step_id": "greeting",
                    "agent": "marketmind_chatbot",
                    "action": "greeting",
                    "status": "done",
                    "result": {"content": greeting_response},
                    "display_message": "MarketMind greeting"
                })
            return {"status": "done", "chatbot_response": greeting_response}
        
        session_id = f"session_{int(time.time())}"

        # ✅ Check if goal involves Mastodon analysis
        goal_lower = goal.lower()
        is_mastodon_analysis = any(keyword in goal_lower for keyword in [
            "mastodon", "previous posts", "past posts", "post history", 
            "my posts", "social media history"
        ])
        
        # Flexible context for planner
        short_context = {
            "csv_present": data is not None,
            "mastodon_available": self.mastodon_agent is not None,
            "mastodon_analysis_requested": is_mastodon_analysis,
            "google_api": os.environ.get("GOOGLE_API_KEY") is not None,
            "csv_path": None,
            "context_for_strategist": ""
        }

        # Handle CSV data
        if data is not None:
            try:
                tf = tempfile.NamedTemporaryFile(delete=False, suffix=".csv")
                temp_csv_path = tf.name
                tf.close()
                data.to_csv(temp_csv_path, index=False)
                short_context['csv_path'] = temp_csv_path
                memory_store.write_short(f"{run_id}.csv_path", temp_csv_path)
                self._log(f"Saved uploaded CSV to {temp_csv_path}")
                short_context['context_for_strategist'] = "CSV data available for analysis."
            except Exception as e:
                self._log(f"Failed to save CSV: {e}")
                memory_store.write_short(f"{run_id}.status", "error")
                return {"error": f"Failed to save CSV: {e}"}

        # ✅ Handle Mastodon analysis request
        if is_mastodon_analysis and self.mastodon_agent:
            self._log("🔍 Mastodon analysis detected - fetching post history...")
            try:
                mastodon_result = self.mastodon_agent.analyze_and_suggest(limit=50)
                
                if mastodon_result.get('status') == 'success':
                    memory_store.write_short(f"{run_id}.mastodon_analysis", mastodon_result)
                    short_context['mastodon_data_available'] = True
                    short_context['context_for_strategist'] = "Mastodon post history analysis available."
                    self._log("✅ Mastodon analysis complete")
                else:
                    self._log(f"⚠️ Mastodon analysis failed: {mastodon_result.get('error')}")
                    
            except Exception as e:
                self._log(f"❌ Mastodon analysis error: {e}")

        # Main smart plan selection
        try:
            plans_json = propose_plans(goal=goal, context=short_context, run_id=run_id, log_func=self._log)
            if not isinstance(plans_json, dict):
                raise ValueError("Planner did not return a dict")
            memory_store.write_short(f"{run_id}.plans", plans_json)
            memory_store.write_short(f"{run_id}.planner_rationale", plans_json.get("rationale", ""))
            self._log("Planner returned candidate plans and rationale written to memory.")
        except Exception as e:
            self._log(f"Planner failed or not available: {e}. Using internal fallback plan.")
            plans_json = _default_propose_plans(goal=goal, context=short_context, run_id=run_id)
            memory_store.write_short(f"{run_id}.plans", plans_json)
            memory_store.write_short(f"{run_id}.planner_rationale", plans_json.get("rationale", ""))

        candidates = plans_json.get("candidates", [])
        
        # ✅ If no business plan found, use Ollama Mistral as chatbot fallback
        if not candidates:
            self._log("❌ No plan candidates found. Using Ollama Mistral chatbot fallback...")
            mistral_response = self._get_ollama_mistral_response(goal)
            
            # ✅ Learn from this interaction
            proactive_agent.learn_from_feedback("general_chat", "acknowledged", run_id)
            
            if self.socketio:
                self.socketio.emit("step_result", {
                    "run_id": run_id,
                    "step_id": "general_chat",
                    "agent": "ollama_mistral",
                    "action": "general_chat",
                    "status": "done",
                    "result": {"content": mistral_response},
                    "display_message": f"{self.chatbot_name} chat response"
                })
            
            memory_store.write_short(f"{run_id}.status", "completed")
            self._log("✅ Chatbot response sent to user")
            return {"status": "done", "chatbot_response": mistral_response}

        # Choose lowest risk plan
        try:
            def risk_val(c):
                r = c.get("estimated_risk", None)
                if isinstance(r, str):
                    return {"low": 1, "medium": 2, "high": 3}.get(r.lower(), 2)
                if isinstance(r, (int, float)):
                    return float(r)
                return 2
            chosen = sorted(candidates, key=risk_val)[0]
        except Exception:
            chosen = candidates[0]

        memory_store.write_short(f"{run_id}.chosen_plan", chosen)
        memory_store.write_short(f"{run_id}.status", "executing")
        self._log(f"Chosen plan: {chosen.get('candidate_id', 'unknown')}")

        # Execute plan
        execution_result = self.executor.execute_plan(chosen, run_id)
        memory_store.write_short(f"{run_id}.execution_result", execution_result)

        # ✅ Detect paused workflows (both clarification and platform selection)
        for step_result in execution_result.get("steps", []):
            result = step_result.get("result", {})
            if isinstance(result, dict) and result.get("status") in ["waiting_clarification", "waiting_input"]:
                memory_store.write_short(f"{run_id}.status", "waiting_user_input")
                self._log("⏸️ Workflow paused - waiting for user input...")
                return {
                    "run_id": run_id,
                    "status": "waiting_user_input",
                    "message": "Workflow paused for user interaction",
                    "chosen_plan": chosen,
                    "execution_result": execution_result,
                    "agent_log": self.agent_log,
                    "workflow_timestamp": time.strftime("%Y-%m-%d %H:%M:%S")
                }

        # Gather results
        from memory.memory_store import read_short
        analysis_result = read_short(f"{run_id}.s1_result") or {}
        strategy_result = read_short(f"{run_id}.strategy") or {}
        campaign_brief = execution_result.get("campaign_brief", {})
        mastodon_analysis = read_short(f"{run_id}.mastodon_analysis") or {}

        # Final results
        final_results = {
            "run_id": run_id,
            "chosen_plan": chosen,
            "execution_result": execution_result,
            "agent_log": self.agent_log,
            "workflow_timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            "analysis_summary": analysis_result.get("analysis_summary", "No summary"),
            "content_strategy": strategy_result.get("strategy", ""),
            "campaign_brief": campaign_brief,
            "mastodon_analysis": mastodon_analysis
        }

        memory_store.write_short(f"{run_id}.final_results", final_results)
        memory_store.write_short(f"{run_id}.status", "completed")
        self._log("Workflow complete.")
        
        # ✅ NEW: Generate completion summary via ProactiveAgent for user feedback
        completion_summary = proactive_agent.generate_completion_summary(run_id, run_id)
        self._log(completion_summary)
        
        return final_results

    def _get_agent_by_name(self, name: str):
        """Get agent by name - updated with Mastodon agent"""
        name = (name or "").lower()
        
        if name in ("data_analyst", "dataanalyst", "data_analyst_agent"):
            return self.data_analyst
        if name in ("google_ads_specialist", "ads_specialist", "googleads"):
            return self.google_ads_specialist
        if name in ("creative_strategist", "creative_strategist_agent", "strategist"):
            return self.creative_strategist
        if name in ("action_agent", "action", "publisher"):
            return self.action_agent
        if name in ("mastodon_agent", "mastodon", "mastodon_specialist"):
            return self.mastodon_agent
            
        return None

    def _extract_action_from_strategy(self, strategy_text: str) -> str:
        if not strategy_text:
            return ""
        for line in strategy_text.split('\n'):
            clean_line = line.strip().lstrip("*").strip().strip('"').strip("'")
            if clean_line.upper().startswith("ACTION:"):
                action = clean_line[7:].strip()
                if action:
                    return action
        action_indicators = [
            "post", "create", "draft", "share", "publish",
            "social media", "linkedin", "instagram", "facebook", "twitter", "mastodon"
        ]
        for line in strategy_text.split('\n'):
            ll = line.lower()
            if any(ind in ll for ind in action_indicators) and len(line.strip()) > 10:
                return line.strip()
        return ""

    def _generate_business_insights(self, analysis_result: Dict[str, Any], goal: str) -> Dict[str, Any]:
        insights = {
            'performance_trend': 'stable',
            'key_metrics': {},
            'urgency_level': 'normal',
            'customer_insights': {},
            'recommendations': [],
            'business_context': {}
        }
        if not analysis_result:
            return insights

        summary = analysis_result.get('analysis_summary', '')

        if 'Total Sales: $' in summary:
            try:
                total_sales_str = summary.split('Total Sales: $')[1].split('\n')[0].replace(',', '').strip()
                insights['key_metrics']['total_sales'] = float(total_sales_str)
            except Exception:
                pass
        if 'Average Daily Sales: $' in summary:
            try:
                avg_daily_str = summary.split('Average Daily Sales: $')[1].split('\n')[0].replace(',', '').strip()
                insights['key_metrics']['avg_daily_sales'] = float(avg_daily_str)
            except Exception:
                pass

        if isinstance(analysis_result.get('segment_data'), dict):
            seg = analysis_result['segment_data']
            top_customers = seg.get('Top 5 Customers by Spend', {})
            if isinstance(top_customers, dict) and top_customers:
                insights['customer_insights']['top_customer_value'] = max(top_customers.values())
                insights['customer_insights']['customer_count'] = len(top_customers)
                insights['customer_insights']['customer_concentration'] = 'high' if max(top_customers.values()) > 1000 else 'normal'

        avg_daily = insights['key_metrics'].get('avg_daily_sales', 0)
        if avg_daily > 0:
            if avg_daily < 100:
                insights['performance_trend'] = 'declining'
                insights['urgency_level'] = 'high'
                insights['recommendations'].extend(['urgent_promotion_needed', 'increase_marketing_spend', 'customer_retention_focus'])
            elif avg_daily > 500:
                insights['performance_trend'] = 'growing'
                insights['urgency_level'] = 'low'
                insights['recommendations'].extend(['leverage_success_story', 'scale_marketing_efforts', 'customer_referral_program'])
            else:
                insights['performance_trend'] = 'stable'
                insights['urgency_level'] = 'normal'
                insights['recommendations'].extend(['maintain_engagement', 'optimize_operations', 'customer_satisfaction_focus'])

        insights['business_context'] = self._analyze_business_context(goal)
        insights['recommendations'].extend(self._generate_contextual_recommendations(insights, goal))
        insights['recommendations'] = list(dict.fromkeys(insights['recommendations']))
        return insights

    def _analyze_business_context(self, goal: str) -> Dict[str, Any]:
        goal_lower = goal.lower()
        context = {
            'business_type': 'general',
            'industry_segment': 'unknown',
            'geographic_focus': 'local',
            'target_audience': 'general',
            'primary_challenge': 'growth'
        }
        if any(word in goal_lower for word in ['bakery', 'baking', 'bread', 'pastry']):
            context['business_type'] = 'bakery'
            context['industry_segment'] = 'food_service'
            context['target_audience'] = 'local_community'
        elif any(word in goal_lower for word in ['coffee', 'cafe', 'espresso', 'latte']):
            context['business_type'] = 'coffee_shop'
            context['industry_segment'] = 'food_service'
            context['target_audience'] = 'commuters_students'
        elif any(word in goal_lower for word in ['restaurant', 'dining', 'food']):
            context['business_type'] = 'restaurant'
            context['industry_segment'] = 'food_service'
            context['target_audience'] = 'diners'
        elif any(word in goal_lower for word in ['retail', 'store', 'shop']):
            context['business_type'] = 'retail'
            context['industry_segment'] = 'retail'
            context['target_audience'] = 'shoppers'

        if any(word in goal_lower for word in ['down', 'declining', 'low', 'struggling']):
            context['primary_challenge'] = 'revenue_decline'
        elif any(word in goal_lower for word in ['new', 'launch', 'starting']):
            context['primary_challenge'] = 'market_entry'
        elif any(word in goal_lower for word in ['competition', 'competitor']):
            context['primary_challenge'] = 'competitive_pressure'
        elif any(word in goal_lower for word in ['customers', 'traffic', 'footfall']):
            context['primary_challenge'] = 'customer_acquisition'

        if any(city in goal_lower for city in ['pune', 'mumbai', 'bangalore', 'delhi']):
            context['geographic_focus'] = 'urban_indian'
        elif 'local' in goal_lower or 'neighborhood' in goal_lower:
            context['geographic_focus'] = 'local'

        return context

    def _generate_contextual_recommendations(self, insights: Dict[str, Any], goal: str) -> List[str]:
        recommendations = []
        business_type = insights.get('business_context', {}).get('business_type', 'general')
        performance = insights.get('performance_trend', 'stable')
        urgency = insights.get('urgency_level', 'normal')

        if performance == 'declining' and urgency == 'high':
            recommendations.extend(['implement_flash_sales', 'increase_social_media_frequency', 'customer_win_back_campaign', 'review_pricing_strategy'])
        elif performance == 'growing':
            recommendations.extend(['amplify_success_stories', 'invest_in_brand_building', 'expand_marketing_channels', 'customer_loyalty_program'])

        if business_type == 'bakery':
            recommendations.extend(['highlight_fresh_daily_baking', 'showcase_artisan_process', 'seasonal_menu_promotions', 'community_event_participation'])
        elif business_type == 'coffee_shop':
            recommendations.extend(['emphasize_cafe_atmosphere', 'promote_specialty_drinks', 'study_space_marketing', 'morning_commuter_targeting'])

        return list(dict.fromkeys(recommendations))

    def _prepare_business_data_package(self, final_results: Dict[str, Any]) -> Dict[str, Any]:
        business_package = {
            'analysis_summary': final_results.get('analysis_summary', ''),
            'segment_data': final_results.get('segment_data', {}),
            'chart_data': final_results.get('chart_data', {}),
            'business_insights': final_results.get('business_insights', {}),
            'campaign_brief': final_results.get('campaign_brief', {}),
            'strategy': final_results.get('strategy', ''),
            'workflow_context': {
                'timestamp': time.strftime("%Y-%m-%d %H:%M:%S"),
                'data_sources': []
            }
        }
        if 'analysis_summary' in final_results:
            business_package['workflow_context']['data_sources'].append('sales_data_analysis')
        if 'campaign_brief' in final_results:
            business_package['workflow_context']['data_sources'].append('market_research')
        return business_package
