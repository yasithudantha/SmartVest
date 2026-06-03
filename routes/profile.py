from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
from extensions import mysql  # Import the shared database connection

# Define the Blueprint
profile_bp = Blueprint('profile', __name__)

# PROFILE (FULL CRUD WITH HISTORY)
@profile_bp.route('/profile', methods=['GET', 'POST'])
def profile():
    # Update link to point to the Auth blueprint
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    user_id = session['id']

    # CREATE (Input New Data)
    if request.method == 'POST':
        # Collect Data
        age = request.form['age']
        emp_status = request.form['employment_status']
        marital = request.form['marital_status']       
        dependents = request.form['dependents']      
        
        income = float(request.form['monthly_income'])
        expenses = float(request.form['monthly_expenses'])
        savings = float(request.form['current_savings'])
        emergency = float(request.form['emergency_fund'])
        investments = float(request.form.get('existing_investments', 0))

        # Validation (Backend Check)
        if int(age) < 18:
            flash("You must be 18+ to use this platform.", "danger")
            return redirect(url_for('profile.profile'))
        if income < 0 or expenses < 0 or savings < 0:
            flash("Financial values cannot be negative.", "danger")
            return redirect(url_for('profile.profile'))

        # INSERT New Record (Create History)
        cursor.execute('''
            INSERT INTO personal_profile (user_id, age, employment_status, marital_status, dependents, created_at)
            VALUES (%s, %s, %s, %s, %s, NOW())
        ''', (user_id, age, emp_status, marital, dependents))
        
        cursor.execute('''
            INSERT INTO financial_health (user_id, monthly_income, monthly_expenses, current_savings, emergency_fund, existing_investments, created_at)
            VALUES (%s, %s, %s, %s, %s, %s, NOW())
        ''', (user_id, income, expenses, savings, emergency, investments))
        
        mysql.connection.commit()
        flash('Profile Updated! A new snapshot has been saved.', 'success')
        return redirect(url_for('profile.profile'))

    # READ (Show History)
    cursor.execute('''
        SELECT p.profile_id as pid, f.health_id as fid, p.created_at, p.age, p.employment_status, 
               f.monthly_income, f.monthly_expenses, f.current_savings
        FROM personal_profile p
        JOIN financial_health f ON p.user_id = f.user_id 
        WHERE p.user_id = %s AND ABS(TIMESTAMPDIFF(SECOND, p.created_at, f.created_at)) < 5
        ORDER BY p.created_at DESC
    ''', (user_id,))
    history = cursor.fetchall()

    return render_template('profile.html', history=history)

# DELETE PROFILE SNAPSHOT
@profile_bp.route('/delete_profile/<int:pid>/<int:fid>', methods=['POST'])
def delete_profile(pid, fid):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    cursor = mysql.connection.cursor()
    
    # Using correct column names from your database
    cursor.execute('DELETE FROM personal_profile WHERE profile_id = %s', (pid,))
    cursor.execute('DELETE FROM financial_health WHERE health_id = %s', (fid,))
    
    mysql.connection.commit()
    
    flash('Record deleted. The system will now use the next available record.', 'warning')
    return redirect(url_for('profile.profile'))

# GET DATA FOR EDITING
@profile_bp.route('/edit_profile/<int:pid>/<int:fid>')
def edit_profile(pid, fid):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Fetch the specific record to edit
    cursor.execute('''
        SELECT p.profile_id as pid, f.health_id as fid, p.age, p.employment_status, p.marital_status, p.dependents,
               f.monthly_income, f.monthly_expenses, f.current_savings, f.emergency_fund, f.existing_investments
        FROM personal_profile p
        JOIN financial_health f ON p.user_id = f.user_id 
        WHERE p.profile_id = %s AND f.health_id = %s
    ''', (pid, fid))
    record = cursor.fetchone()
    
    # Fetch history for the table on the right
    user_id = session['id']
    cursor.execute('''
        SELECT p.profile_id as pid, f.health_id as fid, p.created_at, p.age, p.employment_status, 
               f.monthly_income, f.monthly_expenses, f.current_savings
        FROM personal_profile p
        JOIN financial_health f ON p.user_id = f.user_id 
        WHERE p.user_id = %s AND ABS(TIMESTAMPDIFF(SECOND, p.created_at, f.created_at)) < 5
        ORDER BY p.created_at DESC
    ''', (user_id,))
    history = cursor.fetchall()
    
    return render_template('profile.html', history=history, edit_data=record)

# SAVE THE EDITED DATA
@profile_bp.route('/update_profile/<int:pid>/<int:fid>', methods=['POST'])
def update_profile(pid, fid):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))

    # Collect Data from Form
    age = request.form['age']
    emp_status = request.form['employment_status']
    marital = request.form['marital_status']
    dependents = request.form['dependents']
    
    income = float(request.form['monthly_income'])
    expenses = float(request.form['monthly_expenses'])
    savings = float(request.form['current_savings'])
    emergency = float(request.form['emergency_fund'])
    investments = float(request.form.get('existing_investments', 0))

    cursor = mysql.connection.cursor()
    
    cursor.execute('''
        UPDATE personal_profile 
        SET age=%s, employment_status=%s, marital_status=%s, dependents=%s
        WHERE profile_id=%s
    ''', (age, emp_status, marital, dependents, pid))
    
    cursor.execute('''
        UPDATE financial_health 
        SET monthly_income=%s, monthly_expenses=%s, current_savings=%s, emergency_fund=%s, existing_investments=%s
        WHERE health_id=%s
    ''', (income, expenses, savings, emergency, investments, fid))
    
    mysql.connection.commit()
    
    flash('Record Updated Successfully!', 'info')
    return redirect(url_for('profile.profile'))

# GOAL PLANNER MODULE
@profile_bp.route('/goals', methods=['GET', 'POST'])
def goals():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Handle Adding a New Goal
    if request.method == 'POST':
        goal_name = request.form['goal_name'].strip()
        target = request.form['target_amount']
        horizon = request.form['time_horizon']
        user_id = session['id']

        # Backend validation: goal name must contain at least one letter
        if not any(char.isalpha() for char in goal_name):
            flash('Goal name must contain letters. Numbers only are not allowed.', 'danger')
            return redirect(url_for('profile.goals'))
        
        cursor.execute('''
            INSERT INTO investment_goals (user_id, goal_name, target_amount, time_horizon) 
            VALUES (%s, %s, %s, %s)
        ''', (user_id, goal_name, target, horizon))

        mysql.connection.commit()
        flash('New goal added successfully!', 'success')
        return redirect(url_for('profile.goals'))

    # Fetch Existing Goals to Display
    cursor.execute('SELECT * FROM investment_goals WHERE user_id = %s', (session['id'],))
    my_goals = cursor.fetchall()
    
    return render_template('goals.html', goals=my_goals)


# DELETE GOAL
@profile_bp.route('/delete_goal/<int:goal_id>', methods=['POST'])
def delete_goal(goal_id):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    cursor = mysql.connection.cursor()
    user_id = session['id']
    
    # Execute Delete
    cursor.execute('DELETE FROM investment_goals WHERE goal_id = %s AND user_id = %s', (goal_id, user_id))
    mysql.connection.commit()
    
    flash('Goal deleted successfully!', 'warning')
    return redirect(url_for('profile.goals'))


# GET GOAL FOR EDITING
@profile_bp.route('/edit_goal/<int:goal_id>')
def edit_goal(goal_id):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    user_id = session['id']
    
    # Fetch specific goal
    cursor.execute('SELECT * FROM investment_goals WHERE goal_id = %s AND user_id = %s', (goal_id, user_id))
    goal_to_edit = cursor.fetchone()
    
    # Fetch all goals
    cursor.execute('SELECT * FROM investment_goals WHERE user_id = %s', (user_id,))
    goals_list = cursor.fetchall()
    
    return render_template('goals.html', goals=goals_list, edit_data=goal_to_edit)


# SAVE THE EDITED GOAL
@profile_bp.route('/update_goal/<int:goal_id>', methods=['POST'])
def update_goal(goal_id):
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))

    # Collect Data
    goal_name = request.form['goal_name'].strip()
    target_amount = float(request.form['target_amount'])
    time_horizon = request.form['time_horizon'] 

    # Backend validation: goal name must contain at least one letter
    if not any(char.isalpha() for char in goal_name):
        flash('Goal name must contain letters. Numbers only are not allowed.', 'danger')
        return redirect(url_for('profile.goals'))
    
    # Validation
    if target_amount < 100:
        flash("Target amount must be at least $100.", "danger")
        return redirect(url_for('profile.goals'))

    # UPDATE Database
    cursor = mysql.connection.cursor()
    cursor.execute('''
        UPDATE investment_goals 
        SET goal_name = %s, target_amount = %s, time_horizon = %s
        WHERE goal_id = %s AND user_id = %s
    ''', (goal_name, target_amount, time_horizon, goal_id, session['id']))
    
    mysql.connection.commit()
    flash('Goal updated successfully!', 'success')
    return redirect(url_for('profile.goals'))

import joblib
import numpy as np

# AI RISK ASSESSMENT
@profile_bp.route('/quiz', methods=['GET', 'POST'])
def quiz():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    if request.method == 'POST':
        try:
            # Collect all 10 Answers from the Form
            features = [
                int(request.form['q1']), int(request.form['q2']),
                int(request.form['q3']), int(request.form['q4']),
                int(request.form['q5']), int(request.form['q6']),
                int(request.form['q7']), int(request.form['q8']),
                int(request.form['q9']), int(request.form['q10'])
            ]
            
            # Load the Trained AI Brain
            model = joblib.load('ai_engine/risk_model.pkl')
            
            # 3. Predict 
            final_features = np.array(features).reshape(1, -1)
            prediction = model.predict(final_features)
            risk_label = prediction[0]
            
            # 4. Save Result to Database
            cursor = mysql.connection.cursor()
            user_id = session['id']
            
            
            total_score = sum(features)
            
            # Check existing
            cursor.execute('SELECT * FROM risk_assessment WHERE user_id = %s', (user_id,))
            if cursor.fetchone():
                cursor.execute('UPDATE risk_assessment SET quiz_score=%s, risk_label=%s WHERE user_id=%s', 
                               (total_score, risk_label, user_id))
            else:
                cursor.execute('INSERT INTO risk_assessment (user_id, quiz_score, risk_label) VALUES (%s, %s, %s)', 
                               (user_id, total_score, risk_label))
                               
            mysql.connection.commit()
            
            flash(f'AI Analysis Complete. You are classified as: {risk_label}', 'success')
            return redirect(url_for('dashboard.dashboard'))
            
        except Exception as e:
            flash(f'AI Error: {str(e)}', 'danger')
            return redirect(url_for('profile.quiz'))

    return render_template('quiz.html')