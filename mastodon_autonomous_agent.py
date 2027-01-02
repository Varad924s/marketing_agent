#!/usr/bin/env python3
"""
Mastodon Autonomous Agent - Posts automatically using free Mastodon API
No restrictions, no anti-bot measures, completely autonomous!
"""

import requests
import json
import os
from datetime import datetime
from typing import Dict, Any, List, Optional

class MastodonAutonomousAgent:
    """
    Mastodon posting agent with permission system using free API.
    Asks for user permission before posting - completely legal and controlled!
    """
    
    def __init__(self, manager_log_func: callable, require_permission: bool = True):
        self.log = manager_log_func
        self.base_url = None
        self.access_token = None
        self.instance = None
        self.require_permission = require_permission
        
        # Popular Mastodon instances (you can choose any)
        self.popular_instances = {
            'mastodon.social': 'https://mastodon.social',
            'mastodon.online': 'https://mastodon.online', 
            'mstdn.social': 'https://mstdn.social',
            'fosstodon.org': 'https://fosstodon.org',
            'techhub.social': 'https://techhub.social',
            'indieweb.social': 'https://indieweb.social',
            'mastodon.art': 'https://mastodon.art',
            'mastodon.gamedev.place': 'https://mastodon.gamedev.place'
        }
    
    def setup_mastodon_connection(self, instance_url: str, access_token: str):
        """Setup connection to Mastodon instance."""
        try:
            self.base_url = instance_url.rstrip('/')
            self.access_token = access_token
            self.instance = instance_url.split('//')[1].split('/')[0]
            
            self.log(f"🔗 Connected to Mastodon instance: {self.instance}")
            
            # Test connection
            headers = {'Authorization': f'Bearer {access_token}'}
            response = requests.get(f"{self.base_url}/api/v1/accounts/verify_credentials", headers=headers)
            
            if response.status_code == 200:
                account_info = response.json()
                self.log(f"✅ Successfully connected as: @{account_info['username']}@{self.instance}")
                return True
            else:
                self.log(f"❌ Connection failed: {response.status_code}")
                return False
                
        except Exception as e:
            self.log(f"❌ Setup failed: {e}")
            return False
    
    def generate_mastodon_content(self, business_data: Dict[str, Any], business_type: str = None) -> List[str]:
        """Generate Mastodon-specific content based on business data."""
        
        # Extract business insights
        performance_trend = business_data.get('business_insights', {}).get('performance_trend', 'stable')
        urgency_level = business_data.get('business_insights', {}).get('urgency_level', 'normal')
        avg_sales = business_data.get('business_insights', {}).get('key_metrics', {}).get('avg_daily_sales', 0)
        total_sales = business_data.get('business_insights', {}).get('key_metrics', {}).get('total_sales', 0)
        
        # Detect business type if not provided
        if not business_type:
            business_type = self._detect_business_type(business_data)
        
        # Generate content based on performance and business type
        content_posts = []
        
        if performance_trend == 'growing':
            content_posts.extend(self._generate_growth_content(business_type, avg_sales, total_sales))
        elif performance_trend == 'declining':
            content_posts.extend(self._generate_urgency_content(business_type, avg_sales))
        else:
            content_posts.extend(self._generate_stable_content(business_type, avg_sales))
        
        # Add business-specific content
        content_posts.extend(self._generate_business_specific_content(business_type, business_data))
        
        return content_posts
    
    def _detect_business_type(self, business_data: Dict[str, Any]) -> str:
        """Detect business type from business data."""
        # This could be enhanced with more sophisticated detection
        return 'general_business'
    
    def _generate_growth_content(self, business_type: str, avg_sales: float, total_sales: float) -> List[str]:
        """Generate content for growing businesses."""
        
        growth_templates = {
            'bakery': [
                f"🥐 Our bakery is rising like our fresh bread! 🍞 Grateful for our amazing community supporting us with ${avg_sales:.0f} in average daily sales. Every morning starts with passion and the finest ingredients! #BakeryLife #FreshBaked #CommunityLove #SupportLocal",
                f"📈 Growth update: Our artisan bakery is thriving! ${total_sales:,.0f} in total sales thanks to customers who appreciate quality and craftsmanship. What's your favorite baked treat? #BakerySuccess #ArtisanBread #LocalBusiness #Growth"
            ],
            'coffee_shop': [
                f"☕ Our coffee shop is buzzing with energy! 🌟 From morning espresso rushes to afternoon study sessions, you've made us the heart of the community. ${avg_sales:.0f} average daily sales shows your love for quality coffee! #CoffeeSuccess #CommunityHub #QualityCoffee #SupportLocal",
                f"📊 Coffee shop growth: ${total_sales:,.0f} in total sales! Every cup tells a story of community, quality, and passion. Thank you for making us your coffee destination! #CoffeeCulture #BusinessGrowth #CommunitySupport"
            ],
            'restaurant': [
                f"🍽️ Our restaurant is serving success! 👨‍🍳 ${avg_sales:.0f} average daily sales reflects our commitment to fresh ingredients and exceptional service. Every dish is crafted with love! #RestaurantLife #CulinaryPassion #FreshFood #LocalDining",
                f"🎉 Restaurant milestone: ${total_sales:,.0f} in total sales! Our chef's passion for creative dishes is being celebrated nightly. Thank you for making every service a success story! #RestaurantSuccess #ChefSpecial #DiningExperience"
            ],
            'general_business': [
                f"📈 Business growth update: ${avg_sales:.0f} average daily sales! Our success comes from quality service, customer focus, and community support. Grateful for your trust! #BusinessGrowth #CustomerSatisfaction #CommunitySupport #Success",
                f"🎯 Milestone achieved: ${total_sales:,.0f} in total sales! This growth reflects our commitment to excellence and the amazing community that supports us. #BusinessSuccess #Milestone #CommunityLove #Growth"
            ]
        }
        
        return growth_templates.get(business_type, growth_templates['general_business'])
    
    def _generate_urgency_content(self, business_type: str, avg_sales: float) -> List[str]:
        """Generate content for businesses needing attention."""
        
        urgency_templates = {
            'bakery': [
                f"🥐💪 Time for a bakery comeback! 🍞 We're working hard to bring you even better breads and pastries. Special offers this week - don't miss our artisan creations! Your support means everything! #BakeryComeback #SpecialOffers #FreshBaked #SupportLocal",
                f"🔄 Bakery improvement mode: Listening to your feedback and enhancing our recipes! Every loaf is still made with passion and quality ingredients. What would you like to see more of? #BakeryImprovement #CustomerFeedback #QualityFirst #CommunitySupport"
            ],
            'coffee_shop': [
                f"☕💪 Coffee comeback time! 💪 We're perfecting new recipes and introducing special offers. 25% off signature drinks this week - come warm up our space! #CoffeeComeback #SpecialOffers #QualityCoffee #CommunitySupport",
                f"🔄 Coffee shop evolution: Working hard to improve and serve you better! Your feedback helps us enhance our coffee offerings and community space. #CoffeeImprovement #CommunityFeedback #QualityService #SupportLocal"
            ],
            'restaurant': [
                f"🍽️⚡ Restaurant revival! ⚡ Our chef is experimenting with new dishes and we're introducing special pricing. Experience exceptional flavors while supporting local culinary artistry! #RestaurantComeback #ChefSpecial #FreshIngredients #LocalDining",
                f"🔄 Culinary improvement: Enhancing our menu based on your feedback! Every dish is crafted with fresh ingredients and innovative techniques. What flavors inspire you? #RestaurantImprovement #CulinaryInnovation #CustomerFeedback #FreshFood"
            ],
            'general_business': [
                f"💼🔔 Business improvement mode! 🔔 Working hard to enhance our services and deliver even better results. Your feedback drives our continuous improvement! #BusinessImprovement #CustomerFeedback #ServiceExcellence #CommunitySupport",
                f"🔄 Growth focus: Analyzing customer feedback and enhancing our offerings! We're committed to providing exceptional value and service. How can we serve you better? #BusinessGrowth #CustomerSatisfaction #ServiceImprovement #CommunityEngagement"
            ]
        }
        
        return urgency_templates.get(business_type, urgency_templates['general_business'])
    
    def _generate_stable_content(self, business_type: str, avg_sales: float) -> List[str]:
        """Generate content for stable businesses."""
        
        stable_templates = {
            'bakery': [
                f"🥐🌅 Fresh from our ovens, straight to your heart! 🍞 Every morning begins with the aroma of fresh-baked bread and pastries crafted with love and premium ingredients. What's your morning ritual? #FreshBaked #MorningTreats #ArtisanBread #BakingLove #CommunityFavorites",
                f"🍞 Bakery life: Consistent quality, traditional techniques, and community love! ${avg_sales:.0f} average daily sales reflects your trust in our craftsmanship. Thank you for choosing us for your daily bread! #BakeryLife #QualityFirst #TraditionalBaking #CommunitySupport"
            ],
            'coffee_shop': [
                f"☕🏠 Your neighborhood coffee sanctuary awaits! 🏠 Whether you're powering through the morning, taking an afternoon break, or catching up with friends, we've got the perfect brew and atmosphere for every moment. #CoffeeSanctuary #PerfectBrew #LocalCafe #CoffeeRituals #CommunitySpace",
                f"☕ Coffee consistency: Quality beans, skilled baristas, welcoming atmosphere! ${avg_sales:.0f} average daily sales shows your appreciation for our coffee culture. What's your go-to order? #CoffeeCulture #QualityCoffee #BaristaCraft #CommunityHub #SupportLocal"
            ],
            'restaurant': [
                f"🍽️👨‍🍳 Where culinary passion meets fresh ingredients! 👨‍🍳 Every dish is a story of creativity, technique, and love for exceptional flavors. From farm-fresh ingredients to innovative techniques, we're crafting memorable dining experiences. #CulinaryPassion #FreshIngredients #DiningExperience #FlavorJourney #FoodArt",
                f"🍽️ Restaurant excellence: Consistent quality, fresh ingredients, exceptional service! ${avg_sales:.0f} average daily sales reflects your trust in our culinary expertise. What flavors inspire you? #RestaurantExcellence #FreshFood #CulinaryCraft #DiningExperience #CommunitySupport"
            ],
            'general_business': [
                f"🌟💫 Committed to excellence in everything we do! 💫 Quality, reliability, and genuine care define every interaction. Your success and satisfaction drive our passion for continuous improvement. #CommittedToExcellence #QualityFirst #CustomerCentric #ContinuousImprovement #ServiceWithPassion",
                f"💼 Business consistency: Reliable service, quality results, customer focus! ${avg_sales:.0f} average daily sales shows your trust in our professional expertise. How can we serve you better today? #BusinessExcellence #ServiceQuality #CustomerSatisfaction #ProfessionalService #CommunitySupport"
            ]
        }
        
        return stable_templates.get(business_type, stable_templates['general_business'])
    
    def _generate_business_specific_content(self, business_type: str, business_data: Dict[str, Any]) -> List[str]:
        """Generate business-specific content."""
        
        specific_content = {
            'bakery': [
                "🥐 Behind the scenes: Our bakers start at 4 AM to ensure you get the freshest bread and pastries. Every product is made with traditional techniques and premium ingredients! #BehindTheScenes #BakingProcess #QualityIngredients #ArtisanCraft",
                "🍞 Bread education: Did you know our sourdough starter is over 5 years old? It's the secret to our signature flavor and texture. Traditional methods, modern quality! #BreadEducation #Sourdough #TraditionalBaking #ArtisanBread #BakingSecrets"
            ],
            'coffee_shop': [
                "☕ Coffee education: We source our beans directly from sustainable farms. Every cup supports fair trade and environmental responsibility. Taste the difference quality makes! #CoffeeEducation #FairTrade #SustainableCoffee #QualityBeans #DirectTrade",
                "🌱 Coffee culture: From bean to cup, we're passionate about every step of the coffee journey. Our baristas are trained in the art of perfect extraction! #CoffeeCulture #BaristaTraining #CoffeeJourney #PerfectBrew #CoffeePassion"
            ],
            'restaurant': [
                "👨‍🍳 Chef's corner: Our chef sources ingredients from local farms within 50 miles. Fresh, seasonal, and sustainable - that's our commitment to quality! #ChefCorner #LocalIngredients #FarmToTable #SeasonalCooking #SustainableDining",
                "🍽️ Culinary craft: Every dish is plated with precision and passion. We believe food is art, and every meal should be a memorable experience! #CulinaryCraft #FoodArt #PlatingArt #MemorableDining #ChefPassion"
            ],
            'general_business': [
                "💼 Business insights: Success comes from understanding our customers' needs and delivering solutions that make a real difference. Your feedback shapes our growth! #BusinessInsights #CustomerFocus #SolutionOriented #BusinessGrowth #CustomerFeedback",
                "🎯 Service excellence: We measure our success by your satisfaction. Every interaction is an opportunity to exceed expectations and build lasting relationships! #ServiceExcellence #CustomerSatisfaction #RelationshipBuilding #ExceedExpectations #BusinessSuccess"
            ]
        }
        
        return specific_content.get(business_type, specific_content['general_business'])
    
    def post_to_mastodon(self, content: str, visibility: str = 'public', media_ids: List[str] = None) -> bool:
        """Post content to Mastodon."""
        try:
            if not self.base_url or not self.access_token:
                self.log("❌ Mastodon connection not established")
                return False
            
            headers = {
                'Authorization': f'Bearer {self.access_token}',
                'Content-Type': 'application/json'
            }
            
            data = {
                'status': content,
                'visibility': visibility  # public, unlisted, private, direct
            }
            
            if media_ids:
                data['media_ids'] = media_ids
            
            response = requests.post(
                f"{self.base_url}/api/v1/statuses",
                headers=headers,
                json=data
            )
            
            if response.status_code == 200:
                post_data = response.json()
                self.log(f"✅ Posted to Mastodon: {post_data['url']}")
                return True
            else:
                self.log(f"❌ Post failed: {response.status_code} - {response.text}")
                return False
                
        except Exception as e:
            self.log(f"❌ Posting error: {e}")
            return False
    
    def _request_posting_permission(self, content: str, platform: str = "Mastodon") -> bool:
        """Request user permission before posting content."""
        
        if not self.require_permission:
            return True
        
        print("\n" + "="*60)
        print(f"📝 CONTENT READY FOR {platform.upper()} POSTING")
        print("="*60)
        print(f"\n📋 Content to be posted:")
        print("-" * 40)
        print(content)
        print("-" * 40)
        print(f"\n🎯 Platform: {platform}")
        print(f"🌐 Instance: {self.instance}")
        print(f"⏰ Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print("\n" + "="*60)
        
        while True:
            response = input(f"\n🤔 Do you want to post this content to {platform}? (y/n/s=skip all): ").lower().strip()
            
            if response in ['y', 'yes']:
                print(f"✅ Permission granted! Posting to {platform}...")
                return True
            elif response in ['n', 'no']:
                print(f"❌ Permission denied. Skipping this post.")
                return False
            elif response in ['s', 'skip']:
                print(f"⏭️ Skipping all remaining posts.")
                return 'skip_all'
            else:
                print("Please enter 'y' for yes, 'n' for no, or 's' to skip all remaining posts.")
    
    def run_autonomous_workflow(self, action_request: str, business_data: Dict[str, Any], 
                              instance_url: str, access_token: str, business_type: str = None) -> Dict[str, Any]:
        """Run the autonomous Mastodon posting workflow."""
        
        self.log("🐘 Starting AUTONOMOUS Mastodon workflow...")
        self.log("✅ No restrictions, no anti-bot measures, completely legal!")
        
        # Setup connection
        if not self.setup_mastodon_connection(instance_url, access_token):
            return {'error': 'Failed to connect to Mastodon instance'}
        
        # Generate content
        content_posts = self.generate_mastodon_content(business_data, business_type)
        self.log(f"📝 Generated {len(content_posts)} posts for Mastodon")
        
        results = {
            'workflow_type': 'autonomous_mastodon_posting',
            'instance': self.instance,
            'total_posts': len(content_posts),
            'successful_posts': [],
            'failed_posts': [],
            'posted_content': []
        }
        
        # Post each content piece with permission
        for i, content in enumerate(content_posts, 1):
            self.log(f"📋 Showing content {i}/{len(content_posts)} for approval...")
            
            # Request permission before posting
            permission = self._request_posting_permission(content, "Mastodon")
            
            if permission == 'skip_all':
                self.log("⏭️ User chose to skip all remaining posts")
                break
            elif permission:
                self.log(f"📤 Posting {i}/{len(content_posts)} to Mastodon...")
                self.log(f"📝 Content: {content[:100]}...")
                
                if self.post_to_mastodon(content):
                    results['successful_posts'].append(i)
                    results['posted_content'].append(content)
                    self.log(f"✅ Post {i} successful!")
                else:
                    results['failed_posts'].append(i)
                    self.log(f"❌ Post {i} failed!")
                
                # Wait between posts (Mastodon is friendly to automation)
                if i < len(content_posts):
                    import time
                    time.sleep(2)  # 2 seconds between posts
            else:
                self.log(f"❌ Post {i} skipped by user")
                results['failed_posts'].append(i)
        
        self.log(f"🎉 Autonomous Mastodon workflow completed!")
        self.log(f"✅ {len(results['successful_posts'])}/{len(content_posts)} posts successful")
        
        return results

def test_mastodon_agent():
    """Test the Mastodon autonomous agent."""
    
    def test_logger(message: str):
        print(f"[MASTODON_AGENT] {message}")
    
    print("🐘 Mastodon Autonomous Agent Test")
    print("=" * 50)
    print("✅ No restrictions or anti-bot measures")
    print("✅ Free API with no rate limits")
    print("✅ Completely autonomous posting")
    print("✅ Open source and federated")
    print("=" * 50)
    
    # Get Mastodon instance and token
    print("\n📋 Mastodon Setup Required:")
    print("1. Choose a Mastodon instance (or use mastodon.social)")
    print("2. Create an account")
    print("3. Go to Preferences > Development > New Application")
    print("4. Create app with 'write' scope")
    print("5. Copy the access token")
    
    instance_url = input("\nEnter Mastodon instance URL (e.g., https://mastodon.social): ").strip()
    if not instance_url:
        instance_url = "https://mastodon.social"
    
    access_token = input("Enter your access token: ").strip()
    if not access_token:
        print("❌ Access token required for testing")
        return
    
    # Sample business data
    business_data = {
        'business_insights': {
            'performance_trend': 'growing',
            'urgency_level': 'low',
            'key_metrics': {
                'avg_daily_sales': 300,
                'total_sales': 5000
            }
        }
    }
    
    agent = MastodonAutonomousAgent(test_logger)
    
    print(f"\n🚀 Testing autonomous posting to {instance_url}")
    print("=" * 50)
    
    result = agent.run_autonomous_workflow(
        "Create social media posts for my bakery",
        business_data,
        instance_url,
        access_token,
        business_type='bakery'
    )
    
    print("\n🐘 MASTODON AUTONOMOUS WORKFLOW RESULTS:")
    print("=" * 50)
    print(f"Instance: {result.get('instance', 'unknown')}")
    print(f"Total Posts: {result.get('total_posts', 0)}")
    print(f"Successful: {len(result.get('successful_posts', []))}")
    print(f"Failed: {len(result.get('failed_posts', []))}")
    
    if result.get('posted_content'):
        print("\n📝 POSTED CONTENT:")
        for i, content in enumerate(result['posted_content'], 1):
            print(f"\nPost {i}:")
            print(f"{content}")
            print("-" * 40)
    
    print("\n🎉 Mastodon autonomous posting completed!")
    print("Check your Mastodon account to see the posts!")

if __name__ == "__main__":
    test_mastodon_agent()
