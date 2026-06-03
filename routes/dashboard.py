from flask import Blueprint, render_template, session, redirect, url_for
import MySQLdb.cursors
import joblib
import pandas as pd
import numpy as np
import yfinance as yf
import warnings
from extensions import mysql  # Connects to the database setup in extensions.py
from utils import get_live_price  # Connects to the price fetcher in utils.py

warnings.filterwarnings("ignore")

# GLOBAL ENSEMBLE AI LOADING
market_model = None
btc_lstm = None
btc_scaler = None
gold_arima = None
oil_arima = None
re_arima = None

try:
    market_model = joblib.load('ai_engine/market_model.pkl')
    print("SUCCESS: Stock Market AI loaded.")
except: pass

try:
    from tensorflow.keras.models import load_model
    btc_lstm = load_model('ai_engine/btc_lstm.h5')
    btc_scaler = joblib.load('ai_engine/btc_scaler.pkl')
    print("SUCCESS: Crypto LSTM AI loaded.")
except: pass

try:
    from statsmodels.tsa.arima.model import ARIMAResults
    gold_arima = ARIMAResults.load('ai_engine/gold_arima.pkl')
    oil_arima = ARIMAResults.load('ai_engine/oil_arima.pkl')
    re_arima = ARIMAResults.load('ai_engine/realestate_arima.pkl')
    print("SUCCESS: Safe Haven ARIMA AI loaded.")
except: pass


# Create the Blueprint
dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/')
def home():
    if 'loggedin' in session:
        return redirect(url_for('dashboard.dashboard'))
    return render_template('landing.html')

# ENSEMBLE AI ENGINE: 7-FACTOR LOGIC
def get_investment_recommendation(risk_profile, market_trend, crypto_trend, btc_volatility, savings, expenses, gold_trend, oil_trend, re_trend):
    """
    Expert System that evaluates inferences from 3 separate Machine Learning models:
    1. Risk Profile | 2. Stock Random Forest | 3. Crypto LSTM | 4. Gold ARIMA | 5. Oil ARIMA | 6. Real Estate ARIMA | 7. Cash Flow
    """
    rec_text = ""
    allocation = {}
    
    # THE LIQUIDITY CHECK
    emergency_threshold = expenses * 6
    if savings < emergency_threshold:
        shortfall = emergency_threshold - savings
        rec_text = f"🛑 SAFETY FIRST: You need ${shortfall:.0f} more in your Emergency Fund. Do not invest yet. Focus on building your cash reserves."
        return rec_text, {'Stocks': 0, 'Crypto': 0, 'Gold/Oil/RE': 0, 'Cash': 100}

    # INFLATION CHECK (ARIMA AI)
    inflation_fear = False
    if gold_trend == "Up" and oil_trend == "Up":
        inflation_fear = True

    # LOGIC TRACES BASED ON PROFILE
    # CASE 1: CONSERVATIVE USER
    if risk_profile == "Conservative":
        if inflation_fear:
            rec_text = "🛡️ AI INFLATION SHIELD: ARIMA models forecast rising Oil & Gold. Shifting heavily to Commodities to protect your purchasing power."
            allocation = {'Stocks': 10, 'Crypto': 0, 'Gold/Oil/RE': 70, 'Cash': 20}
        elif "Bearish" in market_trend:
            rec_text = "⚠️ AI DEFENSIVE MODE: Random Forest predicts a market drop. Keep funds in Real Estate (REITs) and Cash."
            allocation = {'Stocks': 10, 'Crypto': 0, 'Gold/Oil/RE': 50, 'Cash': 40}
        else:
            rec_text = "✅ CAUTIOUS GROWTH: Market AI is stable. Focus on dividend stocks and Real Estate."
            allocation = {'Stocks': 30, 'Crypto': 0, 'Gold/Oil/RE': 50, 'Cash': 20}

    # CASE 2: MODERATE USER
    elif risk_profile == "Moderate":
        if inflation_fear:
            rec_text = "⚠️ AI INFLATION HEDGE: Stocks might struggle due to energy costs. Allocating more to Gold & Real Estate based on ARIMA."
            allocation = {'Stocks': 40, 'Crypto': 5, 'Gold/Oil/RE': 40, 'Cash': 15}
        elif re_trend == "Down":
            rec_text = "📉 HOUSING DIP: Real Estate ARIMA forecasts a dip. Good opportunity to buy REITs cheap, but keep Stock exposure high."
            allocation = {'Stocks': 55, 'Crypto': 10, 'Gold/Oil/RE': 35, 'Cash': 0}
        elif "Bullish" in market_trend and crypto_trend == "Bullish":
            rec_text = "🚀 AI BALANCED GROWTH: Both Stock and Crypto AI models predict growth. Standard balanced portfolio."
            allocation = {'Stocks': 50, 'Crypto': 15, 'Gold/Oil/RE': 25, 'Cash': 10}
        else:
            rec_text = "⚖️ HOLD STEADY: Mixed AI signals detected. Keeping a diverse spread of assets."
            allocation = {'Stocks': 40, 'Crypto': 10, 'Gold/Oil/RE': 40, 'Cash': 10}

    # CASE 3: AGGRESSIVE USER
    elif risk_profile == "Aggressive":
        if "High Risk" in btc_volatility and crypto_trend == "Bearish":
            rec_text = "⚠️ CRYPTO DANGER: LSTM predicts a Crypto drop with high variance. Shifting capital into Tech Stocks and Commodities."
            allocation = {'Stocks': 60, 'Crypto': 0, 'Gold/Oil/RE': 40, 'Cash': 0}
        elif inflation_fear:
            rec_text = "🔥 COMMODITY SUPERCYCLE: ARIMA predicts Oil & Gold booming. Ride the trend alongside your stocks!"
            allocation = {'Stocks': 50, 'Crypto': 20, 'Gold/Oil/RE': 30, 'Cash': 0}
        elif "Bullish" in market_trend and crypto_trend == "Bullish":
            rec_text = "🔥 AI MAX ATTACK: All neural networks predict upward momentum! Overweighting Stocks and Crypto."
            allocation = {'Stocks': 50, 'Crypto': 40, 'Gold/Oil/RE': 10, 'Cash': 0}
        else:
            rec_text = "🎯 OPPORTUNITY HUNTER: Market is weak, but volatility allows for profit. Trade carefully."
            allocation = {'Stocks': 40, 'Crypto': 30, 'Gold/Oil/RE': 20, 'Cash': 10}
            
    # Fallback
    if not rec_text:
        rec_text = "AI Analysis Inconclusive. Maintaining a strictly balanced portfolio."
        allocation = {'Stocks': 30, 'Crypto': 10, 'Gold/Oil/RE': 30, 'Cash': 30}
        
    return rec_text, allocation

@dashboard_bp.route('/dashboard')
def dashboard():
    if 'loggedin' in session:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        user_id = session['id']
        
        # 1. Financials (Cash Flow)
        cursor.execute('SELECT * FROM financial_health WHERE user_id = %s ORDER BY created_at DESC LIMIT 1', (user_id,))
        fin_data = cursor.fetchone()
        
        if fin_data:
            surplus = fin_data['monthly_income'] - fin_data['monthly_expenses']
            savings = float(fin_data['current_savings'])
            expenses = float(fin_data['monthly_expenses'])
        else:
            surplus = 0; savings = 0.0; expenses = 1000.0
        
        # 2. Goals & Risk (User Data)
        cursor.execute('SELECT COUNT(*) as count FROM investment_goals WHERE user_id = %s', (user_id,))
        goal_count = cursor.fetchone()['count']
        cursor.execute('SELECT risk_label FROM risk_assessment WHERE user_id = %s', (user_id,))
        risk_data = cursor.fetchone()
        risk_label = risk_data['risk_label'] if risk_data else "Moderate"

        # 3. Market Data (Stock Trend - Random Forest Model)
        spy_price = get_live_price('^GSPC') 
        trend = "Neutral"
        try:
            hist = yf.Ticker("^GSPC").history(period="1y")
            if hist is not None and not hist.empty and len(hist) > 200:
                sma_50 = hist['Close'].rolling(window=50).mean().iloc[-1]
                sma_200 = hist['Close'].rolling(window=200).mean().iloc[-1]
                delta = hist['Close'].diff()
                gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
                loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
                rs = gain / loss
                current_rsi = (100 - (100 / (1 + rs))).iloc[-1]
                current_return = hist['Close'].pct_change().iloc[-1]
                
                if market_model:
                    input_data = pd.DataFrame([[sma_50, sma_200, current_rsi, current_return]], columns=['SMA_50', 'SMA_200', 'RSI', 'Return'])
                    prediction = market_model.predict(input_data)
                    trend = "Bullish" if prediction[0] == 1 else "Bearish"
        except Exception as e: 
            print(f"Error in Dashboard Stocks: {e}")

        # 4. Crypto Data (LSTM Inference & Volatility)
        btc_volatility = "Stable"
        crypto_trend = "Neutral"
        try:
            hist = yf.Ticker("BTC-USD").history(period="60d")
            if hist is not None and not hist.empty and len(hist) >= 60:
                vol = hist['Close'].pct_change().std() * 100
                if vol > 2.0: btc_volatility = "High Risk"
                
                if btc_lstm and btc_scaler:
                    last_60 = hist['Close'].values[-60:].reshape(-1, 1)
                    scaled_60 = btc_scaler.transform(last_60)
                    pred_scaled = btc_lstm.predict(scaled_60.reshape(1, 60, 1), verbose=0)
                    pred_price = btc_scaler.inverse_transform(pred_scaled)[0][0]
                    crypto_trend = "Bullish" if pred_price > hist['Close'].iloc[-1] else "Bearish"
        except Exception as e: 
            print(f"Error in Dashboard Crypto: {e}")

        # 5. Commodities Data (ARIMA Inference)
        gold_trend = "Flat"; oil_trend = "Flat"; re_trend = "Flat"
        try:
            if gold_arima:
                g_pred = gold_arima.forecast(steps=30)
                gold_trend = "Up" if g_pred.iloc[-1] > g_pred.iloc[0] else "Down"
            else:
                g_dat = yf.Ticker("GC=F").history(period="5d")
                gold_trend = "Up" if g_dat['Close'].iloc[-1] > g_dat['Close'].iloc[-2] else "Down"
                
            if oil_arima:
                o_pred = oil_arima.forecast(steps=30)
                oil_trend = "Up" if o_pred.iloc[-1] > o_pred.iloc[0] else "Down"
            else:
                o_dat = yf.Ticker("CL=F").history(period="5d")
                oil_trend = "Up" if o_dat['Close'].iloc[-1] > o_dat['Close'].iloc[-2] else "Down"
                
            if re_arima:
                r_pred = re_arima.forecast(steps=30)
                re_trend = "Up" if r_pred.iloc[-1] > r_pred.iloc[0] else "Down"
            else:
                r_dat = yf.Ticker("VNQ").history(period="5d")
                re_trend = "Up" if r_dat['Close'].iloc[-1] > r_dat['Close'].iloc[-2] else "Down"
        except Exception as e:
            print(f"Error fetching ARIMA trends: {e}")

        # 6. RUN UPGRADED MASTER ENSEMBLE ENGINE
        recommendation, allocation = get_investment_recommendation(
            risk_label, trend, crypto_trend, btc_volatility, savings, expenses, 
            gold_trend, oil_trend, re_trend 
        )

        return render_template('dashboard.html', 
                               surplus=surplus, 
                               goal_count=goal_count, 
                               risk_label=risk_label, 
                               trend=trend, 
                               spy_price=spy_price, 
                               btc_volatility=btc_volatility,
                               gold_trend=gold_trend,
                               oil_trend=oil_trend,
                               re_trend=re_trend,
                               recommendation=recommendation, 
                               allocation=allocation) 
        
    return redirect(url_for('auth.login')) 

@dashboard_bp.route('/how-it-works')
def how_it_works():
    # This tells Flask to load your new page!
    return render_template('how_it_works.html')