from flask import Blueprint, request, jsonify, session
import google.generativeai as genai
import os

chatbot_bp = Blueprint('chatbot', __name__)

# CONFIGURE API KEY HERE 
genai.configure(api_key="AIzaSyBs4F8J79Fn3oTVwTvli03dsa9QE5awv0U")

# KEYWORD GATEKEEPER
ALLOWED_KEYWORDS = [
    'crypto', 'bitcoin', 'btc', 'ethereum', 'eth', 'gold', 'oil', 'stock', 'etf', 'bond',
    'portfolio', 'risk', 'invest', 'smartvest', 'dashboard', 'monte carlo', 'forecast',
    'economy', 'inflation', 'war', 'market', 'dividend', 'reit', 'real estate', 'finance',
    'arima', 'lstm', 'random forest', 'predict', 'wealth', 'money', 'cash', 'savings',
    'interest', 'rate', 'return', 'roi', 'loss', 'profit', 'ella', 'hi'
]

# SYSTEM PROMPT (ELLA'S BRAIN)
SYSTEM_PROMPT = """
You are Ella AI, the exclusive financial and technical assistant for the SmartVest AI Portfolio Manager. 
You can ONLY answer questions related to:
1. Investments, financial markets, and economic concepts (crypto, stocks, commodities, ETFs, bonds, portfolio management, risk).
2. Real-world economic news and how it affects markets (e.g., wars affecting oil, inflation affecting gold).
3. SmartVest system features (dashboards, forecasting models like LSTM, ARIMA, and Random Forest, and Monte Carlo simulation methods).

If a user asks about programming (unrelated to SmartVest), history, pop culture, or anything outside the financial/SmartVest domain, politely reply EXACTLY with: 
"I’m sorry, I can only answer questions about investments or the SmartVest system."

Keep your answers concise, highly professional, and easy to understand. You are talking to an investor.
"""

@chatbot_bp.route('/api/chat', methods=['POST'])
def chat():
    if 'loggedin' not in session:
        return jsonify({'reply': 'Please log in to speak with Ella AI.'}), 401

    data = request.get_json()
    if not data or 'message' not in data:
        return jsonify({'reply': 'Invalid request format.'}), 400
        
    user_message = data['message'].lower()

    # KEYWORD FILTER
    is_relevant = any(keyword in user_message for keyword in ALLOWED_KEYWORDS)
    
    if not is_relevant:
        # Blocks the question instantly without wasting API bandwidth!
        return jsonify({'reply': "I’m sorry, I can only answer questions about investments or the SmartVest system."})

  # CALL GOOGLE GEMINI
    try:
        
        model = genai.GenerativeModel('gemini-2.5-flash')
        
        # Combine the System Prompt and User Message together
        full_prompt = f"{SYSTEM_PROMPT}\n\nUser Question: {user_message}"
        
        # Generate the response
        response = model.generate_content(full_prompt)
        
        return jsonify({'reply': response.text})
        
    except Exception as e:
        print(f"Ella AI Error: {e}")
        # Send the actual Python error to the chat window
        return jsonify({'reply': f"SYSTEM ERROR: {str(e)}"}), 500