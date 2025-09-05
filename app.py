# This is our "Backend Server" - the kitchen of our application.
# It uses the Flask framework to listen for web requests.

from flask import Flask, request, jsonify
from flask_cors import CORS
import pandas as pd
import io

# We import the agent blueprint we created earlier.
from marketing_agent import MarketingAgent

# --- 1. SETUP THE SERVER ---
# Create an instance of the Flask application
app = Flask(__name__)
# Enable CORS to allow our frontend to communicate with this backend
CORS(app)


# --- 2. DEFINE THE API ENDPOINT ---
# This is the "waiter". It defines a URL that our frontend can talk to.
# The route is '/generate-strategy' and it only accepts POST requests (sending data).
@app.route('/generate-strategy', methods=['POST'])
def generate_strategy():
    """
    This function is triggered when the frontend sends a request.
    It runs the agent and returns the results as JSON.
    """
    print("Received a request to generate a strategy...")

    # --- 3. GET DATA FROM THE REQUEST ---
    # Check if the 'goal' text was provided in the request
    if 'goal' not in request.form:
        return jsonify({'error': 'No goal was provided.'}), 400
        
    # Check if the 'data_file' was uploaded
    if 'data_file' not in request.files:
        return jsonify({'error': 'No data file was provided.'}), 400

    goal = request.form['goal']
    data_file = request.files['data_file']

    # Read the uploaded CSV file into a pandas DataFrame
    try:
        # We use io.StringIO to treat the uploaded file's content as a text file
        string_data = data_file.stream.read().decode("UTF8")
        data_df = pd.read_csv(io.StringIO(string_data))
    except Exception as e:
        return jsonify({'error': f'Could not process the data file: {e}'}), 400

    # --- 4. RUN THE AGENT ---
    # Now we use our agent, just like we did in the test script!
    try:
        agent = MarketingAgent()
        
        # Observe -> Decide -> Act
        agent.observe(goal, data_df)
        plan = agent.decide()
        agent.act(plan)

        # --- 5. SEND BACK THE RESULTS ---
        # We package the agent's findings into a dictionary.
        results = {
            'generated_plan': plan,
            'analysis_result': agent.knowledge_base.get('market_analysis_result', 'No analysis performed.'),
            'message': 'Strategy generated successfully!'
        }
        print(f"Strategy generated: {results}")
        # jsonify turns our dictionary into a JSON response for the frontend.
        return jsonify(results)

    except Exception as e:
        print(f"An error occurred: {e}")
        return jsonify({'error': f'An error occurred while running the agent: {e}'}), 500


# --- 6. RUN THE SERVER ---
# This makes the server start listening for requests when you run "python app.py"
if __name__ == '__main__':
    # debug=True means the server will automatically reload if you change the code.
    app.run(debug=True)
