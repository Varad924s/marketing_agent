from brain.llm_brain import propose_plans
from agents.manager_agent import _default_propose_plans  # fallback plan function

def run_test():
    goal = "Create a LinkedIn post about our bakery"
    context = {}
    run_id = "test_run_123"

    plans_json = propose_plans(goal, context, run_id)

    # Explicitly fallback if no valid plan returned
    if not plans_json:
        print("LLM Brain failed to produce plans; using fallback.")
        plans_json = _default_propose_plans(goal, context, run_id)

    print("LLM planner returned steps:")
    for candidate in plans_json.get("candidates", []):
        for step in candidate.get("steps", []):
            print(f"Step ID: {step['step_id']}, Agent: {step['agent']}, Action: {step['action']}")

if __name__ == "__main__":
    run_test()
