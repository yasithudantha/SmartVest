from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
import MySQLdb.cursors
import os
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from extensions import mysql

account_bp = Blueprint('account', __name__)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

@account_bp.route('/account')
def account():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    user_id = session['id']
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Fetch User Data
    cursor.execute('SELECT * FROM users WHERE user_id = %s', (user_id,))
    user_data = cursor.fetchone()
    
    # Fetch Latest Investable Surplus
    cursor.execute('SELECT investable_surplus FROM financial_health WHERE user_id = %s ORDER BY created_at DESC LIMIT 1', (user_id,))
    health_data = cursor.fetchone()
    surplus = health_data['investable_surplus'] if health_data and health_data['investable_surplus'] else 0.00
    
    return render_template('account.html', user=user_data, surplus=surplus)

@account_bp.route('/update_photo', methods=['POST'])
def update_photo():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
        
    if 'photo' not in request.files:
        flash('No file part', 'danger')
        return redirect(url_for('account.account'))
        
    file = request.files['photo']
    if file.filename == '':
        flash('No selected file', 'danger')
        return redirect(url_for('account.account'))
        
    if file and allowed_file(file.filename):
        filename = secure_filename(file.filename)
        # Create a unique filename using user ID
        new_filename = f"user_{session['id']}_{filename}"
        filepath = os.path.join(current_app.config['UPLOAD_FOLDER'], new_filename)
        
        file.save(filepath)
        
        # Update Database
        cursor = mysql.connection.cursor()
        cursor.execute('UPDATE users SET profile_photo = %s WHERE user_id = %s', (new_filename, session['id']))
        mysql.connection.commit()
        
        # Update Session so Top Bar changes instantly
        session['profile_photo'] = new_filename
        
        flash('Profile photo updated successfully!', 'success')
        return redirect(url_for('account.account'))
    else:
        flash('Invalid file type. Only JPG and PNG allowed.', 'danger')
        return redirect(url_for('account.account'))

@account_bp.route('/change_password', methods=['POST'])
def change_password():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
    
    old_password = request.form['old_password']
    new_password = request.form['new_password']
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT password_hash FROM users WHERE user_id = %s', (session['id'],))
    user = cursor.fetchone()
    
    if user and check_password_hash(user['password_hash'], old_password):
        new_hash = generate_password_hash(new_password)
        cursor.execute('UPDATE users SET password_hash = %s WHERE user_id = %s', (new_hash, session['id']))
        mysql.connection.commit()
        flash('Password updated successfully! It is now highly secure.', 'success')
    else:
        flash('Incorrect current password. Please try again.', 'danger')
        
    return redirect(url_for('account.account'))