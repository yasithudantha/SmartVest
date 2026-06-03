from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
import joblib
import pandas as pd
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
from extensions import mysql  

# Define the Blueprint
stocks_bp = Blueprint('stocks', __name__)

@stocks_bp.route('/stocks', methods=['GET', 'POST'])
def stocks():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))

    user_id = session['id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # CREATE SIMULATION
    if request.method == 'POST':
        amount = float(request.form['amount'])
        period = request.form['period']
        cursor.execute('INSERT INTO stock_simulations (user_id, investment_amount, period) VALUES (%s, %s, %s)', (user_id, amount, period))
        mysql.connection.commit()
        flash('Future simulation generated!', 'success')
        return redirect(url_for('stocks.stocks'))

    # GET LIVE DATA & AI TREND
    history = pd.DataFrame()
    try:
        ticker = yf.Ticker("^GSPC")
        history = ticker.history(period="1y")
    except Exception as e:
        print(f"Error fetching S&P 500 history: {e}")

    # Fallback values if yfinance fails or returns empty data
    volatility = 0.015
    last_real_price = 4500.0
    dates = []
    prices = []
    price = last_real_price
    
    if not history.empty:
        daily_returns = history['Close'].pct_change().dropna()
        volatility = daily_returns.std() if not daily_returns.empty else 0.015
        last_real_price = history['Close'].iloc[-1]
        dates = history.index.strftime('%Y-%m-%d').tolist()
        prices = history['Close'].tolist()
        price = round(last_real_price, 2)

    # AI Trend Prediction
    trend = "Neutral"
    drift = 0.0002 
    ai_verdict = "HOLD"
    ai_reason = "Market is undecided."

    try:
        if not history.empty and len(history) > 200:
            sma_50 = history['Close'].rolling(window=50).mean().iloc[-1]
            sma_200 = history['Close'].rolling(window=200).mean().iloc[-1]
            
            delta = history['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            current_rsi = (100 - (100 / (1 + rs))).iloc[-1]
            
            current_return = history['Close'].pct_change().iloc[-1]
            live_input = [[sma_50, sma_200, current_rsi, current_return]]
        else:
            live_input = [[200, 200, 50, 0.01]]

        market_model = joblib.load('ai_engine/market_model.pkl')
        input_data = pd.DataFrame(live_input, columns=['SMA_50', 'SMA_200', 'RSI', 'Return'])
        prediction = market_model.predict(input_data)
        
        if prediction[0] == 1:
            trend = "BULLISH (UP) 📈"
            drift = 0.0006  
            if volatility < 0.015: 
                ai_verdict = " ✔️ STRONGLY RECOMMENDED"
                ai_reason = "The market is trending UP with low volatility. This is the perfect time to invest for steady growth."
            else: 
                ai_verdict = "⚠️ CAUTIOUS BUY"
                ai_reason = "The trend is UP, but volatility is high. Invest, but expect some bumpy days."
        else:
            trend = "BEARISH (DOWN) 📉"
            drift = -0.0002 
            if volatility > 0.02: 
                ai_verdict = "⛔ DO NOT INVEST"
                ai_reason = "The market is crashing (Down Trend + High Risk). Keep your cash safe until the storm passes."
            else:
                ai_verdict = "⚠️ WAIT & WATCH"
                ai_reason = "The market is slowly declining. Better to wait for a cheaper entry price."
            
    except Exception as e:
        print(f"AI Model error: {e}")

    # GENERATE FUTURE PREDICTIONS
    cursor.execute('SELECT * FROM stock_simulations WHERE user_id = %s ORDER BY created_at DESC', (user_id,))
    simulations_data = cursor.fetchall()
    
    results = []
    sim_dates = []
    sim_values = []
    
    for i, sim in enumerate(simulations_data):
        days_to_predict = 30
        if sim['period'] == '6mo': days_to_predict = 180
        elif sim['period'] == '1y': days_to_predict = 365
        elif sim['period'] == '5y': days_to_predict = 1825
        
        future_values = [float(sim['investment_amount'])]
        future_dates_list = []
        current_date = datetime.now()
        
        for day in range(days_to_predict):
            shock = np.random.normal(0, volatility)
            next_val = future_values[-1] * (1 + drift + shock)
            future_values.append(next_val)
            next_date = current_date + timedelta(days=day)
            future_dates_list.append(next_date.strftime('%Y-%m-%d'))
        
        future_values.pop(0)
        final_value = future_values[-1]
        profit_loss = final_value - float(sim['investment_amount'])
        roi = (profit_loss / float(sim['investment_amount'])) * 100
        
        advice = ""
        if roi > 0:
            advice = f"📈 AI FORECAST: Based on the {trend} trend, we predict growth."
        else:
            advice = f"⚠️ AI WARNING: The {trend} trend suggests a potential dip."

        results.append({
            'id': sim['sim_id'],
            'amount': sim['investment_amount'],
            'period': sim['period'],
            'value': round(final_value, 2),
            'profit': round(profit_loss, 2),
            'roi': round(roi, 2),
            'advice': advice
        })

        if i == 0:
            sim_dates = future_dates_list
            sim_values = [round(v, 2) for v in future_values]

    return render_template('stocks.html', 
                           price=price, dates=dates, prices=prices, trend=trend,
                           simulations=results, sim_dates=sim_dates, sim_values=sim_values,
                           ai_verdict=ai_verdict, ai_reason=ai_reason)

@stocks_bp.route('/update_stock/<int:id>', methods=['POST'])
def update_stock(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    amount = request.form['amount']
    period = request.form['period']
    cursor = mysql.connection.cursor()
    cursor.execute('UPDATE stock_simulations SET investment_amount=%s, period=%s WHERE sim_id=%s', (amount, period, id))
    mysql.connection.commit()
    flash('Forecast updated!', 'info')
    return redirect(url_for('stocks.stocks'))

@stocks_bp.route('/delete_stock/<int:id>', methods=['POST'])
def delete_stock(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM stock_simulations WHERE sim_id=%s', (id,))
    mysql.connection.commit()
    flash('Forecast deleted.', 'warning')
    return redirect(url_for('stocks.stocks'))