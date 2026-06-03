from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
from datetime import datetime, timedelta
from extensions import mysql  

# Define the Blueprint
money_bp = Blueprint('money', __name__)

@money_bp.route('/money', methods=['GET', 'POST'])
def money():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    user_id = session['id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # FINANCIAL DATA
    cursor.execute('''
        SELECT * FROM financial_health 
        WHERE user_id = %s 
        ORDER BY created_at DESC LIMIT 1
    ''', (user_id,))
    fin_data = cursor.fetchone()
    
    if fin_data:
        savings = float(fin_data['current_savings'])
        expenses = float(fin_data['monthly_expenses'])
        income = float(fin_data['monthly_income'])
    else:
        savings = 0.0; expenses = 1000.0; income = 0.0
        
    emergency_goal = expenses * 6
    progress = (savings / emergency_goal * 100) if emergency_goal > 0 else 0
    if progress > 100: progress = 100
    shortfall = max(0, emergency_goal - savings)
    
    projected_savings = savings * 1.045
    interest_earned = projected_savings - savings
    burn_rate = (expenses / income * 100) if income > 0 else 0

    years = list(range(1, 11))
    inflation_impact = []
    curr_val = savings
    for _ in years:
        curr_val = curr_val * 0.97 
        inflation_impact.append(round(curr_val, 2))

    # DYNAMIC ALLOCATION SIMULATOR
    
    # FETCH LIVE INTEREST RATES FROM ADMIN DATABASE
    cursor.execute('SELECT allocation_type, rate FROM interest_rates')
    rate_rows = cursor.fetchall()
    
    if rate_rows:
        rates = {row['allocation_type']: float(row['rate']) for row in rate_rows}
    else:
        rates = {'Savings': 0.040, 'Fixed Deposit': 0.070, 'Treasury': 0.055, 'Recurring': 0.060}

    # HANDLE CREATE
    if request.method == 'POST':
        amount = float(request.form['amount'])
        period = request.form['period']
        atype = request.form['allocation']
        
        cursor.execute('''
            INSERT INTO cash_simulations (user_id, amount, period, allocation_type)
            VALUES (%s, %s, %s, %s)
        ''', (user_id, amount, period, atype))
        mysql.connection.commit()
        flash('Cash allocation simulation added!', 'success')
        return redirect(url_for('money.money'))

    # READ & CALCULATE FORECASTS
    cursor.execute('SELECT * FROM cash_simulations WHERE user_id = %s ORDER BY created_at DESC', (user_id,))
    sims_data = cursor.fetchall()
    
    results = []
    
    chart_data = {
        'Savings': {'dates': [], 'sim_values': []},
        'Fixed Deposit': {'dates': [], 'sim_values': []},
        'Treasury': {'dates': [], 'sim_values': []},
        'Recurring': {'dates': [], 'sim_values': []}
    }
    
    inflation_rate = 0.03 # 3%

    for sim in sims_data:
        rate = rates.get(sim['allocation_type'], 0.04)
        amt = float(sim['amount'])
        
        t = 1/12 if sim['period'] == '1mo' else 0.5 if sim['period'] == '6mo' else 1.0
        
        forecast_val = amt * (1 + (rate * t)) 
        inflation_val = forecast_val / ((1 + inflation_rate) ** t) 
        real_return = inflation_val - amt
        
        signal = "SAFE"
        reason = "Standard low-risk allocation."
        
        if amt > savings:
            signal = "INSUFFICIENT LIQUIDITY"
            reason = f"You only have ${savings} cash. Borrowing to invest is risky."
        elif real_return < 0:
            signal = "LOSING VALUE"
            reason = "Inflation (3%) is eating your returns. Try Higher Yield options."
        elif sim['allocation_type'] == 'Fixed Deposit' and savings < emergency_goal:
            signal = "MODERATE RISK"
            reason = "FD locks your money. Ensure you have emergency cash first."
        else:
            signal = "SAFE ✔️"
            reason = f"Good choice. Real return of ${round(real_return, 2)}."

        days = int(t * 365)
        future_vals = []
        future_dates = []
        curr_date = datetime.now()
        
        for d in range(days):
            daily_growth = amt * (1 + (rate * (d/365)))
            future_vals.append(round(daily_growth, 2))
            future_dates.append((curr_date + timedelta(days=d)).strftime('%Y-%m-%d'))
            
        results.append({
            'id': sim['sim_id'], 'amount': amt, 'period': sim['period'], 'type': sim['allocation_type'],
            'forecast': round(forecast_val, 2), 'real_return': round(real_return, 2),
            'signal': signal, 'reason': reason
        })
        
        if not chart_data[sim['allocation_type']].get('sim_values'):
            chart_data[sim['allocation_type']]['dates'] = future_dates
            chart_data[sim['allocation_type']]['sim_values'] = future_vals

    return render_template('money.html', 
                           savings=savings, expenses=expenses, goal=emergency_goal, 
                           progress=progress, shortfall=shortfall, interest=interest_earned, 
                           burn_rate=burn_rate, inflation_impact=inflation_impact,
                           simulations=results,
                           rates=rates,
                           chart_sav=chart_data['Savings'],
                           chart_fd=chart_data['Fixed Deposit'],
                           chart_tr=chart_data['Treasury'],
                           chart_rd=chart_data['Recurring'])

# CRUD ROUTES
@money_bp.route('/update_cash/<int:id>', methods=['POST'])
def update_cash(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('UPDATE cash_simulations SET amount=%s, period=%s, allocation_type=%s WHERE sim_id=%s', 
                   (request.form['amount'], request.form['period'], request.form['allocation'], id))
    mysql.connection.commit()
    flash('Simulation updated!', 'info')
    return redirect(url_for('money.money'))

@money_bp.route('/delete_cash/<int:id>', methods=['POST'])
def delete_cash(id):
    if 'loggedin' not in session: return redirect(url_for('auth.login'))
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM cash_simulations WHERE sim_id=%s', (id,))
    mysql.connection.commit()
    flash('Simulation deleted.', 'warning')
    return redirect(url_for('money.money'))