from flask import Flask, render_template, request, redirect, url_for, send_from_directory
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime
import os
from sentiment import analyze_sentiment
from models import db, Entry
import matplotlib.pyplot as plt
import pandas as pd

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PLOT_DIR = os.path.join(BASE_DIR, "static", "plots")
os.makedirs(PLOT_DIR, exist_ok=True)

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///' + os.path.join(BASE_DIR, 'wellness.db')
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db.init_app(app)

# Initialize DB
with app.app_context():
    db.create_all()

def generate_trend_plot(entries):
    if not entries:
        return None
    df = pd.DataFrame([{
        'date': e.timestamp.date(),
        'mood': e.mood_score,
        'sentiment': e.sentiment_score
    } for e in entries])
    df_agg = df.groupby('date').mean().reset_index()
    plt.figure(figsize=(8,4))
    plt.plot(df_agg['date'], df_agg['mood'], marker='o', label='Mood Score')
    plt.plot(df_agg['date'], df_agg['sentiment'], marker='x', label='Sentiment Score')
    plt.ylim(0, 10)
    plt.xlabel('Date')
    plt.ylabel('Score (0-10)')
    plt.title('Wellness Trends')
    plt.legend()
    plt.tight_layout()
    fname = os.path.join(PLOT_DIR, f"trend_{int(datetime.now().timestamp())}.png")
    plt.savefig(fname)
    plt.close()
    return os.path.relpath(fname, start=os.path.join(BASE_DIR, 'static'))

def make_recommendations(latest_entries):
    # Basic rules for recommendations
    recs = []
    if not latest_entries:
        return ["Try checking in daily so the app can personalize recommendations."]
    recent = sorted(latest_entries, key=lambda e: e.timestamp, reverse=True)[:7]
    avg_mood = sum(e.mood_score for e in recent)/len(recent)
    avg_sent = sum(e.sentiment_score for e in recent)/len(recent)
    if avg_mood < 4 or avg_sent < 4:
        recs.append("Consider contacting a counselor if you feel persistently low. Here are campus counseling resources.")
        recs.append("Try a 10-minute guided breathing exercise or progressive muscle relaxation.")
        recs.append("Set a small, achievable task for the day — tiny wins help mood.")
    elif avg_mood < 6:
        recs.append("Do a short walk, sunlight and movement can boost mood.")
        recs.append("Try journaling for 5 minutes about one thing you're grateful for.")
    else:
        recs.append("You're doing well! Maintain sleep schedule, social check-ins, and short mindfulness sessions.")
    # personalization by keywords
    recent_text = " ".join(e.note for e in recent).lower()
    if "sleep" in recent_text:
        recs.append("Sleep hygiene tip: avoid screens 30 minutes before bed; keep consistent sleep/wake times.")
    if "stress" in recent_text or "exam" in recent_text:
        recs.append("For exam stress: break study into 25-min focused blocks with 5-min breaks (Pomodoro).")
    return recs

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        name = request.form.get('name') or "Anonymous"
        mood_score = float(request.form.get('mood_score', 5))
        note = request.form.get('note', '')
        sentiment_score = analyze_sentiment(note)
        entry = Entry(name=name, mood_score=mood_score, note=note, sentiment_score=sentiment_score)
        db.session.add(entry)
        db.session.commit()
        return redirect(url_for('dashboard'))
    return render_template('index.html')

@app.route('/dashboard')
def dashboard():
    entries = Entry.query.order_by(Entry.timestamp.asc()).all()
    plot_relpath = generate_trend_plot(entries)
    recommendations = make_recommendations(entries[-14:])  # use last 14 entries
    return render_template('dashboard.html', entries=entries[::-1], plot_relpath=plot_relpath, recommendations=recommendations)

@app.route('/recommendations')
def recommendations_page():
    entries = Entry.query.order_by(Entry.timestamp.desc()).limit(14).all()
    recs = make_recommendations(entries)
    return render_template('recommendations.html', recommendations=recs)

@app.route('/static/plots/<path:filename>')
def custom_static(filename):
    return send_from_directory(PLOT_DIR, filename)

if __name__ == '__main__':
    app.run(debug=True)