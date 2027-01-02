"""
mastodon_agent.py - Mastodon Integration Agent
Fetches user's post history, analyzes engagement, and generates marketing strategies
"""

import os
import re
from datetime import datetime
from mastodon import Mastodon
from collections import Counter
from config.settings import config


class MastodonAgent:
    def __init__(self, access_token=None, api_base_url=None):
        """
        Initialize Mastodon Agent with credentials
        
        Args:
            access_token: Mastodon API access token
            api_base_url: Your Mastodon instance URL (e.g., 'https://mastodon.social')
        """
        # Use config values as fallback
        self.access_token = access_token or config.MASTODON_TOKEN
        self.api_base_url = api_base_url or config.MASTODON_INSTANCE
        
        print("[DEBUG] MastodonAgent access_token:", self.access_token)
        print("[DEBUG] MastodonAgent api_base_url:", self.api_base_url)
        
        if not self.access_token or not self.api_base_url:
            raise ValueError("Mastodon credentials not provided. Set MASTODON_TOKEN and MASTODON_INSTANCE in config")
        
        self.mastodon = Mastodon(
            access_token=self.access_token,
            api_base_url=self.api_base_url
        )
        self.account = None
        self.user_id = None
    
    def run(self, action, params, memory):
        """
        Main entry point for PlanExecutor
        
        Args:
            action: Action to perform ('analyze_and_suggest', 'post_to_mastodon')
            params: Parameters for the action
            memory: Memory interface from PlanExecutor
        
        Returns:
            Dictionary with action results
        """
        if action == "analyze_and_suggest":
            limit = params.get("limit", 50)
            result = self.analyze_and_suggest(limit=limit)
            return {"status": "ok", "result": result}
        
        elif action == "post_to_mastodon":
            content = params.get("content")
            visibility = params.get("visibility", "public")
            result = self.post_to_mastodon(content=content, visibility=visibility)
            return {"status": "ok", "result": result}
        
        else:
            return {"status": "error", "error": f"Unknown action: {action}"}
    
    def authenticate(self):
        """Verify credentials and get user account info"""
        try:
            self.account = self.mastodon.account_verify_credentials()
            self.user_id = self.account['id']
            print(f"[MastodonAgent] Authenticated as {self.account['username']}")
            return True
        except Exception as e:
            print(f"[MastodonAgent] Authentication failed: {e}")
            return False
    
    def fetch_recent_posts(self, limit=50):
        """
        Fetch recent posts from the authenticated user
        
        Args:
            limit: Number of posts to fetch (max 80 per request)
        
        Returns:
            List of post dictionaries
        """
        try:
            if not self.user_id:
                self.authenticate()
            
            posts = self.mastodon.account_statuses(self.user_id, limit=limit)
            print(f"[MastodonAgent] Fetched {len(posts)} posts")
            return posts
        except Exception as e:
            print(f"[MastodonAgent] Error fetching posts: {e}")
            return []
    
    def clean_html(self, html_text):
        """Remove HTML tags from post content"""
        clean = re.compile('<.*?>')
        return re.sub(clean, '', html_text)
    
    @staticmethod
    def safe_int(value):
        """Safely convert value to int, return 0 if conversion fails"""
        try:
            return int(value)
        except (ValueError, TypeError):
            return 0
    
    def analyze_posts(self, posts):
        """
        Analyze posts for engagement metrics, topics, and trends
        
        Args:
            posts: List of Mastodon post objects
        
        Returns:
            Dictionary with analysis results
        """
        if not posts:
            return {"error": "No posts to analyze"}
        
        # Safely convert counts to integers
        total_posts = len(posts)
        total_replies = sum(self.safe_int(p.get('replies_count', 0)) for p in posts)
        total_reblogs = sum(self.safe_int(p.get('reblogs_count', 0)) for p in posts)
        total_favourites = sum(self.safe_int(p.get('favourites_count', 0)) for p in posts)
        
        # Sort posts by engagement (safely)
        posts_sorted = sorted(
            posts, 
            key=lambda x: self.safe_int(x.get('favourites_count', 0)) + self.safe_int(x.get('reblogs_count', 0)), 
            reverse=True
        )
        top_posts = posts_sorted[:5]
        
        # Extract hashtags
        all_hashtags = []
        for post in posts:
            tags = post.get('tags', [])
            all_hashtags.extend([tag['name'] for tag in tags])
        
        top_hashtags = Counter(all_hashtags).most_common(10)
        
        # Extract post times (hour of day) - safely handle date parsing
        post_hours = []
        for p in posts:
            created = p.get('created_at')
            if created:
                try:
                    post_hours.append(datetime.fromisoformat(str(created).replace('Z', '+00:00')).hour)
                except Exception:
                    pass
        
        best_posting_hour = Counter(post_hours).most_common(1)[0][0] if post_hours else 12
        
        analysis = {
            "total_posts": total_posts,
            "total_engagement": total_replies + total_reblogs + total_favourites,
            "avg_engagement_per_post": (total_replies + total_reblogs + total_favourites) / total_posts if total_posts > 0 else 0,
            "total_replies": total_replies,
            "total_reblogs": total_reblogs,
            "total_favourites": total_favourites,
            "top_posts": [
                {
                    "content": self.clean_html(p.get('content', ''))[:150],
                    "engagement": self.safe_int(p.get('favourites_count', 0)) + self.safe_int(p.get('reblogs_count', 0)),
                    "url": p.get('url', '')
                } for p in top_posts
            ],
            "top_hashtags": top_hashtags,
            "best_posting_hour": best_posting_hour,
            "engagement_rate": (total_favourites / total_posts) if total_posts > 0 else 0
        }
        
        return analysis
    
    def generate_strategy_suggestions(self, analysis):
        """
        Generate actionable marketing strategy based on post analysis
        
        Args:
            analysis: Dictionary from analyze_posts()
        
        Returns:
            Dictionary with strategy recommendations
        """
        suggestions = []
        
        # Engagement recommendations
        if analysis['avg_engagement_per_post'] < 10:
            suggestions.append({
                "priority": "high",
                "type": "engagement",
                "message": f"Low average engagement ({analysis['avg_engagement_per_post']:.1f} per post). Consider using more engaging content formats, questions, or polls."
            })
        else:
            suggestions.append({
                "priority": "medium",
                "type": "engagement",
                "message": f"Good engagement rate ({analysis['avg_engagement_per_post']:.1f} per post). Keep up the momentum!"
            })
        
        # Hashtag recommendations
        if analysis['top_hashtags']:
            top_3 = [f"#{tag[0]}" for tag in analysis['top_hashtags'][:3]]
            suggestions.append({
                "priority": "medium",
                "type": "hashtags",
                "message": f"Your top hashtags are {', '.join(top_3)}. Continue using these and explore related tags."
            })
        else:
            suggestions.append({
                "priority": "high",
                "type": "hashtags",
                "message": "You're not using hashtags effectively. Add 2-3 relevant hashtags per post to increase discoverability."
            })
        
        # Timing recommendations
        suggestions.append({
            "priority": "medium",
            "type": "timing",
            "message": f"Your posts around {analysis['best_posting_hour']}:00 tend to perform well. Schedule important posts during this time."
        })
        
        # Content recommendations based on top posts
        if analysis['top_posts']:
            suggestions.append({
                "priority": "high",
                "type": "content",
                "message": f"Your best post: '{analysis['top_posts'][0]['content']}' - Create similar content styles.",
                "example_url": analysis['top_posts'][0]['url']
            })
        
        return {
            "summary": f"Analyzed {analysis['total_posts']} posts with {analysis['total_engagement']} total engagements.",
            "suggestions": suggestions,
            "next_actions": [
                "Create content similar to your top-performing posts",
                f"Post during peak hours (around {analysis['best_posting_hour']}:00)",
                "Use hashtags consistently for better reach"
            ]
        }
    
    def analyze_and_suggest(self, limit=50):
        """
        Complete workflow: Fetch, analyze, and generate strategy
        
        Args:
            limit: Number of recent posts to analyze
        
        Returns:
            Dictionary with full analysis and strategy
        """
        print(f"[MastodonAgent] Starting analysis workflow...")
        
        # Authenticate
        if not self.authenticate():
            return {"error": "Authentication failed"}
        
        # Fetch posts
        posts = self.fetch_recent_posts(limit=limit)
        if not posts:
            return {"error": "No posts found or failed to fetch"}
        
        # Analyze
        analysis = self.analyze_posts(posts)
        
        # Generate strategy
        strategy = self.generate_strategy_suggestions(analysis)
        
        return {
            "status": "success",
            "analysis": analysis,
            "strategy": strategy
        }
    
    def post_to_mastodon(self, content, visibility='public'):
        """
        Post new content to Mastodon
        
        Args:
            content: Text content to post
            visibility: 'public', 'unlisted', 'private', or 'direct'
        
        Returns:
            Posted status object or error
        """
        try:
            status = self.mastodon.status_post(content, visibility=visibility)
            print(f"[MastodonAgent] Posted successfully: {status['url']}")
            return {"status": "success", "url": status['url'], "id": status['id']}
        except Exception as e:
            print(f"[MastodonAgent] Error posting: {e}")
            return {"status": "error", "message": str(e)}


# Example usage
if __name__ == "__main__":
    # Initialize agent (will use config values)
    agent = MastodonAgent()
    
    # Run complete analysis
    result = agent.analyze_and_suggest(limit=50)
    
    if result.get('status') == 'success':
        print("\n=== ANALYSIS ===")
        print(f"Total Posts: {result['analysis']['total_posts']}")
        print(f"Total Engagement: {result['analysis']['total_engagement']}")
        print(f"\nTop Hashtags: {result['analysis']['top_hashtags'][:5]}")
        
        print("\n=== STRATEGY SUGGESTIONS ===")
        for suggestion in result['strategy']['suggestions']:
            print(f"[{suggestion['priority'].upper()}] {suggestion['message']}")
    else:
        print(f"Error: {result.get('error')}")
