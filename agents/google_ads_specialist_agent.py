import os
import ollama
import google.genai as genai
import json
import re
from agents.search_helper import google_search_tool
from config.settings import config
from typing import List, Dict, Optional, Any


class GoogleAdsSpecialistAgent:
    """
    Enhanced Google Ads Specialist Agent with:
    - Beautiful, readable output formatting
    - Proactive follow-up questions
    - Engaging conversational style
    - Actionable next-step suggestions
    """

    def __init__(self, city_file: str = None, socketio=None):
        # Load city names from JSON file if provided
        self.city_list = []
        self.socketio = socketio
        
        if city_file and city_file.endswith(".json") and os.path.exists(city_file):
            try:
                with open(city_file, "r", encoding="utf-8") as f:
                    self.city_list = json.load(f).get("cities", [])
            except Exception as e:
                print(f"[GoogleAdsSpecialist] Warning: could not load city file: {e}")

        # Fallback small set
        if not self.city_list:
            self.city_list = ["pune", "mumbai", "bangalore", "delhi", "new york", "london"]

    def _extract_business_and_location(self, goal: str) -> tuple:
        """Extract business type and location from the goal text dynamically."""
        business_topic, location = "business", "local area"
        gl = goal.lower()

        # Detect business type
        if "coffee shop" in gl or "cafe" in gl:
            business_topic = "artisanal coffee shop"
        elif "bakery" in gl:
            business_topic = "bakery"
        elif "restaurant" in gl:
            business_topic = "restaurant"
        elif "retail" in gl or "store" in gl or "shop" in gl:
            business_topic = "retail store"
        elif "gym" in gl or "fitness" in gl:
            business_topic = "fitness center"
        elif "salon" in gl or "spa" in gl:
            business_topic = "beauty salon"
        else:
            # Try to extract any business noun
            words = gl.split()
            if len(words) > 0:
                business_topic = words[0] + " business"

        # Regex: "in <city>"
        match = re.search(r"\bin\s+([a-zA-Z\s]+)", gl)
        if match:
            location = match.group(1).strip().title()
        else:
            # Search known city list
            for city in self.city_list:
                if city.lower() in gl:
                    location = city.title()
                    break

        return business_topic, location

    def _format_campaign_brief_beautifully(self, brief: Dict[str, Any]) -> str:
        """
        Transform raw JSON campaign brief into beautiful, readable text
        """
        output = f"""🎯 **{brief['title']}**

I've researched the best strategies for your campaign! Here's what I found:

"""
        
        for section in brief.get('sections', []):
            header = section.get('header', '')
            featured = section.get('featured', {})
            others = section.get('others', [])
            
            # Section header with emoji
            emoji = "🔑" if "keyword" in header.lower() else "🏢" if "competitor" in header.lower() else "✍️"
            output += f"## {emoji} {header}\n\n"
            
            # Featured result
            if featured.get('title'):
                output += f"**📌 Featured Resource:**\n"
                output += f"**[{featured['title']}]({featured.get('url', '#')})**\n"
                output += f"_{featured.get('summary', 'No description available')}_\n\n"
            
            # Other results
            if others:
                output += f"**📚 Additional Resources:**\n"
                for idx, item in enumerate(others[:5], 1):  # Limit to 5 for readability
                    output += f"{idx}. **[{item['title']}]({item.get('url', '#')})**\n"
                    output += f"   _{item.get('summary', 'No description available')}_\n\n"
            
            output += "---\n\n"
        
        return output

    def _generate_follow_up_questions(self, business_topic: str, location: str) -> List[Dict[str, str]]:
        """
        Generate engaging follow-up questions based on research
        """
        questions = [
            {
                "type": "ad_copy",
                "priority": "high",
                "question": f"💡 Would you like me to create compelling ad copy for your {business_topic}?",
                "action": "create_ad_copy"
            },
            {
                "type": "competitor_analysis",
                "priority": "medium",
                "question": f"🔍 Should I dive deeper into your top competitor's strategy in {location}?",
                "action": "analyze_competitor"
            },
            {
                "type": "campaign_plan",
                "priority": "high",
                "question": f"🚀 Want me to create a complete campaign launch plan with budget recommendations?",
                "action": "create_campaign_plan"
            },
            {
                "type": "keyword_expansion",
                "priority": "medium",
                "question": f"🎯 Need help expanding your keyword list with long-tail variations?",
                "action": "expand_keywords"
            }
        ]
        
        return questions

    def _generate_actionable_summary(self, business_topic: str, location: str) -> str:
        """
        Create an engaging summary with next steps
        """
        summary = f"""
✨ **Research Complete!**

I've gathered comprehensive insights for your {business_topic} campaign in {location}. 

**🎯 Quick Wins You Can Implement Today:**
• Use the top-performing keywords identified above
• Study the featured ad copy examples for inspiration
• Check out what your competitors are doing right

**💡 What I Can Help You With Next:**
I can create ad copy, analyze competitors in detail, or build a complete campaign strategy. Just let me know what you'd like to focus on!
"""
        return summary

    def _execute_campaign_research(self, goal: str, run_id: str, log_func: callable) -> Dict[str, Any]:
        """Enhanced research with beautiful formatting and follow-ups"""
        
        business_topic, location = self._extract_business_and_location(goal)
        
        log_func(f"🎯 Researching {business_topic} in {location}...")

        # Fetch extended results (top 7) with URLs
        log_func("🔍 Searching for top keywords...")
        all_keywords = google_search_tool(
            f"top keywords for {business_topic} ads in {location}",
            log_func,
            num_results=7
        ) or []
        
        log_func("🏢 Researching competitors...")
        all_competitors = google_search_tool(
            f"competitor {business_topic}s in {location}",
            log_func,
            num_results=7
        ) or []
        
        log_func("✍️ Finding ad copy examples...")
        all_ad_copy = google_search_tool(
            f"compelling ad copy examples for {business_topic}",
            log_func,
            num_results=7
        ) or []

        def make_section(header: str, items: List[Dict[str, Any]]) -> Dict[str, Any]:
            featured = items[0] if items else {}
            others = items[1:] if len(items) > 1 else []
            return {
                "header": header,
                "featured": {
                    "title": featured.get("title", ""),
                    "url": featured.get("link", ""),
                    "summary": featured.get("snippet", "")
                },
                "others": [
                    {
                        "title": it.get("title", ""),
                        "url": it.get("link", ""),
                        "summary": it.get("snippet", "")
                    }
                    for it in others
                ]
            }

        campaign_brief = {
            "title": f"Google Ads Campaign Brief for a {business_topic} in {location}",
            "sections": [
                make_section("Keywords Research", all_keywords),
                make_section("Competitor Research", all_competitors),
                make_section("Ad Copy Inspiration", all_ad_copy)
            ]
        }
        
        # Format beautifully
        formatted_output = self._format_campaign_brief_beautifully(campaign_brief)
        
        # Add summary
        summary = self._generate_actionable_summary(business_topic, location)
        formatted_output += summary
        
        # Generate follow-up questions
        follow_ups = self._generate_follow_up_questions(business_topic, location)
        
        # Emit interactive follow-up if socketio available
        if self.socketio and run_id:
            self.socketio.emit("interactive_prompt", {
                "run_id": run_id,
                "message": "Great! I've completed your campaign research. What would you like me to help you with next?",
                "options": [q["question"] for q in follow_ups[:3]],  # Show top 3
                "memory_key": f"{run_id}.next_action"
            })
        
        log_func("✅ Research complete with actionable insights!")
        
        return {
            "campaign_brief": campaign_brief,
            "formatted_output": formatted_output,
            "follow_up_questions": follow_ups,
            "business_context": {
                "business_type": business_topic,
                "location": location
            }
        }

    def run(self, action: str, params: dict, memory=None) -> dict:
        """Enhanced run method with better output"""
        
        if action == "research_campaign":
            goal = params.get("goal", "")
            if not goal:
                return {
                    "status": "error", 
                    "error": "I need more information about your campaign. Please tell me what type of business and location you're targeting."
                }

            log_func = params.get("log_func", print)
            run_id = params.get("run_id", "")
            
            try:
                result = self._execute_campaign_research(goal, run_id, log_func)
                
                # Store in memory
                if run_id and memory is not None:
                    try:
                        memory.write_short(f"{run_id}.campaign_research", result)
                        memory.write_short(f"{run_id}.business_context", result.get("business_context", {}))
                    except Exception as e:
                        log_func(f"[GoogleAdsSpecialist] Warning: could not write to memory: {e}")
                
                # Return formatted output instead of raw JSON
                return {
                    "status": "ok", 
                    "result": {
                        "campaign_brief": result.get("formatted_output", ""),
                        "raw_data": result.get("campaign_brief"),  # Keep for downstream use
                        "follow_up_questions": result.get("follow_up_questions", []),
                        "business_context": result.get("business_context", {})
                    }
                }
                
            except Exception as e:
                log_func(f"❌ Research failed: {str(e)}")
                return {
                    "status": "error",
                    "error": f"I encountered an issue while researching: {str(e)}. Please try again or rephrase your request."
                }
        
        return {
            "status": "error", 
            "error": f"I don't know how to handle the action '{action}'. I can help with 'research_campaign' - just ask me to research ads for your business!"
        }
