# utils.py
import yfinance as yf
from datetime import datetime, timedelta
import MySQLdb.cursors
from extensions import mysql  # Import DB from extensions

# GET LIVE PRICE
def get_live_price(symbol):
    try:
        cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
        # Check Cache
        cursor.execute("SELECT * FROM market_cache WHERE symbol = %s", (symbol,))
        row = cursor.fetchone()
        
        # If cache exists and is fresh (less than 15 mins old)
        if row and row['last_updated'] and (datetime.now() - row['last_updated'] < timedelta(minutes=15)):
            return row['price']
        
        # Fetch New from Yahoo Finance
        ticker = yf.Ticker(symbol)
        data = ticker.history(period="5d")
        if not data.empty:
            price = data['Close'].iloc[-1]
            
            # Save to Cache
            cursor.execute("""
                INSERT INTO market_cache (symbol, price, last_updated) 
                VALUES (%s, %s, NOW()) 
                ON DUPLICATE KEY UPDATE price = %s, last_updated = NOW()
            """, (symbol, price, price))
            mysql.connection.commit()
            return round(price, 2)
        return 0.00
    except Exception as e:
        print(f"Error fetching {symbol}: {e}")
        return 0.00

# ALLOWED FILES
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif'}
def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS