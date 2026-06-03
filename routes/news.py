from flask import Blueprint, render_template, request, redirect, url_for, session, flash, current_app
import MySQLdb.cursors
import os
from werkzeug.utils import secure_filename
from textblob import TextBlob
from extensions import mysql
from utils import allowed_file  # Import shared helper
import feedparser  # For Auto-Fetching News
from transformers import pipeline

# Load the FinBERT model
try:
    finbert_analyzer = pipeline("sentiment-analysis", model="ProsusAI/finbert")
except Exception as e:
    print(f"FinBERT failed to load, falling back to TextBlob: {e}")
    finbert_analyzer = None

# Define the Blueprint
news_bp = Blueprint('news', __name__)

# Smart Sentiment Routing
def get_financial_sentiment(text):
    """Uses FinBERT for accurate financial sentiment, falls back to TextBlob if needed."""
    if finbert_analyzer:
        try:
            result = finbert_analyzer(text)[0]
            label = result['label']
            score = result['score']

            # Map FinBERT back to your existing polarity logic
            if label == 'positive':
                return "Positive", "text-success", score
            elif label == 'negative':
                return "Negative", "text-danger", -score
            else:
                return "Neutral", "text-muted", 0.0
        except:
            pass # If FinBERT errors out, let it fall through to TextBlob

    # Original TextBlob Fallback
    analysis = TextBlob(text)
    polarity = analysis.sentiment.polarity
    if polarity > 0.05:
        return "Positive", "text-success", polarity
    elif polarity < -0.05:
        return "Negative", "text-danger", polarity
    else:
        return "Neutral", "text-muted", polarity


# AI Sentiment Explainer
def generate_market_explanation(polarity):
    """Generates a meaningful explanation based on the exact polarity score."""
    if polarity > 0.5:
        return "The AI detected highly optimistic keywords. This indicates strong growth potential, bullish momentum, and high investor confidence."
    elif polarity > 0.05:
        return "The AI evaluated this as positive. The language suggests a favorable market environment with generally good economic indicators."
    elif polarity < -0.5:
        return "The AI flagged severe bearish indicators. This suggests significant market fear, potential heavy losses, or economic instability."
    elif polarity < -0.05:
        return "The AI detected a negative trend. The language highlights potential market headwinds, increased risk, or cautious investor sentiment."
    else:
        return "The AI evaluated this as neutral. This indicates objective, factual reporting without strong emotional bias or immediate market pressure."


# ADMIN ONLY ACCESS

# 1. VIEW NEWS
@news_bp.route('/news')
def news():
    if 'loggedin' not in session:
        return redirect(url_for('auth.login'))
    
    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    cursor.execute('SELECT * FROM news_feed ORDER BY created_at DESC')
    news_data = cursor.fetchall()
    
    # Pass the 'role' to the HTML so we can hide buttons
    return render_template('news.html', news=news_data, role=session.get('role'))


# 2. ADD NEWS (Admins Only - Manual Entry)
@news_bp.route('/add_news', methods=['POST'])
def add_news():
    # SECURITY CHECK
    if 'loggedin' not in session or session.get('role') != 'admin':
        flash("Access Denied: You are not an Admin!", "danger")
        return redirect(url_for('news.news'))
        
    title = request.form['title']
    source = request.form['source']
    
    # Handle Image Upload
    image_filename = None
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            image_filename = secure_filename(file.filename)
            file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], image_filename))

    # Handle Video Upload 
    video_filename = None
    if 'video' in request.files:
        vid_file = request.files['video']
        if vid_file and vid_file.filename != '':
            video_filename = secure_filename(vid_file.filename)
            vid_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], video_filename))
    
    # Use the new FinBERT Financial Analyzer
    sentiment, css_class, polarity = get_financial_sentiment(title)
        
    # Generate the detailed explanation 
    sentiment_explanation = generate_market_explanation(polarity)
        
    cursor = mysql.connection.cursor()
    cursor.execute('''
        INSERT INTO news_feed (title, source, sentiment, sentiment_class, image_file, video_file, sentiment_explanation) 
        VALUES (%s, %s, %s, %s, %s, %s, %s)
    ''', (title, source, sentiment, css_class, image_filename, video_filename, sentiment_explanation))
    mysql.connection.commit()
    
    flash('News Posted Successfully!', 'success')
    return redirect(url_for('news.news'))


# 3. EDIT NEWS (Admins Only - Manual Edit)
@news_bp.route('/edit_news/<string:id>', methods=['GET', 'POST'])
def edit_news(id):
    # SECURITY CHECK
    if 'loggedin' not in session or session.get('role') != 'admin':
        return redirect(url_for('news.news'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)

    if request.method == 'POST':
        title = request.form['title']
        source = request.form['source']
        
        # Handle Image Update logic
        new_image = None
        if 'image' in request.files and request.files['image'].filename != '':
            file = request.files['image']
            if file and allowed_file(file.filename):
                new_image = secure_filename(file.filename)
                file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], new_image))
                
        # Handle Video Update logic
        new_video = None
        if 'video' in request.files and request.files['video'].filename != '':
            vid_file = request.files['video']
            if vid_file and vid_file.filename != '':
                new_video = secure_filename(vid_file.filename)
                vid_file.save(os.path.join(current_app.config['UPLOAD_FOLDER'], new_video))
        
        # Use the new FinBERT Financial Analyzer
        sentiment, css_class, polarity = get_financial_sentiment(title)
        sentiment_explanation = generate_market_explanation(polarity)

        # Dynamic SQL Update based on what files were uploaded
        if new_image and new_video:
            cursor.execute("UPDATE news_feed SET title=%s, source=%s, sentiment=%s, sentiment_class=%s, sentiment_explanation=%s, image_file=%s, video_file=%s WHERE id=%s", (title, source, sentiment, css_class, sentiment_explanation, new_image, new_video, id))
        elif new_image:
            cursor.execute("UPDATE news_feed SET title=%s, source=%s, sentiment=%s, sentiment_class=%s, sentiment_explanation=%s, image_file=%s WHERE id=%s", (title, source, sentiment, css_class, sentiment_explanation, new_image, id))
        elif new_video:
            cursor.execute("UPDATE news_feed SET title=%s, source=%s, sentiment=%s, sentiment_class=%s, sentiment_explanation=%s, video_file=%s WHERE id=%s", (title, source, sentiment, css_class, sentiment_explanation, new_video, id))
        else:
            cursor.execute("UPDATE news_feed SET title=%s, source=%s, sentiment=%s, sentiment_class=%s, sentiment_explanation=%s WHERE id=%s", (title, source, sentiment, css_class, sentiment_explanation, id))
            
        mysql.connection.commit()
        flash('News Updated Successfully!', 'info')
        return redirect(url_for('news.news'))

    cursor.execute('SELECT * FROM news_feed WHERE id = %s', (id,))
    article = cursor.fetchone()
    return render_template('edit_news.html', article=article)


# 4. DELETE NEWS (Admins Only)
@news_bp.route('/delete_news/<string:id>', methods=['POST'])
def delete_news(id):
    # SECURITY CHECK
    if 'loggedin' not in session or session.get('role') != 'admin':
        return redirect(url_for('news.news'))
        
    cursor = mysql.connection.cursor()
    cursor.execute('DELETE FROM news_feed WHERE id = %s', (id,))
    mysql.connection.commit()
        
    flash('News Deleted.', 'warning')
    return redirect(url_for('news.news'))


# 5. AUTO-FETCH LIVE NEWS & VIDEOS (Admins Only)
@news_bp.route('/auto_fetch_news', methods=['POST'])
def auto_fetch_news():
    # SECURITY CHECK
    if 'loggedin' not in session or session.get('role') != 'admin':
        flash("Access Denied: You are not an Admin!", "danger")
        return redirect(url_for('news.news'))

    cursor = mysql.connection.cursor(MySQLdb.cursors.DictCursor)
    articles_added = 0

    # Fetch Text News (Yahoo Finance RSS) 
    text_rss_url = "https://finance.yahoo.com/news/rssindex"
    text_feed = feedparser.parse(text_rss_url)

    for entry in text_feed.entries[:3]: # Grab the top 3 text articles
        title = entry.title
        source = "Yahoo Finance"
        
        cursor.execute("SELECT id FROM news_feed WHERE title = %s", (title,))
        if not cursor.fetchone():
            # Use FinBERT
            sentiment, css_class, polarity = get_financial_sentiment(title)
            explanation = generate_market_explanation(polarity)

            cursor.execute('''INSERT INTO news_feed (title, source, sentiment, sentiment_class, sentiment_explanation) 
                              VALUES (%s, %s, %s, %s, %s)''', 
                           (title, source, sentiment, css_class, explanation))
            articles_added += 1

    # Fetch Video News (Yahoo Finance YouTube RSS Hack) 
    yt_rss_url = "https://www.youtube.com/feeds/videos.xml?channel_id=UCEAZeUIeJs0IjQiqTCdVSIg"
    yt_feed = feedparser.parse(yt_rss_url)

    for entry in yt_feed.entries[:2]: # Grab the top 2 newest videos
        title = entry.title
        source = "Yahoo Finance TV"
        
        video_link = entry.link
        if "v=" in video_link:
            video_id = video_link.split("v=")[1]
            embed_url = f"https://www.youtube.com/embed/{video_id}"
            
            cursor.execute("SELECT id FROM news_feed WHERE title = %s", (title,))
            if not cursor.fetchone():
                # Use FinBERT
                sentiment, css_class, polarity = get_financial_sentiment(title)
                explanation = generate_market_explanation(polarity)

                cursor.execute('''INSERT INTO news_feed (title, source, sentiment, sentiment_class, sentiment_explanation, video_file) 
                                  VALUES (%s, %s, %s, %s, %s, %s)''', 
                               (title, source, sentiment, css_class, explanation, embed_url))
                articles_added += 1

    mysql.connection.commit()
    
    if articles_added > 0:
        flash(f'Successfully fetched {articles_added} live market updates (Text & Video)!', 'success')
    else:
        flash('Database is already up to date. No new articles or videos found.', 'info')
        
    return redirect(url_for('news.news'))