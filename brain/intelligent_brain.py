# brain/intelligent_brain.py
import time
import json
import ollama
from typing import Dict, Any, List, Optional
from memory.enhanced_memory import get_plan_for_run, write_short, memory_store

class ContextAwareIntentClassifier:
    """Intelligent intent classifier that learns from conversation context and user patterns"""

    def classify_with_context(self, query: str, session_id: str, user_data: Dict = None) -> Dict[str, Any]:
        print(f"[DEBUG] Using ContextAwareIntentClassifier for query: '{query}', session: {session_id}")
    

    
    def __init__(self):
        self.conversation_memory = []
        self.user_patterns = {}
        
    def classify_with_context(self, query: str, session_id: str, user_data: Dict = None) -> Dict[str, Any]:
        """Advanced intent classification using conversation history and user patterns"""
        
        # Get conversation context
        conversation_history = memory_store.get_conversation_history(session_id, limit=5)
        user_patterns = memory_store.get_user_patterns()
        
        # Build rich context for LLM
        context_prompt = self._build_context_prompt(query, conversation_history, user_patterns, user_data)
        
        try:
            # Use LLM for intelligent classification
            response = ollama.chat(
                model="mistral",
                messages=[{
                    "role": "system",
                    "content": "You are an intelligent marketing assistant that understands user intent from context. Always respond in JSON format."
                }, {
                    "role": "user", 
                    "content": context_prompt
                }],
                format="json"
            )
            
            intent_data = self._extract_json_from_response(response["message"]["content"])
            
            if intent_data:
                # Learn from this interaction
                self._learn_user_pattern(query, intent_data, session_id)
                return intent_data
                
        except Exception as e:
            print(f"[Intent Classifier] LLM failed: {e}")
        
        # Enhanced fallback with pattern matching
        return self._intelligent_fallback_classification(
            query,
            conversation_history,
            user_patterns,
            user_data or {}
        )
    
    def _build_context_prompt(self, query: str, conversation_history: List[Dict], 
                            user_patterns: List[Dict], user_data: Dict = None) -> str:
        """Build comprehensive context for LLM classification"""
        
        prompt = f"""
        Analyze this user query with full context and classify their intent:
        
        CURRENT QUERY: "{query}"
        
        CONVERSATION HISTORY (recent 5 messages):
        """
        
        for msg in conversation_history:
            prompt += f"User: {msg['user_message']}\nAssistant: {msg['agent_response'][:100]}...\n"
        
        prompt += f"""
        
        USER BEHAVIOR PATTERNS:
        """
        
        for pattern in user_patterns[:3]:  # Top 3 patterns
            prompt += f"- {pattern['pattern_type']}: {pattern['pattern_data']} (frequency: {pattern['frequency']})\n"
        
        prompt += f"""
        
        CLASSIFICATION TASK:
        Return JSON with:
        {{
            "intent": "greeting|casual_chat|data_analysis|content_creation|marketing_campaign|strategy_request|analysis_and_strategy|question|goodbye|help_request",
            "confidence": 0.0-1.0,
            "requires_workflow": true/false,
            "conversational_response": "response if no workflow needed",
            "task_type": "analysis|strategy|publishing|campaign|analysis_strategy|none",
            "suggested_agents": ["list", "of", "agents", "needed"],
            "proactive_suggestions": ["list", "of", "proactive", "suggestions"],
            "context_understanding": "what you understood from the conversation context"
        }}
        
        EXAMPLES:
        - If user uploaded file and asks for analysis + strategy → "analysis_and_strategy" with agents ["data_analyst", "creative_strategist"]
        - If user seems stuck or confused → add proactive_suggestions
        - If continuing previous conversation → use context_understanding
        - If user just greeting → conversational_response with helpful suggestions
        """
        
        return prompt
    
    def _intelligent_fallback_classification(self, query: str,
            conversation_history: List[Dict], user_patterns: List[Dict],
            user_data: Dict[str, Any]) -> Dict[str, Any]:
        """Enhanced fallback classification using patterns and context"""

        query_lower = query.lower().strip()

        # 🔥 NEW: Context check for uploaded data mention
        if user_data.get("csv_present", False) and any(
        phrase in query_lower for phrase in ["this is", "here is", "sales data", "my data"]
        ):
            return {
                "intent": "analysis_inquiry",
                "confidence": 0.85,
                "requires_workflow": False,
                "conversational_response": "Got your data. Shall I analyze it now?",
                "task_type": "none",
                "suggested_agents": ["data_analyst"],
                "proactive_suggestions": []
            }

        # Context-aware analysis
        has_recent_data_upload = any(
            "uploaded" in msg.get("agent_response", "").lower()
            for msg in conversation_history[:3]
        )

        recent_analysis = any(
            "analysis" in msg.get("intent", "")
            for msg in conversation_history[:3]
        )

        # Pattern-based learning
        frequent_patterns = [p for p in user_patterns if p["frequency"] > 2]

        # Enhanced intent detection
        if any(word in query_lower for word in ["hi", "hello", "hey", "good morning"]):
            suggestions = []
            if has_recent_data_upload and not recent_analysis:
                suggestions.append("I can analyze your uploaded data")
            if recent_analysis:
                suggestions.append(
                    "I can create a marketing strategy based on your analysis"
                )
            return {
                "intent": "greeting",
                "confidence": 0.9,
                "requires_workflow": False,
                "conversational_response": f"Hello! I'm your AI marketing assistant. {' '.join(suggestions) if suggestions else 'How can I help you today?'}",
                "task_type": "none",
                "suggested_agents": [],
                "proactive_suggestions": suggestions
            }
            
        # Smart analysis detection
        elif any(word in query_lower for word in ["analyze", "analysis", "data", "sales", "revenue"]):
            if any(word in query_lower for word in ["strategy", "improve", "recommend", "suggest", "plan"]):
                return {
                    "intent": "analysis_and_strategy",
                    "confidence": 0.9,
                    "requires_workflow": True,
                    "task_type": "analysis_strategy",
                    "suggested_agents": ["data_analyst", "creative_strategist"],
                    "proactive_suggestions": ["I'll analyze your data and create strategic recommendations"]
                }
            else:
                return {
                    "intent": "data_analysis",
                    "confidence": 0.8,
                    "requires_workflow": True,
                    "task_type": "analysis",
                    "suggested_agents": ["data_analyst"],
                    "proactive_suggestions": ["After analysis, I can suggest marketing strategies"]
                }
        
        # Strategy requests
        elif any(word in query_lower for word in ["strategy", "improve", "increase", "boost", "grow"]):
            agents = ["creative_strategist"]
            if has_recent_data_upload or recent_analysis:
                agents = ["data_analyst", "creative_strategist"]
                
            return {
                "intent": "strategy_request",
                "confidence": 0.8,
                "requires_workflow": True,
                "task_type": "analysis_strategy" if has_recent_data_upload else "strategy",
                "suggested_agents": agents,
                "proactive_suggestions": ["I can create data-driven strategies" if has_recent_data_upload else "I can create marketing strategies"]
            }
        
        # Help requests
        elif any(word in query_lower for word in ["help", "what can", "how do", "stuck", "don't know"]):
            return {
                "intent": "help_request",
                "confidence": 0.8,
                "requires_workflow": False,
                "conversational_response": "I can help you with:\n• Data analysis (upload CSV files)\n• Marketing strategy creation\n• Social media content\n• Campaign planning\n\nWhat would you like to work on?",
                "task_type": "none",
                "proactive_suggestions": ["Upload data for analysis", "Ask for marketing advice", "Create social media content"]
            }
        
        # Default intelligent response
        return {
            "intent": "casual_chat",
            "confidence": 0.6,
            "requires_workflow": False,
            "conversational_response": "I'm here to help with your marketing needs. Based on our conversation, I can assist with data analysis, strategy creation, or content development. What would you like to explore?",
            "task_type": "none",
            "proactive_suggestions": ["Tell me about your business goals", "Upload data for analysis", "Ask for marketing recommendations"]
        }
    
    def _learn_user_pattern(self, query: str, intent_data: Dict, session_id: str):
        """Learn from user interactions to improve future classifications"""
        
        pattern_data = {
            "query_type": intent_data.get("intent"),
            "keywords": self._extract_keywords(query),
            "task_type": intent_data.get("task_type"),
            "session_id": session_id
        }
        
        memory_store.learn_user_pattern("query_pattern", pattern_data)
    
    def _extract_keywords(self, query: str) -> List[str]:
        """Extract key terms from user query"""
        
        keywords = []
        important_words = ["analyze", "analysis", "strategy", "improve", "data", "sales", 
                          "marketing", "campaign", "social", "content", "help", "create"]
        
        query_lower = query.lower()
        for word in important_words:
            if word in query_lower:
                keywords.append(word)
        
        return keywords
    
    def _extract_json_from_response(self, text: str) -> Optional[Dict]:
        """Extract JSON from LLM response"""
        try:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1:
                json_str = text[start:end + 1]
                return json.loads(json_str)
        except:
            pass
        return None

# Global instance
intent_classifier = ContextAwareIntentClassifier()