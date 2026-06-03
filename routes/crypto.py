from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
import joblib
from extensions import mysql
from utils import get_live_price 

# GLOBAL LSTM MODEL LOADING
btc_lstm_model = None
eth_lstm_model = None
btc_scaler = None
eth_scaler = None

try:
    from tensorflow.keras.models import load_model
    btc_lstm_model = load_model('ai_engine/btc_lstm.h5')
    eth_lstm_model = load_model('ai_engine/eth_lstm.h5')
    btc_scaler = joblib.load('ai_engine/btc_scaler.pkl')
    eth_scaler = joblib.load('ai_engine/eth_scaler.pkl')
    print("SUCCESS: Live Crypto LSTM Models loaded into memory.")
except Exception as e:
    print(f"NOTE: Crypto LSTM models not found. Using Statistical Drift fallback. ({e})")


crypto_bp = Blueprint('crypto', __name__)

@crypto_bp.route('/crypto', methods=['GET', 'POST'])
def crypto():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    user_id = session['id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    
    # Live Prices
    btc_now = get_live_price('BTC-USD')
    eth_now = get_live_price('ETH-USD')
    
    dates = []
    btc_prices = []
    eth_prices = []
    btc_volatility = "Low"
    
    try:
        btc_data = yf.Ticker("BTC-USD").history(period="1mo")
        eth_data = yf.Ticker("ETH-USD").history(period="1mo")
        dates = btc_data.index.strftime('%Y-%m-%d').tolist()
        btc_prices = btc_data['Close'].tolist()
        eth_prices = eth_data['Close'].tolist()
        
        btc_returns = btc_data['Close'].pct_change().dropna()
        vol_score = btc_returns.std() * 100 
        btc_volatility = "HIGH RISK ⚠️" if vol_score > 2.0 else "Stable ✅"
    except:
        pass 

    
    # FORECASTING LOGIC
    if request.method == 'POST':
        amount = float(request.form['amount'])
        period = request.form['period']
        currency = request.form['currency']
        
        cursor.execute('''
            INSERT INTO crypto_simulations (user_id, investment_amount, period, currency)
            VALUES (%s, %s, %s, %s)
        ''', (user_id, amount, period, currency))
        mysql.connection.commit()
        flash('Crypto forecast generated!', 'success')
        return redirect(url_for('crypto.crypto'))

    cursor.execute('SELECT * FROM crypto_simulations WHERE user_id = %s ORDER BY created_at DESC', (user_id,))
    simulations_data = cursor.fetchall()
    
    results = []
    
    btc_sim_dates, btc_sim_values, btc_sim_upper, btc_sim_lower, btc_lstm_values = [], [], [], [], []
    eth_sim_dates, eth_sim_values, eth_sim_upper, eth_sim_lower, eth_lstm_values = [], [], [], [], []
    
    found_btc = False
    found_eth = False
    
    def calculate_rsi(series, period=14):
        delta = series.diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=period).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=period).mean()
        rs = gain / loss
        return 100 - (100 / (1 + rs))

    for sim in simulations_data:
        ticker_symbol = "BTC-USD" if sim['currency'] == 'BTC' else "ETH-USD"
        sim_ticker = yf.Ticker(ticker_symbol)
        hist = sim_ticker.history(period="6mo")
        
        rsi_val = 50
        if len(hist) > 14:
            rsi_series = calculate_rsi(hist['Close'])
            rsi_val = rsi_series.iloc[-1]
            
        daily_vol = hist['Close'].pct_change().std()
        
        # LIVE LSTM INFERENCE WITH REALISTIC MATH SAFEGUARDS
        drift = hist['Close'].pct_change().mean() 
        lstm_active = False
        raw_lstm_return = 0  
        
        if len(hist) >= 60:
            try:
                last_60 = hist['Close'].values[-60:].reshape(-1, 1)
                pred_price = None
                
                if sim['currency'] == 'BTC' and btc_lstm_model and btc_scaler:
                    scaled_60 = btc_scaler.transform(last_60)
                    pred_scaled = btc_lstm_model.predict(scaled_60.reshape(1, 60, 1), verbose=0)
                    pred_price = btc_scaler.inverse_transform(pred_scaled)[0][0]
                    lstm_active = True
                    
                elif sim['currency'] == 'ETH' and eth_lstm_model and eth_scaler:
                    scaled_60 = eth_scaler.transform(last_60)
                    pred_scaled = eth_lstm_model.predict(scaled_60.reshape(1, 60, 1), verbose=0)
                    pred_price = eth_scaler.inverse_transform(pred_scaled)[0][0]
                    lstm_active = True
                
                if pred_price is not None:
                    raw_lstm_return = (pred_price - hist['Close'].iloc[-1]) / hist['Close'].iloc[-1]
                    
                    drift = drift + (raw_lstm_return / 30.0)
                    drift = np.clip(drift, -0.003, 0.003)

            except:
                pass 

        # AI Verdict Logic
        ai_signal = "HOLD"
        ai_reason = "Market is neutral."
        if rsi_val > 70:
            ai_signal = "⛔ SELL"
            ai_reason = f"RSI is {round(rsi_val)} (Overbought)."
        elif rsi_val < 30:
            ai_signal = "✅ BUY"
            ai_reason = f"RSI is {round(rsi_val)} (Oversold)."
        else:
            if daily_vol > 0.04:
                ai_signal = "⚠️ CAUTION"
                ai_reason = "Volatility is high."
            else:
                ai_signal = "HOLD"
                ai_reason = "Trend is stable."

        # VECTORIZED MONTE CARLO
        days = 30
        if sim['period'] == '6mo': days = 180
        elif sim['period'] == '1y': days = 365
        
        n_sims = 1000
        
        shocks = np.random.normal(0, daily_vol, (n_sims, days))
        daily_multipliers = 1 + drift + shocks
        price_paths = float(sim['investment_amount']) * np.cumprod(daily_multipliers, axis=1)
        
        mean_path = price_paths.mean(axis=0)
        upper_path = np.percentile(price_paths, 95, axis=0) 
        lower_path = np.percentile(price_paths, 5, axis=0)  
        
        # Generate Pure LSTM Projection Path
        lstm_sim_values_temp = []
        if lstm_active:
            current_val = float(sim['investment_amount'])
            decay_rate = np.clip(raw_lstm_return, -0.05, 0.05) 
            
            for _ in range(days):
                daily_shock = np.random.normal(0, daily_vol * 0.85) 
                current_val *= (1 + decay_rate + daily_shock)
                lstm_sim_values_temp.append(current_val)
                decay_rate = (decay_rate * 0.90) + (drift * 0.10)
        else:
            lstm_sim_values_temp = mean_path.tolist()
        
        final_values = price_paths[:, -1]
        prob_of_loss = (final_values < float(sim['investment_amount'])).mean() * 100
        
        temp_dates = [(datetime.now() + timedelta(days=d)).strftime('%Y-%m-%d') for d in range(days)]
        
        # Core fix to set final target logic to the LSTM
        if lstm_active:
            final_value = lstm_sim_values_temp[-1]
        else:
            final_value = mean_path[-1]
            
        profit = final_value - float(sim['investment_amount'])
        roi = (profit / float(sim['investment_amount'])) * 100
        
        ai_reason += f" | 1000-Path MC Risk of Loss: {prob_of_loss:.1f}%."
        if lstm_active:
            ai_reason += " (Powered by Live LSTM)"

        results.append({
            'id': sim['sim_id'],
            'amount': sim['investment_amount'],
            'period': sim['period'],
            'currency': sim['currency'],
            'value': round(final_value, 2),
            'profit': round(profit, 2),
            'roi': round(roi, 2),
            'signal': ai_signal,
            'reason': ai_reason
        })
        
        if sim['currency'] == 'BTC' and not found_btc:
            btc_sim_dates = temp_dates
            btc_sim_values = [round(v, 2) for v in mean_path]
            btc_sim_upper = [round(v, 2) for v in upper_path]
            btc_sim_lower = [round(v, 2) for v in lower_path]
            btc_lstm_values = [round(v, 2) for v in lstm_sim_values_temp]
            found_btc = True
        elif sim['currency'] == 'ETH' and not found_eth:
            eth_sim_dates = temp_dates
            eth_sim_values = [round(v, 2) for v in mean_path]
            eth_sim_upper = [round(v, 2) for v in upper_path]
            eth_sim_lower = [round(v, 2) for v in lower_path]
            eth_lstm_values = [round(v, 2) for v in lstm_sim_values_temp]
            found_eth = True

    return render_template('crypto.html', 
                           btc_price=btc_now, eth_price=eth_now,
                           dates=dates, btc_prices=btc_prices, eth_prices=eth_prices,
                           volatility=btc_volatility,
                           simulations=results, 
                           btc_sim_dates=btc_sim_dates, btc_sim_values=btc_sim_values,
                           btc_sim_upper=btc_sim_upper, btc_sim_lower=btc_sim_lower, btc_lstm_values=btc_lstm_values,
                           eth_sim_dates=eth_sim_dates, eth_sim_values=eth_sim_values,
                           eth_sim_upper=eth_sim_upper, eth_sim_lower=eth_sim_lower, eth_lstm_values=eth_lstm_values)

@crypto_bp.route('/update_crypto/<int:id>', methods=['POST'])
def update_crypto(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('UPDATE crypto_simulations SET investment_amount=%s, period=%s, currency=%s WHERE sim_id=%s', 
                   (request.form['amount'], request.form['period'], request.form['currency'], id))
    mysql.connection.commit()
    flash('Forecast updated!', 'info')
    return redirect(url_for('crypto.crypto'))

@crypto_bp.route('/delete_crypto/<int:id>', methods=['POST'])
def delete_crypto(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM crypto_simulations WHERE sim_id=%s', (id,))
    mysql.connection.commit()
    flash('Forecast deleted.', 'warning')
    return redirect(url_for('crypto.crypto'))