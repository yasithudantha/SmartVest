from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
import numpy as np
import yfinance as yf
from datetime import datetime, timedelta
from extensions import mysql
from utils import get_live_price 

# GLOBAL ARIMA MODEL LOADING
gold_arima_model = None
oil_arima_model = None
re_arima_model = None

try:
    from statsmodels.tsa.arima.model import ARIMAResults
    gold_arima_model = ARIMAResults.load('ai_engine/gold_arima.pkl')
    oil_arima_model = ARIMAResults.load('ai_engine/oil_arima.pkl')
    re_arima_model = ARIMAResults.load('ai_engine/realestate_arima.pkl')
    print("SUCCESS: Live Safe Haven ARIMA Models loaded into memory.")
except Exception as e:
    print(f"NOTE: Safe Haven ARIMA models not found. Using Statistical Drift fallback. ({e})")

# Define the Blueprint
commodities_bp = Blueprint('commodities', __name__)

# SAFE HAVENS 
@commodities_bp.route('/commodities', methods=['GET', 'POST'])
def commodities():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    user_id = session['id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # 1. Live Prices
    gold_now = get_live_price('GC=F')
    oil_now = get_live_price('CL=F')
    re_now = get_live_price('VNQ')
    
    # 2. History for Top Charts
    dates = []
    gold_prices = []
    oil_prices = []
    re_prices = []
    
    gold_ticker = yf.Ticker("GC=F")
    oil_ticker = yf.Ticker("CL=F")
    re_ticker = yf.Ticker("VNQ")
    
    try:
        g_hist = gold_ticker.history(period="1y")
        o_hist = oil_ticker.history(period="1y")
        r_hist = re_ticker.history(period="1y")
        
        dates = g_hist.index.strftime('%Y-%m-%d').tolist()
        gold_prices = g_hist['Close'].tolist()
        oil_prices = o_hist['Close'].tolist()
        re_prices = r_hist['Close'].tolist()
    except:
        pass

    if request.method == 'POST':
        amount = float(request.form['amount'])
        period = request.form['period']
        asset = request.form['asset'] 
        
        cursor.execute('''
            INSERT INTO commodity_simulations (user_id, amount, period, asset)
            VALUES (%s, %s, %s, %s)
        ''', (user_id, amount, period, asset))
        mysql.connection.commit()
        flash(f'{asset} simulation added!', 'success')
        return redirect(url_for('commodities.commodities'))

    cursor.execute('SELECT * FROM commodity_simulations WHERE user_id = %s ORDER BY created_at DESC', (user_id,))
    simulations_data = cursor.fetchall()
    
    results = []
    
    # Added 'arima_values' to the Chart Data Buckets
    chart_data = {
        'Gold': {'dates': [], 'sim_values': [], 'upper': [], 'lower': [], 'arima_values': []},      
        'Oil': {'dates': [], 'sim_values': [], 'upper': [], 'lower': [], 'arima_values': []},        
        'Real Estate': {'dates': [], 'sim_values': [], 'upper': [], 'lower': [], 'arima_values': []} 
    }
    
    def get_ai_analysis(hist_data):
        if len(hist_data) < 14: return "WAIT", "Not enough data"
        delta = hist_data['Close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = rsi.iloc[-1]
        
        signal = "HOLD"
        reason = "Market is neutral."
        if current_rsi > 70:
            signal = "SELL"; reason = "Asset is Overbought."
        elif current_rsi < 30:
            signal = "BUY"; reason = "Asset is Oversold."
        return signal, reason

    for sim in simulations_data:
        ticker_obj = gold_ticker if sim['asset'] == 'Gold' else oil_ticker if sim['asset'] == 'Oil' else re_ticker
        hist_sim = ticker_obj.history(period="6mo")
        
        # Base statistical drift fallback
        drift = hist_sim['Close'].pct_change().mean()
        volatility = hist_sim['Close'].pct_change().std()
        signal, reason = get_ai_analysis(hist_sim)
        
        days = 30 if sim['period'] == '1mo' else 180 if sim['period'] == '6mo' else 365
        
        # LIVE ARIMA INFERENCE
        arima_active = False
        try:
            active_model = None
            if sim['asset'] == 'Gold': active_model = gold_arima_model
            elif sim['asset'] == 'Oil': active_model = oil_arima_model
            elif sim['asset'] == 'Real Estate': active_model = re_arima_model
            
            if active_model is not None:
                # Forecast the trend using the ARIMA model
                arima_forecast = active_model.forecast(steps=days)
                first_val = arima_forecast.iloc[0]
                last_val = arima_forecast.iloc[-1]
                # Convert ARIMA's absolute price trend into an average daily drift percentage
                drift = (last_val / first_val) ** (1/days) - 1
                arima_active = True
        except:
            pass 

        # VECTORIZED MONTE CARLO (1000 Paths)
        n_sims = 1000
        shocks = np.random.normal(0, volatility, (n_sims, days))
        daily_multipliers = 1 + drift + shocks
        price_paths = float(sim['amount']) * np.cumprod(daily_multipliers, axis=1)
        
        # Extract Mean Path and Confidence Intervals
        mean_path = price_paths.mean(axis=0)
        upper_path = np.percentile(price_paths, 95, axis=0) # 95% Best Case
        lower_path = np.percentile(price_paths, 5, axis=0)  # 5% Worst Case
        
        # Generate Pure ARIMA Projection Path
        arima_sim_values_temp = []
        if arima_active:
            current_val = float(sim['amount'])
            for _ in range(days):
                # INJECT MARKET NOISE: Adds random daily bumps based on historical volatility
                daily_shock = np.random.normal(0, volatility * 0.85) 
                current_val *= (1 + drift + daily_shock)
                arima_sim_values_temp.append(current_val)
        else:
            # Fallback if AI is offline
            arima_sim_values_temp = mean_path.tolist()

        # Calculate Risk Analysis
        final_values = price_paths[:, -1]
        prob_of_loss = (final_values < float(sim['amount'])).mean() * 100
        
        curr_date = datetime.now()
        future_dates = [(curr_date + timedelta(days=d)).strftime('%Y-%m-%d') for d in range(days)]
        
        # Core fix to set final target logic to the ARIMA
        if arima_active:
            final_val = arima_sim_values_temp[-1]
        else:
            final_val = mean_path[-1]

        roi = ((final_val - float(sim['amount'])) / float(sim['amount'])) * 100
        
        # Append Risk Analysis to AI Reason
        reason += f" | 1000-Path MC Risk of Loss: {prob_of_loss:.1f}%."
        if arima_active:
            reason += " (Powered by Live ARIMA)"
        
        results.append({
            'id': sim['sim_id'], 'asset': sim['asset'], 'amount': sim['amount'],
            'period': sim['period'], 'value': round(final_val, 2),
            'roi': round(roi, 2), 'signal': signal, 'reason': reason
        })
        
        # Save to Chart (Only Latest of each type)
        if not chart_data[sim['asset']]['sim_values']:
            chart_data[sim['asset']]['dates'] = future_dates
            chart_data[sim['asset']]['sim_values'] = [round(v, 2) for v in mean_path]
            chart_data[sim['asset']]['upper'] = [round(v, 2) for v in upper_path]
            chart_data[sim['asset']]['lower'] = [round(v, 2) for v in lower_path]
            # --- UPGRADED: Save ARIMA arrays to chart data ---
            chart_data[sim['asset']]['arima_values'] = [round(v, 2) for v in arima_sim_values_temp]

    return render_template('commodities.html', 
                           gold_price=gold_now, oil_price=oil_now, re_price=re_now,
                           dates=dates, gold_prices=gold_prices, oil_prices=oil_prices, re_prices=re_prices,
                           simulations=results,
                           chart_gold=chart_data['Gold'],
                           chart_oil=chart_data['Oil'],
                           chart_re=chart_data['Real Estate'])

# CRUD ROUTES
@commodities_bp.route('/update_commodity/<int:id>', methods=['POST'])
def update_commodity(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('UPDATE commodity_simulations SET amount=%s, period=%s, asset=%s WHERE sim_id=%s', 
                   (request.form['amount'], request.form['period'], request.form['asset'], id))
    mysql.connection.commit()
    flash('Simulation updated!', 'info')
    return redirect(url_for('commodities.commodities'))

@commodities_bp.route('/delete_commodity/<int:id>', methods=['POST'])
def delete_commodity(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM commodity_simulations WHERE sim_id=%s', (id,))
    mysql.connection.commit()
    flash('Simulation deleted.', 'warning')  
    return redirect(url_for('commodities.commodities'))