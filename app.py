import os
import requests
from flask import Flask, request, jsonify
from flask_cors import CORS
# --- ACTION REQUIRED: Get credentials from Environment Variables ---
IBM_API_KEY = os.environ.get('IBM_API_KEY')
# This is the long URL from your watsonx.ai deployment page
DEPLOYMENT_URL = os.environ.get('DEPLOYMENT_URL')

app = Flask(__name__)
CORS(app)

# Function to get a temporary IAM access token from your API Key
def get_iam_token():
    url = "https://iam.cloud.ibm.com/identity/token"
    headers = { "Content-Type": "application/x-www-form-urlencoded" }
    data = f"apikey={IBM_API_KEY}&grant_type=urn:ibm:params:oauth:grant-type:apikey"
    try:
        response = requests.post(url, headers=headers, data=data)
        response.raise_for_status()
        return response.json()["access_token"]
    except Exception as e:
        print(f"❌ ERROR: Failed to get IAM token: {e}")
        return None

@app.route('/forecast', methods=['POST'])
def get_financial_forecast():
    token = get_iam_token()
    if not token:
        return jsonify({'error': 'Could not authenticate with IBM Cloud.'}), 500

    data = request.json
    balance = data.get('balance', 0)
    income = data.get('income', 0)
    payments = data.get('payments', [])

    # --- CORRECTED LOGIC ---
    # Calculate the total of all selected expenses from the frontend
    total_expenses = sum(p.get('amount', 0) for p in payments)
    # ---

    # Set up the payload in the 7-column format your ARIMA model expects.
    # We now use the calculated total_expenses for the 'other_payment' field.
    payload = {
        "input_data": [{
            "fields": ["current_balance", "next_income", "rent_payment", "emi_payment", "credit_card_payment", "internet_payment", "other_payment"],
            "values": [[
                float(balance),
                float(income),
                0.0, # Set specific categories to 0
                0.0,
                0.0,
                0.0,
                float(total_expenses) # Use the accurate total here
            ]]
        }]
    }
    
    headers = {
        'Accept': 'application/json',
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {token}'
    }

    try:
        print(f"🚀 Sending corrected data to the deployment URL...")
        response = requests.post(DEPLOYMENT_URL, headers=headers, json=payload)
        response.raise_for_status()
        
        prediction_result = response.json()
        predicted_balance = prediction_result['predictions'][0]['values'][0][0][0]
        
        # Format the numerical prediction into a human-readable response
        formatted_advice = f"Based on your inputs, the AI model predicts your balance will be around ₹{predicted_balance:,.2f} after 30 days.\n\n"

        if predicted_balance < 0:
            formatted_advice += f"Alert! This indicates a potential shortfall of ₹{-predicted_balance:,.2f}. Consider moving this amount from savings or reducing your expenses of ₹{total_expenses:,.2f}."
        elif predicted_balance < (income * 0.1):
            formatted_advice += "Caution! Your projected buffer is low. It's a good idea to monitor your spending closely."
        else:
            formatted_advice += "Your financial trajectory looks stable. You are on track to cover your upcoming payments."

        print("✅ Success! Formatted prediction and sending to frontend.")
        return jsonify({'advice': formatted_advice})
        
    except Exception as e:
        print(f"❌ ERROR calling deployment URL: {e}")
        try:
            print(f"Server response: {response.text}")
        except NameError:
            pass
        return jsonify({'error': 'Failed to get a prediction from the AI model.'}), 500

if __name__ == '__main__':
    app.run(port=5000, debug=True)

