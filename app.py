from flask import Flask
from extensions import mysql
import os
from datetime import timedelta

app = Flask(__name__) 

# CONFIGURATION 
app.secret_key = 'smartvest_secret_key'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MYSQL_HOST'] = 'localhost'
app.config['MYSQL_USER'] = 'root'
app.config['MYSQL_PASSWORD'] = 'Yasith@123' 
app.config['MYSQL_DB'] = 'smartvest'

# SECURITY: SESSION TIMEOUT
# Logs the user out after 30 minutes of inactivity
app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=30) 

# Resets the 30-minute timer every time they click a link or refresh the page
app.config['SESSION_REFRESH_EACH_REQUEST'] = True

# Ensure upload folder exists
if not os.path.exists(app.config['UPLOAD_FOLDER']):
    os.makedirs(app.config['UPLOAD_FOLDER'])

# Initialize Database (Connects extensions.py to this app)
mysql.init_app(app)

# REGISTER BLUEPRINTS
from routes.auth import auth_bp
from routes.dashboard import dashboard_bp
from routes.stocks import stocks_bp
from routes.crypto import crypto_bp
from routes.commodities import commodities_bp
from routes.money import money_bp
from routes.news import news_bp
from routes.profile import profile_bp
from routes.user_account import account_bp
from routes.admin import admin_bp
from routes.chatbot import chatbot_bp

app.register_blueprint(auth_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(stocks_bp)
app.register_blueprint(crypto_bp)
app.register_blueprint(commodities_bp)
app.register_blueprint(money_bp)
app.register_blueprint(news_bp)
app.register_blueprint(profile_bp)
app.register_blueprint(account_bp)
app.register_blueprint(admin_bp)
app.register_blueprint(chatbot_bp)

# RUN
if __name__ == '__main__':
    app.run(debug=True)