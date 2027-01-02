# demo/run_demo_executor.py
import time
import pandas as pd
import sys, os
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from agents.manager_agent import ManagerAgent
from memory.memory_store import read_short, write_short

def ask_supervisor(run_id: str, step_id: str):
    """
    Ask user interactively for approval before continuing.
    """
    print(f"\n⚠️  Step {step_id} requires approval to continue.")
    while True:
        decision = input("Approve this step? (y/n): ").strip().lower()
        if decision in ("y", "yes"):
            write_short(f"{run_id}.{step_id}.approval", "approve")
            print(f"[Supervisor] Approved {step_id} ✅")
            break
        elif decision in ("n", "no"):
            write_short(f"{run_id}.{step_id}.approval", "reject")
            print(f"[Supervisor] Rejected {step_id} ❌")
            break
        else:
            print("Please type 'y' or 'n'.")


def main():
    # Create fake input data
    df = pd.DataFrame({
        "date": ["2025-09-20", "2025-09-21", "2025-09-22"],
        "sales": [100, 200, 150]
    })
    df["date"] = pd.to_datetime(df["date"])

    # Initialize manager
    manager = ManagerAgent()

    # Start workflow
    goal = "Launch a new product campaign without Mastodon"
    print(f"[Demo] Starting workflow: {goal}")
    results = manager.run_workflow(goal, df)

    run_id = results.get("run_id")
    print(f"[Demo] Workflow started with run_id={run_id}")

    # Poll step statuses until complete
    finished = False
    while not finished:
        statuses = read_short(f"{run_id}.step_statuses") or {}
        print(f"[Demo] Step statuses: {statuses}")

        # check for awaiting approval flags
        for step_id in statuses.keys():
            awaiting_key = f"{run_id}.{step_id}.awaiting_approval"
            if read_short(awaiting_key):
                ask_supervisor(run_id, step_id)

        if all(s in ("done", "failed", "aborted") for s in statuses.values()):
            finished = True

        time.sleep(2)

    # Fetch final execution summary
    summary = read_short(f"{run_id}.execution_summary")
    print("\n=== Final Execution Summary ===")
    print(summary)


if __name__ == "__main__":
    main()
