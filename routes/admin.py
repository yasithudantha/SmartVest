from flask import Blueprint, render_template, request, redirect, url_for, session, flash
import MySQLdb.cursors
from extensions import mysql

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/admin', methods=['GET', 'POST'])
def admin_dashboard():
    # SECURITY: Only allow logged-in admins
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
    if session.get('role') != 'admin':
        flash('Access Denied: You do not have administrator privileges.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    # Handle Rate Updates from the Admin Form
    if request.method == 'POST':
        allocation_type = request.form.get('allocation_type')
        new_rate = request.form.get('new_rate')
        
        try:
            # Convert percentage back to decimal for the database
            new_rate_float = float(new_rate) / 100.0 
            cursor.execute(
                'UPDATE interest_rates SET rate = %s WHERE allocation_type = %s',
                (new_rate_float, allocation_type)
            )
            mysql.connection.commit()
            flash(f'Success: Central {allocation_type} interest rate updated to {new_rate}%!', 'success')
        except ValueError:
            flash('Error: Invalid rate format.', 'danger')
        
        return redirect(url_for('admin.admin_dashboard'))

    # Fetch current rates to display in the UI
    cursor.execute('SELECT * FROM interest_rates ORDER BY id ASC')
    rates = cursor.fetchall()

    current_admin_id = session.get('id') or session.get('user_id', 0)
    cursor.execute(
        'SELECT user_id, email, role, created_at FROM users WHERE user_id != %s ORDER BY created_at DESC',
        (current_admin_id,)
    )
    all_users = cursor.fetchall()

    return render_template('admin.html', rates=rates, users=all_users)


# Delete User Route
@admin_bp.route('/admin/delete_user/<int:user_id>', methods=['POST'])
def delete_user(user_id):
    if 'loggedin' not in session or session.get('role') != 'admin':
        flash('Access Denied.', 'danger')
        return redirect(url_for('dashboard.dashboard'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    
    # Ensure the admin isn't deleting themselves
    current_admin_id = session.get('id') or session.get('user_id', 0)
    if user_id == current_admin_id:
        flash('Action Denied: You cannot delete your own admin account.', 'danger')
        return redirect(url_for('admin.admin_dashboard'))

    try:
        # Delete child records first to avoid foreign key constraint errors
        cursor.execute('DELETE FROM cash_simulations WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM stock_simulations WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM crypto_simulations WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM commodity_simulations WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM investment_goals WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM risk_assessment WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM personal_profile WHERE user_id = %s', (user_id,))
        cursor.execute('DELETE FROM financial_health WHERE user_id = %s', (user_id,))

        # Then delete the parent user record
        cursor.execute('DELETE FROM users WHERE user_id = %s', (user_id,))
        mysql.connection.commit()
        
        flash('Success: User account has been permanently deleted.', 'success')

    except Exception as e:
        mysql.connection.rollback()
        flash(f'Error: Could not delete user. {str(e)}', 'danger')

    return redirect(url_for('admin.admin_dashboard'))