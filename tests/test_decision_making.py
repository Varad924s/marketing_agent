import pandas as pd
from agents.manager_agent import ManagerAgent
from memory.memory_store import read_short

def test_manager_decision_making():
    manager = ManagerAgent()
    
    # Test different types of goals to see decision-making
    test_cases = [
        {
            "name": "Data Analysis Goal",
            "goal": "Analyze our sales data and create marketing strategy",
            "data": pd.DataFrame({
                'date': ['2025-01-01', '2025-01-02', '2025-01-03'],
                'customer': ['Customer A', 'Customer B', 'Customer A'],
                'sales': [100.0, 150.0, 200.0]
            })
        },
        {
            "name": "Research-Heavy Goal", 
            "goal": "Launch new coffee shop in Pune with Google Ads campaign",
            "data": None
        },
        {
            "name": "Simple Publishing Goal",
            "goal": "Create LinkedIn post about our bakery",
            "data": None
        }
    ]
    
    for i, test in enumerate(test_cases, 1):
        print(f"\n{'='*60}")
        print(f"TEST {i}: {test['name']}")
        print(f"Goal: {test['goal']}")
        print(f"Has Data: {test['data'] is not None}")
        print('='*60)
        
        # Reset agent log
        manager.agent_log = []
        
        # Run workflow
        result = manager.run_workflow(test['goal'], test['data'])
        
        # Show decision-making process
        run_id = result.get('run_id')
        
        print("\n🧠 LLM BRAIN DECISIONS:")
        plans = read_short(f"{run_id}.plans") if run_id else None
        if plans:
            print(f"Plan ID: {plans.get('plan_id')}")
            print(f"Number of candidates: {len(plans.get('candidates', []))}")
            print(f"Rationale: {plans.get('rationale', 'No rationale')}")
            
            chosen_plan = plans.get('candidates', [{}])[0]
            print(f"\n📋 CHOSEN PLAN STEPS:")
            for step in chosen_plan.get('steps', []):
                print(f"  Step {step.get('step_id')}: {step.get('agent')} -> {step.get('action')}")
                print(f"    Params: {step.get('params', {})}")
        
        print(f"\n🔄 EXECUTION RESULTS:")
        execution = result.get('execution_result', {})
        for step_result in execution.get('steps', []):
            status = step_result.get('status')
            step_id = step_result.get('step_id')
            agent = step_result.get('agent')
            print(f"  Step {step_id} ({agent}): {status}")
            if status == 'failed':
                print(f"    Error: {step_result.get('error')}")
        
        print(f"\n📝 AGENT LOG (Decision Trail):")
        for log_entry in manager.agent_log:
            print(f"  {log_entry}")
        
        print(f"\n📊 FINAL RESULT KEYS:")
        for key, value in result.items():
            if isinstance(value, str) and len(value) > 100:
                print(f"  {key}: {value[:100]}...")
            elif isinstance(value, dict):
                print(f"  {key}: {list(value.keys())}")
            else:
                print(f"  {key}: {value}")

if __name__ == "__main__":
    test_manager_decision_making()
