# This is the complete, consolidated code for our agent's brain.
# It defines the agent's structure, skills, and decision-making process.

import pandas as pd

class MarketingAgent:
    """
    The blueprint for our autonomous marketing agent.
    It follows an Observe -> Decide -> Act cycle.
    """
    def __init__(self, name="Marketing Maverick"):
        """Initializes the agent's properties."""
        self.name = name
        self.current_goal = None
        self.knowledge_base = {}
        self.skills = ['analyze_market', 'segment_customers', 'create_content_strategy', 'track_performance']
        print(f"Agent '{self.name}' has been initialized.")

    def observe(self, goal, data):
        """
        The agent perceives its environment by taking in a goal and data.
        This is the "Observation" phase.
        
        Args:
            goal (str): The business objective (e.g., "Increase sales").
            data (pd.DataFrame): The data related to the goal (e.g., sales report).
        """
        print("\n--- Phase: OBSERVE ---")
        self.current_goal = goal
        # The agent stores a summary of the data in its "memory".
        self.knowledge_base['initial_data_summary'] = data.describe().to_dict()
        self.knowledge_base['raw_data'] = data # Store the raw data for analysis
        print(f"Received Goal: '{self.current_goal}'")
        print("Data has been observed and summarized.")

    def decide(self):
        """
        The agent analyzes its goal using a keyword-based scoring system to decide on a plan.
        This is the "Decision" phase.

        Returns:
            list: A prioritized list of skill names to execute.
        """
        print("\n--- Phase: DECIDE ---")
        if not self.current_goal:
            print("Decision: No goal observed. Cannot make a plan.")
            return []

        # Define keywords that trigger each skill. This is much more scalable.
        skill_keywords = {
            'analyze_market': ['sales', 'dropped', 'trend', 'performance', 'data', 'analyze', 'down', 'increase', 'decrease', 'report'],
            'segment_customers': ['customer', 'segment', 'target', 'audience', 'demographics', 'new product', 'launch', 'client'],
            'create_content_strategy': ['strategy', 'plan', 'campaign', 'content', 'recover', 'promotion', 'ad', 'marketing', 'idea'],
            'track_performance': ['track', 'measure', 'kpi', 'performance', 'roi', 'monitor']
        }

        goal_lower = self.current_goal.lower()
        scores = {skill: 0 for skill in self.skills}

        # Score each skill based on keyword matches in the goal
        for skill, keywords in skill_keywords.items():
            for keyword in keywords:
                if keyword in goal_lower:
                    scores[skill] += 1
        
        # Filter out skills with a score of 0
        relevant_skills = {skill: score for skill, score in scores.items() if score > 0}
        
        # If no keywords matched, default to a basic analysis
        if not relevant_skills:
             print("Decision: No specific keywords matched. Defaulting to a general analysis.")
             return ['analyze_market']

        # Sort the skills by score in descending order to create a prioritized plan
        # This makes the plan dynamic based on the user's input.
        prioritized_plan = sorted(relevant_skills.keys(), key=lambda skill: relevant_skills[skill], reverse=True)
        
        print(f"Decision: Scored skills based on goal: {scores}")
        print(f"Decision: Formulated prioritized plan -> {prioritized_plan}")
        
        return prioritized_plan


    def act(self, plan):
        """
        The agent executes the plan (list of tasks) decided in the previous phase.
        This is the "Action" phase.

        Args:
            plan (list): The list of skill names to be executed.
        """
        print("\n--- Phase: ACT ---")
        print(f"Executing plan: {plan}")
        for task in plan:
            if hasattr(self, task) and callable(getattr(self, task)):
                # Get the method from the string name and call it
                skill_method = getattr(self, task)
                skill_method()
            else:
                print(f"  - [Error] Skill '{task}' not found or is not a callable method.")
        print("--- Action Phase Complete ---")
    
    # --- AGENT SKILLS ---
    # These are placeholder methods for now. We will build out their logic later.
    
    def analyze_market(self):
        """Placeholder for the market analysis skill."""
        print("  - Executing skill: analyze_market")
        print("    -> Analyzing sales data, identifying trends...")
        # In the future, this will contain real data analysis logic.
        self.knowledge_base['market_analysis_result'] = "Sales show a 5% decline over the last 2 months, with the sharpest drop in the 'evening' time slot."
        print("    -> Analysis complete. Result stored in knowledge base.")
        
    def segment_customers(self):
        """Placeholder for the customer segmentation skill."""
        print("  - Executing skill: segment_customers")
        print("    -> Identifying customer segments based on purchasing behavior...")
        self.knowledge_base['customer_segment_result'] = "Identified two key segments: 'Weekend Regulars' and 'Weekday Lunch Crowd'."
        print("    -> Segmentation complete.")
        
    def create_content_strategy(self):
        """Placeholder for the content creation skill."""
        print("  - Executing skill: create_content_strategy")
        print("    -> Devising a content strategy to address the business goal...")
        self.knowledge_base['content_strategy_result'] = "Recommendation: Launch a 'Happy Hour' promotion targeting the evening decline."
        print("    -> Strategy created.")

    def track_performance(self):
        """Placeholder for the performance tracking skill."""
        print("  - Executing skill: track_performance")
        print("    -> Setting up metrics to track campaign performance...")
        self.knowledge_base['performance_tracking_setup'] = "KPIs to track: Evening sales volume, coupon redemption rate."
        print("    -> Tracking setup complete.")


# This block is for testing the agent directly, it won't run when imported by app.py
if __name__ == "__main__":
    # Create a sample data
    sample_data = {
        'date': pd.to_datetime(['2023-10-01', '2023-10-02', '2023-10-03']),
        'sales': [100, 95, 92]
    }
    sales_df = pd.DataFrame(sample_data)
    
    # Define a complex business goal
    business_goal = "My sales dropped and I need a marketing plan to recover my customer base."

    # --- FULL AGENT CYCLE DEMO ---
    # 1. Initialize the agent
    agent = MarketingAgent()
    
    # 2. Agent observes the situation
    agent.observe(business_goal, sales_df)

    # 3. Agent decides on a plan
    plan = agent.decide()
    
    # 4. Agent executes the plan
    agent.act(plan)
    
    # 5. Review the agent's knowledge base (memory) after acting
    print("\n--- Agent's Final Knowledge Base ---")
    import json
    print(json.dumps(agent.knowledge_base, indent=2, default=str))

