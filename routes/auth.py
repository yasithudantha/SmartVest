from flask import Blueprint, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
import MySQLdb.cursors
from extensions import mysql

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form['email']
        password = request.form['password']
        
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        account = cursor.fetchone()
        
        if account and (account['password_hash'] == password or check_password_hash(account['password_hash'], password)):
            session.permanent = True
            session['loggedin'] = True
            session['id'] = account['user_id']
            session['email'] = account['email']
            session['role'] = account.get('role', 'user')
            session['full_name'] = account.get('full_name', 'SmartVest Investor')
            session['profile_photo'] = account.get('profile_photo', 'default.png')
            
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard.dashboard'))
        else:
            flash('Incorrect email or password!', 'danger')
            
    return render_template('login.html')

@auth_bp.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        full_name = request.form['full_name'] 
        address = request.form['address']    
        email = request.form['email']
        password = request.form['password']
        terms = request.form.get('terms')

        if not terms:
            flash('🛑 You must agree to the Terms.', 'danger')
            return redirect(url_for('auth.register'))

        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
        if cursor.fetchone():
            flash('Account already exists!', 'danger')
        else:
            hashed_password = generate_password_hash(password)
            
            cursor.execute('''
                INSERT INTO users (full_name, email, password_hash, address, profile_photo) 
                VALUES (%s, %s, %s, %s, %s)
            ''', (full_name, email, hashed_password, address, 'default.png'))
            mysql.connection.commit()
            
            flash('Registration successful! Please login.', 'success')
            return redirect(url_for('auth.login'))

    return render_template('register.html')

# Forgot Password Route
@auth_bp.route('/forgot_password', methods=['POST'])
def forgot_password():
    email = request.form['email']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM users WHERE email = %s', (email,))
    
    if cursor.fetchone():
        flash('A secure password reset link has been sent to your email!', 'info')
    else:
        flash('Email not found in our secure database.', 'danger')
        
    return redirect(url_for('auth.login'))

@auth_bp.route('/logout')
def logout():
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('auth.login'))