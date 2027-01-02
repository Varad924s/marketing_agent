import time
from typing import Dict, Any, List, Optional
from memory.enhanced_memory import memory_store


class ProactiveAgent:
    """
    ✅ ENHANCED: Smart proactive agent with phase-aware suggestions
    
    This agent now:
    - Works in tandem with app.py's phase-based suggestion system
    - Provides intelligent feedback learning
    - Detects user patterns and struggles
    - NO LONGER manages suggestion emissions (app.py handles that)
    - Focus: Learning, feedback, and context analysis
    """
    
    def __init__(self, socketio=None):
        self.socketio = socketio
        print("[ProactiveAgent] Initialized - Phase-aware context analyzer")
    
    def monitor_and_suggest(self, context: Dict[str, Any], session_id: str, run_id: str = None) -> Optional[Dict[str, Any]]:
        """
        ✅ DEPRECATED: This method is now handled by app.py's emit_contextual_suggestion()
        
        Keeping this for backward compatibility, but it will return None
        since app.py manages the phase transitions.
        
        NOTE: app.py now handles:
        - Phase 1: Analysis → Strategy/Recovery/Anomaly
        - Phase 2: Strategy → Post to Platform
        - Phase 3: Content → Publishing
        - Phase 4: Posted → Stats/Research/New Campaign
        """
        print(f"[ProactiveAgent] monitor_and_suggest called (handled by app.py phases)")
        
        # Return None - app.py now manages suggestion emission
        # This keeps backward compatibility without duplicate suggestions
        return None
    
    def get_contextual_feedback_for_phase(self, phase: str, context: Dict[str, Any]) -> str:
        """
        ✅ NEW: Get intelligent feedback message for display during phase transitions
        Used by app.py to show contextual messages while actions execute
        """
        phase_messages = {
            'analysis_to_strategy': '📊 Analysis complete! Analyzing options for next steps...',
            'strategy_to_post': '🎯 Strategy ready! Preparing publishing options...',
            'content_to_platform': '✨ Content generated! Getting platform options...',
            'post_to_stats': '📈 Post published! Preparing next-step options...',
        }
        return phase_messages.get(phase, 'Processing...')
    
    def analyze_user_patterns(self, session_id: str) -> Dict[str, Any]:
        """Analyze user patterns for personalized suggestions and learning"""
        try:
            patterns = memory_store.get_user_patterns("query_pattern") or []
            
            analysis = {
                "frequent_analyzer": False,
                "prefers_strategy": False,
                "prefers_research": False,
                "prefers_content": False,
                "needs_guidance": False,
                "posting_preference": None,  # 'linkedin', 'mastodon', or 'both'
                "analysis_frequency": 0,
                "strategy_frequency": 0,
                "research_frequency": 0,
                "content_frequency": 0,
                "success_rate": 0.0
            }
            
            if patterns:
                # Count each task type
                analysis_count = sum(1 for p in patterns if p.get('pattern_data', {}).get('task_type') == 'analysis')
                strategy_count = sum(1 for p in patterns if p.get('pattern_data', {}).get('task_type') == 'strategy')
                research_count = sum(1 for p in patterns if p.get('pattern_data', {}).get('task_type') == 'research')
                content_count = sum(1 for p in patterns if p.get('pattern_data', {}).get('task_type') == 'content')
                
                total = analysis_count + strategy_count + research_count + content_count
                
                # Set frequencies
                analysis['analysis_frequency'] = analysis_count
                analysis['strategy_frequency'] = strategy_count
                analysis['research_frequency'] = research_count
                analysis['content_frequency'] = content_count
                
                # Pattern detection
                analysis["frequent_analyzer"] = analysis_count >= 3
                analysis["prefers_strategy"] = strategy_count > analysis_count
                analysis["prefers_research"] = research_count >= 2
                analysis["prefers_content"] = content_count >= 2
                
                # Posting preference
                linkedin_posts = sum(1 for p in patterns if p.get('pattern_data', {}).get('platform') == 'linkedin')
                mastodon_posts = sum(1 for p in patterns if p.get('pattern_data', {}).get('platform') == 'mastodon')
                
                if linkedin_posts > mastodon_posts:
                    analysis['posting_preference'] = 'linkedin'
                elif mastodon_posts > linkedin_posts:
                    analysis['posting_preference'] = 'mastodon'
                elif linkedin_posts > 0 and mastodon_posts > 0:
                    analysis['posting_preference'] = 'both'
                
                # Success rate (feedback-based)
                successful = sum(1 for p in patterns if p.get('pattern_data', {}).get('successful', False))
                analysis['success_rate'] = successful / total if total > 0 else 0.0
            
            print(f"[ProactiveAgent] User patterns analyzed: {analysis}")
            return analysis
        
        except Exception as e:
            print(f"[ProactiveAgent] Error analyzing patterns: {e}")
            return {}
    
    def learn_from_feedback(self, suggestion_type: str, user_response: str, session_id: str):
        """
        ✅ ENHANCED: Learn from user feedback to improve future suggestions
        Tracks which suggestions users accept/reject for personalization
        """
        try:
            # Determine if response is positive/negative
            positive_responses = ["yes", "sure", "ok", "proceed", "go ahead", "selected"]
            is_positive = any(resp in user_response.lower() for resp in positive_responses)
            
            feedback_data = {
                "suggestion_type": suggestion_type,
                "user_response": user_response,
                "is_positive": is_positive,
                "session_id": session_id,
                "timestamp": time.time()
            }
            
            # Store feedback
            memory_store.learn_user_pattern("proactive_feedback", feedback_data)
            
            # Store successful suggestions separately for higher weight
            if is_positive:
                memory_store.learn_user_pattern("successful_suggestion", {
                    "type": suggestion_type,
                    "response": user_response,
                    "timestamp": time.time()
                })
                print(f"✅ [ProactiveAgent] POSITIVE feedback learned: {suggestion_type}")
            else:
                memory_store.learn_user_pattern("rejected_suggestion", {
                    "type": suggestion_type,
                    "response": user_response,
                    "timestamp": time.time()
                })
                print(f"❌ [ProactiveAgent] Feedback learned (user declined): {suggestion_type}")
        
        except Exception as e:
            print(f"[ProactiveAgent] Error learning from feedback: {e}")
    
    def detect_user_struggle(self, user_message: str, session_id: str) -> bool:
        """
        Detect if user is confused or struggling
        Returns True if struggle indicators found
        """
        try:
            confusion_indicators = [
                "i don't know", "how do i", "help", "confused", "stuck",
                "what should", "can you help", "not sure", "unclear",
                "error", "failed", "problem", "broken", "doesn't work"
            ]
            
            message_lower = user_message.lower()
            struggle_detected = any(indicator in message_lower for indicator in confusion_indicators)
            
            if struggle_detected:
                print(f"⚠️ [ProactiveAgent] User struggle detected in message: '{user_message[:50]}...'")
            
            return struggle_detected
        
        except Exception as e:
            print(f"[ProactiveAgent] Error detecting struggle: {e}")
            return False
    
    def predict_next_action(self, current_phase: str, user_history: List[Dict]) -> str:
        """
        ✅ NEW: Predict user's likely next action based on history and phase
        Used by app.py to anticipate user's next move
        
        Returns: predicted action string
        """
        try:
            # Analyze recent history
            recent_actions = [h.get('action') for h in user_history[-5:] if 'action' in h]
            
            # Map phase to predicted next action
            phase_predictions = {
                'analysis_to_strategy': 'create_strategy',  # Most users choose strategy after analysis
                'strategy_to_post': 'publish_linkedin',     # Default to LinkedIn if available
                'content_to_platform': 'publish_mastodon',  # Or Mastodon
                'post_to_stats': 'view_stats',              # Most users check stats after posting
            }
            
            predicted = phase_predictions.get(current_phase, 'unknown')
            print(f"[ProactiveAgent] Predicted next action for phase '{current_phase}': {predicted}")
            
            return predicted
        
        except Exception as e:
            print(f"[ProactiveAgent] Error predicting next action: {e}")
            return "unknown"
    
    def get_personalized_message(self, action: str, user_patterns: Dict[str, Any]) -> str:
        """
        ✅ NEW: Generate personalized messages based on user patterns
        Makes suggestions feel tailored to user's behavior
        """
        try:
            # Base messages
            base_messages = {
                'create_strategy': 'Would you like me to create a tailored marketing strategy?',
                'publish_linkedin': 'Post to LinkedIn to reach your professional network?',
                'publish_mastodon': 'Share on Mastodon to engage with the tech community?',
                'view_stats': 'Check your post engagement on Mastodon?',
                'research_competitors': 'Deep-dive into competitor strategies?',
                'new_campaign': 'Ready to create another campaign?'
            }
            
            message = base_messages.get(action, 'What would you like to do next?')
            
            # Personalize based on patterns
            if user_patterns.get('frequent_analyzer'):
                message = f"📊 {message}"
            elif user_patterns.get('prefers_strategy'):
                message = f"🎯 {message}"
            elif user_patterns.get('prefers_content'):
                message = f"✨ {message}"
            
            return message
        
        except Exception as e:
            print(f"[ProactiveAgent] Error generating personalized message: {e}")
            return "What would you like to do next?"
    
    def should_show_suggestion(self, suggestion_type: str, user_history: List[Dict]) -> bool:
        """
        ✅ NEW: Determine if a suggestion should be shown based on user history
        Prevents showing suggestions the user repeatedly rejects
        """
        try:
            # Count rejections for this suggestion type
            rejections = sum(1 for h in user_history if h.get('type') == suggestion_type and not h.get('accepted'))
            
            # If user rejected this suggestion 3+ times, don't show it again
            if rejections >= 3:
                print(f"[ProactiveAgent] Suppressing '{suggestion_type}' (user rejected {rejections} times)")
                return False
            
            return True
        
        except Exception as e:
            print(f"[ProactiveAgent] Error checking suggestion eligibility: {e}")
            return True
    
    def update_session_context(self, session_id: str, context_update: Dict[str, Any]):
        """
        ✅ NEW: Update session context in memory for future suggestions
        Called by app.py when workflow progresses
        """
        try:
            current_context = memory_store.read_short(f"{session_id}.proactive_context") or {}
            current_context.update(context_update)
            memory_store.write_short(f"{session_id}.proactive_context", current_context)
            
            print(f"[ProactiveAgent] Session context updated: {list(context_update.keys())}")
        
        except Exception as e:
            print(f"[ProactiveAgent] Error updating session context: {e}")
    
    def generate_completion_summary(self, session_id: str, run_id: str) -> str:
        """
        ✅ NEW: Generate a summary of the workflow for user feedback
        """
        try:
            # Get workflow results from memory
            execution_result = memory_store.read_short(f"{run_id}.execution_summary") or {}
            analysis_result = memory_store.read_short(f"{run_id}.s1_result") or {}
            strategy_result = memory_store.read_short(f"{run_id}.strategy") or {}
            
            steps_completed = len(execution_result.get('steps', []))
            
            summary = f"""
✅ Workflow Complete!

📊 Steps Completed: {steps_completed}
💾 Analysis: {'Yes' if analysis_result else 'No'}
📝 Strategy: {'Yes' if strategy_result else 'No'}

Thank you for using MarketMind! Feel free to start a new analysis anytime.
            """
            
            return summary.strip()
        
        except Exception as e:
            print(f"[ProactiveAgent] Error generating completion summary: {e}")
            return "✅ Workflow complete! Ready for your next task."


# Global instance
proactive_agent = ProactiveAgent()