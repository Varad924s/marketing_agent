import os
import ollama
import google.generativeai as genai

from typing import Dict
from config.settings import config


class CreativeStrategistAgent:
    """An agent that uses a Hybrid AI System to generate strategies and creative content."""

    def _validate_context(self, context: str, manager_log_func: callable) -> tuple:
        """
        ✅ NEW: Validate that context is not None, empty, or contains error indicators.
        Returns (is_valid: bool, clean_context: str, error_message: str)
        """
        if not context or context is None:
            error_msg = "❌ No data context provided. Please ensure data analysis completed successfully."
            manager_log_func(f"[VALIDATION] {error_msg}")
            return False, "", error_msg
        
        context_str = str(context).strip()
        
        if len(context_str) < 10:  # Suspiciously short
            error_msg = "❌ Data context is too short or empty. Please upload valid data and re-run analysis."
            manager_log_func(f"[VALIDATION] {error_msg}")
            return False, context_str, error_msg
        
        if "error" in context_str.lower() or "failed" in context_str.lower():
            error_msg = f"❌ Data analysis encountered an error. Error details: {context_str[:200]}"
            manager_log_func(f"[VALIDATION] {error_msg}")
            return False, context_str, error_msg
        
        manager_log_func(f"✅ [VALIDATION] Context is valid (length: {len(context_str)} chars)")
        return True, context_str, None

    def _execute_strategy(self, goal: str, context: str, manager_log_func: callable) -> Dict[str, str]:
        """
        ✅ ENHANCED: Generate strategy with context validation and graceful fallback.
        """
        # ✅ Validate context first
        is_valid, clean_context, error_msg = self._validate_context(context, manager_log_func)
        if not is_valid:
            fallback_strategy = f"""
            ⚠️ **Strategy Generation - Limited Data Available**
            
            Due to data analysis issues, here's a general framework:
            
            **Your Goal:** {goal}
            
            **Recommended Strategy Framework:**
            1. **Audience Understanding** - Build detailed customer profiles and preferences
               - Segment your audience by behavior and demographics
               - Identify pain points and desires
            
            2. **Content & Messaging** - Develop compelling marketing messages
               - Test different content formats (video, text, infographics)
               - Personalize messaging for each audience segment
            
            3. **Channel Optimization** - Focus on high-performing platforms
               - Analyze engagement metrics across channels
               - Allocate budget to top-performing channels
            
            **ACTION:** Please re-upload your data and ensure data analysis completes successfully for a data-driven strategy.
            """
            return {
                "strategy": fallback_strategy.strip(),
                "source": "Framework Strategy (Limited Data)",
                "data_error": error_msg
            }

        # ✅ Proceed with full strategy generation
        prompt = f"""
        You are an expert marketing strategist. Your sole purpose is to provide data-driven advice.
        **Client Goal:** "{goal}"
        **Key Findings from Data Analyst:**
        {clean_context}
        
        **Your Task:**
        1. Create a concise, actionable, 3-point marketing strategy that directly uses the numbers, trends, or insights above.
        2. After the strategy, suggest one simple, executable social media action starting with "ACTION:".
        Example: "ACTION: Draft a social media post for a 'Wonderful Wednesdays' 2-for-1 offer."
        """
        manager_log_func("Creative Strategist attempting Primary AI (Cloud Gemini)...")

        try:
            google_api_key = config.GOOGLE_API_KEY
            if not google_api_key:
                raise ValueError("Google AI API key not configured.")
            genai.configure(api_key=google_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)

            text = getattr(response, "text", None) or str(response)
            return {"strategy": text.strip(), "source": "AI-Generated (Cloud Gemini)"}

        except Exception as e_gemini:
            manager_log_func(f"Gemini failed: {e_gemini}. Trying Ollama fallback...")

            try:
                response = ollama.chat(model="mistral", messages=[{"role": "user", "content": prompt}])
                return {"strategy": response["message"]["content"].strip(), "source": "AI-Generated (Local Mistral)"}
            except Exception as e_ollama:
                manager_log_func(f"Both AIs failed: Gemini={e_gemini}, Ollama={e_ollama}")
                return {"error": f"Both AIs failed. Gemini: {str(e_gemini)[:100]}. Ollama: {str(e_ollama)[:100]}"}

    def _execute_content(self, goal: str, context: str, manager_log_func: callable) -> Dict[str, str]:
        """
        ✅ ENHANCED: Generate creative content with context validation and graceful fallback.
        """
        # ✅ Validate context first
        is_valid, clean_context, error_msg = self._validate_context(context, manager_log_func)
        if not is_valid:
            fallback_content = f"""
            ⚠️ **Content Generation - Limited Data Available**
            
            Due to data analysis issues, here's a template framework for your posts:
            
            **Template 1: Value Proposition**
            🎯 Discover how [Your Business] helps [Target Audience] achieve [Desired Outcome]
            Learn more about our latest offerings! 📈 #Marketing #Innovation
            
            **Template 2: Call-to-Action**
            Ready to transform your [Industry/Goal]? 🚀
            Join thousands who've already seen results with [Your Brand]
            [Learn More / Get Started] today! 💪 #Success #Growth
            
            **Template 3: Social Proof**
            ⭐ "We increased our [metric] by [%]" - Client Success Story
            See how [Your Business] helped [Client Type] achieve [Result]
            Your success story could be next! 📚 #CaseStudy #Results
            
            **Next Step:** Please re-upload your data and ensure analysis completes for personalized content.
            """
            return {
                "content": fallback_content.strip(),
                "source": "Template Content (Limited Data)",
                "data_error": error_msg
            }

        # ✅ Proceed with full content generation
        prompt = f"""
        You are a creative marketing copywriter.
        **Client Goal:** "{goal}"
        **Key Findings from Data Analyst:**
        {clean_context}

        Write 2–3 short, engaging social media posts tailored to the goal and findings.
        - Posts must include emojis and hashtags.
        - Tone should be professional but approachable.
        Return plain text.
        """
        manager_log_func("Creative Strategist generating creative content...")

        try:
            google_api_key = config.GOOGLE_API_KEY
            if not google_api_key:
                raise ValueError("Google AI API key not configured.")
            genai.configure(api_key=google_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)

            text = getattr(response, "text", None) or str(response)
            return {"content": text.strip(), "source": "AI-Generated Content (Gemini)"}

        except Exception as e_gemini:
            manager_log_func(f"Gemini failed: {e_gemini}. Trying Ollama fallback...")

            try:
                response = ollama.chat(model="mistral", messages=[{"role": "user", "content": prompt}])
                return {"content": response["message"]["content"].strip(), "source": "AI-Generated Content (Mistral)"}
            except Exception as e_ollama:
                manager_log_func(f"Both AIs failed for content: Gemini={e_gemini}, Ollama={e_ollama}")
                return {"error": f"Both AIs failed for content. Gemini: {str(e_gemini)[:100]}. Ollama: {str(e_ollama)[:100]}"}

    def _execute_recovery_plan(self, goal: str, context: str, manager_log_func: callable) -> Dict[str, str]:
        """
        ✅ ENHANCED: Generate emergency recovery plan with context validation.
        """
        # ✅ Validate context first
        is_valid, clean_context, error_msg = self._validate_context(context, manager_log_func)
        
        # For recovery plan, even with limited data we provide framework
        if not is_valid:
            manager_log_func(f"⚠️ Recovery plan: Using limited data framework - {error_msg}")
            if not clean_context or len(clean_context) < 5:
                clean_context = f"Goal: {goal}. Data unavailable - using emergency framework."

        prompt = f"""
        You are an emergency business recovery strategist. Your goal is to create URGENT action items.
        
        **Critical Goal:** "{goal}"
        
        **Current Situation & Data:**
        {clean_context}
        
        **Your Task:**
        1. Identify the TOP 3 URGENT issues or pain points from the data.
        2. For each issue, provide IMMEDIATE action items that can be implemented TODAY.
        3. Prioritize by business impact (highest revenue/customer impact first).
        4. Include metrics to track success for each action.
        
        **Format:**
        🚨 URGENT PRIORITY 1: [Issue]
        - ACTION: [Immediate action to take]
        - Expected Impact: [Quantified result]
        
        🚨 URGENT PRIORITY 2: [Issue]
        - ACTION: [Immediate action to take]
        - Expected Impact: [Quantified result]
        
        🚨 URGENT PRIORITY 3: [Issue]
        - ACTION: [Immediate action to take]
        - Expected Impact: [Quantified result]
        """
        manager_log_func("🚨 Creative Strategist generating EMERGENCY recovery plan...")

        try:
            google_api_key = config.GOOGLE_API_KEY
            if not google_api_key:
                raise ValueError("Google AI API key not configured.")
            genai.configure(api_key=google_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)

            text = getattr(response, "text", None) or str(response)
            manager_log_func("✅ Emergency recovery plan completed via Gemini")
            return {"recovery_plan": text.strip(), "source": "AI-Generated Recovery Plan (Gemini)"}

        except Exception as e_gemini:
            manager_log_func(f"Gemini failed: {e_gemini}. Trying Ollama fallback...")

            try:
                manager_log_func("🤖 Calling Ollama Mistral for recovery plan...")
                response = ollama.chat(
                    model="mistral",
                    messages=[{"role": "user", "content": prompt}]
                )
                recovery_text = response["message"]["content"].strip()
                manager_log_func("✅ Emergency recovery plan completed via Ollama Mistral")
                return {"recovery_plan": recovery_text, "source": "AI-Generated Recovery Plan (Ollama Mistral)"}

            except Exception as e_ollama:
                manager_log_func(f"❌ Both AIs failed for recovery plan. Ollama error: {e_ollama}")
                
                # ✅ Fallback recovery plan
                fallback_recovery = f"""
                🚨 EMERGENCY RECOVERY PLAN (Fallback Mode)
                
                Due to AI service unavailability, here's an immediate action framework:
                
                🚨 URGENT PRIORITY 1: Diagnose Data Issues
                - ACTION: Immediately verify data quality and review recent trends
                - Expected Impact: Identify root cause of anomalies
                
                🚨 URGENT PRIORITY 2: Customer Communication
                - ACTION: Prepare transparent customer communication about any service/performance changes
                - Expected Impact: Maintain customer trust and confidence
                
                🚨 URGENT PRIORITY 3: Revenue Recovery
                - ACTION: Launch promotional campaign or retention offer to stabilize revenue
                - Expected Impact: Quick revenue boost while long-term fixes are implemented
                
                **Next Steps:**
                - ACTION: Verify Ollama/Gemini services are running
                - ACTION: Review data context manually for critical anomalies
                - ACTION: Implement quick wins from the action items above
                
                **Data Context Summary:**
                {clean_context[:500] if clean_context else "No data available"}...
                """
                return {
                    "recovery_plan": fallback_recovery.strip(),
                    "source": "Fallback Recovery Plan (AI Unavailable)"
                }

    def _execute_anomaly_investigation(self, goal: str, context: str, manager_log_func: callable) -> Dict[str, str]:
        """
        ✅ ENHANCED: Investigate anomalies with context validation and friendly fallback.
        Always ensures a response (Gemini first, then Ollama fallback).
        Includes friendly fallback if no anomalies found or no data available.
        """
        # ✅ Validate context first
        is_valid, clean_context, error_msg = self._validate_context(context, manager_log_func)
        
        # For anomaly investigation, provide framework even with limited data
        if not is_valid:
            manager_log_func(f"⚠️ Anomaly investigation: Using limited data framework - {error_msg}")
            if not clean_context or len(clean_context) < 5:
                clean_context = f"Goal: {goal}. Data unavailable - using investigation framework."

        prompt = f"""
        You are an advanced data analyst and business strategist specializing in anomaly detection.
        
        **Client Goal:** "{goal}"
        
        **Data Context & Findings:**
        {clean_context}
        
        **Your Task:**
        1. Identify 2-3 key anomalies or outliers in the provided data. Explain what makes each one surprising, risky, or significant.
        2. For each anomaly, suggest 2-3 possible root causes (based on data patterns, business trends, or industry factors).
        3. Provide 3-4 actionable next steps for the business/marketing team to address or capitalize on these anomalies.
        4. Start each action item with "ACTION:" on a new line.
        
        Format your response clearly with headers, bullet points, and emphasis on urgency where needed.
        
        **Important:** If the data appears normal with no significant anomalies, say so clearly and provide:
        - Why the data is stable (positive indicators)
        - Recommendations for optimization despite stable performance
        """
        manager_log_func("Creative Strategist investigating anomalies in data...")

        try:
            google_api_key = config.GOOGLE_API_KEY
            if not google_api_key:
                raise ValueError("Google AI API key not configured.")
            genai.configure(api_key=google_api_key)
            model = genai.GenerativeModel("gemini-1.5-flash")
            response = model.generate_content(prompt)

            text = getattr(response, "text", None) or str(response)
            manager_log_func("✅ Anomaly investigation completed via Gemini")
            
            # ✅ Check if response is empty or indicates no anomalies
            if not text or text.strip().lower() in ["no anomaly found", "no anomalies found", "no anomalies", "none"]:
                friendly_message = """
                ✅ **Data Stability Analysis Complete**
                
                Good news! No major anomalies were detected in your data. Your current metrics appear stable and within expected ranges.
                
                **What This Means:**
                • Your marketing performance is consistent and predictable
                • Trends are steady with no unexpected spikes or drops
                • Your audience engagement is stable
                
                **Optimization Opportunities (Even When Stable):**
                - ACTION: A/B test new messaging to improve baseline performance
                - ACTION: Expand successful campaigns to increase reach
                - ACTION: Analyze competitor activity for new market opportunities
                - ACTION: Refine audience targeting to improve conversion rates
                
                Would you like me to create a growth strategy to improve performance from this stable baseline?
                """
                return {"anomaly_report": friendly_message.strip(), "source": "Data Stability Report (Gemini)"}
            
            return {"anomaly_report": text.strip(), "source": "AI-Generated Anomaly Report (Gemini)"}

        except Exception as e_gemini:
            manager_log_func(f"Gemini failed: {e_gemini}. Trying Ollama fallback...")

            try:
                manager_log_func("🤖 Calling Ollama Mistral for anomaly investigation...")
                response = ollama.chat(
                    model="mistral",
                    messages=[{"role": "user", "content": prompt}]
                )
                anomaly_text = response["message"]["content"].strip()
                manager_log_func("✅ Anomaly investigation completed via Ollama Mistral")
                
                # ✅ Check if Ollama response is empty or indicates no anomalies
                if not anomaly_text or anomaly_text.lower() in ["no anomaly found", "no anomalies found", "no anomalies", "none"]:
                    friendly_message = """
                    ✅ **Data Stability Analysis Complete**
                    
                    Good news! No major anomalies were detected in your data. Your current metrics appear stable and within expected ranges.
                    
                    **What This Means:**
                    • Your marketing performance is consistent and predictable
                    • Trends are steady with no unexpected spikes or drops
                    • Your audience engagement is stable
                    
                    **Optimization Opportunities (Even When Stable):**
                    - ACTION: A/B test new messaging to improve baseline performance
                    - ACTION: Expand successful campaigns to increase reach
                    - ACTION: Analyze competitor activity for new market opportunities
                    - ACTION: Refine audience targeting to improve conversion rates
                    
                    Would you like me to create a growth strategy to improve performance from this stable baseline?
                    """
                    return {"anomaly_report": friendly_message.strip(), "source": "Data Stability Report (Ollama)"}
                
                return {"anomaly_report": anomaly_text, "source": "AI-Generated Anomaly Report (Ollama Mistral)"}

            except Exception as e_ollama:
                manager_log_func(f"❌ Both AIs failed for anomaly investigation. Ollama error: {e_ollama}")
                
                # ✅ Fallback: Return a generic but useful response so workflow doesn't pause
                fallback_report = f"""
                **Anomaly Investigation Report (Fallback Mode)**
                
                Due to AI service unavailability, here's a structured analysis framework:
                
                **Data Stability Assessment:**
                Your data context shows the following characteristics. Since automatic AI analysis is unavailable, please manually review:
                
                **Areas to Check for Anomalies:**
                - Unusual spikes or drops in key metrics (sales, engagement, traffic)
                - Changes in customer behavior patterns
                - Competitor activity or market shifts
                - Seasonal variations or unexpected trends
                
                **Recommended Next Steps:**
                - ACTION: Manually plot key metrics over time to spot visual anomalies
                - ACTION: Compare current period to same period last year for seasonal effects
                - ACTION: Review recent changes to marketing campaigns or business operations
                - ACTION: Verify Ollama/Gemini services are running to enable full AI analysis
                
                **Immediate Actions:**
                - ACTION: Check Google Gemini API key in your config.settings file
                - ACTION: Verify Ollama Mistral service is running (ollama serve)
                - ACTION: Review the data context below for obvious concerns
                
                **Data Context Summary:**
                {clean_context[:500] if clean_context else "No data available"}...
                
                Once AI services are restored, I can provide a comprehensive anomaly analysis.
                """
                return {
                    "anomaly_report": fallback_report.strip(),
                    "source": "Fallback Report (AI Unavailable)"
                }

    def run(self, action: str, params: dict, memory=None) -> dict:
        """
        ✅ ENHANCED: Main entry point with robust error handling and graceful fallbacks.
        """
        action_norm = (action or "").lower().strip()
        goal = params.get("goal", "")
        context = params.get("context", "")
        manager_log = params.get("manager_log_func", print)
        run_id = params.get("run_id")

        manager_log(f"[CreativeStrategistAgent] Processing action: {action_norm}")

        if action_norm in ["generate_strategy", "strategy"]:
            result = self._execute_strategy(goal, context, manager_log)
            if run_id and memory is not None:
                try:
                    memory.write_short(f"{run_id}.strategy", result)
                except Exception as e:
                    manager_log(f"[CreativeStrategistAgent] Warning: memory write failed: {e}")

            return {"status": "ok", "result": result} if "error" not in result else {"status": "error", "error": result["error"]}

        elif action_norm in ["create engaging content", "create_content", "engage_content"]:
            result = self._execute_content(goal, context, manager_log)
            if run_id and memory is not None:
                try:
                    memory.write_short(f"{run_id}.creative_content", result)
                except Exception as e:
                    manager_log(f"[CreativeStrategistAgent] Warning: memory write failed: {e}")

            return {"status": "ok", "result": result} if "error" not in result else {"status": "error", "error": result["error"]}

        elif action_norm in ["create_recovery_plan", "recovery_plan", "emergency_recovery"]:
            manager_log(f"🚨 Processing emergency recovery plan action...")
            result = self._execute_recovery_plan(goal, context, manager_log)
            
            if run_id and memory is not None:
                try:
                    memory.write_short(f"{run_id}.recovery_plan", result)
                except Exception as e:
                    manager_log(f"[CreativeStrategistAgent] Warning: memory write failed: {e}")

            return {"status": "ok", "result": result}

        elif action_norm in ["investigate_anomalies", "investigate_anomaly", "anomaly_investigation", "anomaly"]:
            manager_log(f"🔍 Processing anomaly investigation action...")
            result = self._execute_anomaly_investigation(goal, context, manager_log)
            
            if run_id and memory is not None:
                try:
                    memory.write_short(f"{run_id}.anomaly_report", result)
                except Exception as e:
                    manager_log(f"[CreativeStrategistAgent] Warning: memory write failed: {e}")

            return {"status": "ok", "result": result}

        else:
            error_msg = f"Action '{action}' not supported by CreativeStrategistAgent. Supported actions: generate_strategy, create_content, investigate_anomalies, create_recovery_plan"
            manager_log(f"❌ {error_msg}")
            return {"status": "error", "error": error_msg}