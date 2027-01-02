import sys, os
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from agents.action_agent import ActionAgent


def main():
    print("=== ActionAgent Test Harness ===")
    print("Choose a platform to test:")
    print("1. LinkedIn (manual flow)")
    print("2. Mastodon (API flow)")
    choice = input("Enter choice [1/2]: ").strip()

    if choice == "1":
        platform = "linkedin"
    elif choice == "2":
        platform = "mastodon"
    else:
        print("Invalid choice, defaulting to LinkedIn")
        platform = "linkedin"

    # Fake config for Mastodon testing
    mastodon_instance = "https://mastodon.social"
    mastodon_token = "FAKE_TOKEN_FOR_TEST"

    # Create the agent
    agent = ActionAgent(
        manager_log_func=print,
        platform=platform,
        mastodon_instance=mastodon_instance,
        mastodon_token=mastodon_token
    )

    # Fake business data
    params = {
        "action_request": "Create a social media post about our new bakery launch",
        "business_data": {
            "analysis_summary": "Total Sales: $5000\nAverage Daily Sales: $300",
            "segment_data": {"Top 5 Customers by Spend": {"Alice": 500, "Bob": 400}}
        }
    }

    # Run the action
    result = agent.run("publish", params, memory=None)

    print("\n=== Final Result ===")
    print(result)


if __name__ == "__main__":
    main()
