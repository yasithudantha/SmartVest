import yfinance as yf
import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, confusion_matrix, classification_report

# FETCH DATA
print("Fetching 10 years of S&P 500 Data...")
df = yf.Ticker("^GSPC").history(period="10y")

# SAVE PURE DATASET
df.to_csv("sp500_raw_dataset.csv")
print("Saved RAW dataset (before pipeline)")

# ADD TECHNICAL INDICATORS
print("Calculating RSI, SMA, and Bollinger Bands...")

# Simple Moving Average (Trend)
df['SMA_50'] = df['Close'].rolling(window=50).mean()
df['SMA_200'] = df['Close'].rolling(window=200).mean()

# Relative Strength Index (RSI)
delta = df['Close'].diff()
gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
rs = gain / loss
df['RSI'] = 100 - (100 / (1 + rs))

# Daily Return
df['Return'] = df['Close'].pct_change()

# Target variable
df['Target'] = np.where(df['Close'].shift(-1) > df['Close'], 1, 0)

# Drop NaNs
df = df.dropna()

# SAVE PROCESSED DATASET
df.to_csv("sp500_processed_dataset.csv")
print("Saved PROCESSED dataset (after pipeline)")

# VISUALIZATION: PRICE + INDICATORS
plt.figure(figsize=(12,6))
plt.plot(df['Close'], label='Close Price')
plt.plot(df['SMA_50'], label='SMA 50')
plt.plot(df['SMA_200'], label='SMA 200')
plt.title("S&P 500 Price with Moving Averages")
plt.legend()
plt.savefig("price_indicators.png")
plt.show()

# TRAIN RANDOM FOREST
print("Training Random Forest on Technical Indicators...")

features = ['SMA_50', 'SMA_200', 'RSI', 'Return']
X = df[features]
y = df['Target']

# Split Data
X_train, X_test, y_train, y_test = train_test_split(
    X, y, test_size=0.2, shuffle=False
)

# TRAIN vs TEST SPLIT VISUALIZATION
plt.figure(figsize=(12,6))
plt.plot(df.index[:len(X_train)], df['Close'][:len(X_train)], label="Train Data")
plt.plot(df.index[len(X_train):], df['Close'][len(X_train):], label="Test Data")
plt.title("Train vs Test Split on Stock Price")
plt.legend()
plt.savefig("train_test_split.png")
plt.show()

# Train Model
model = RandomForestClassifier(
    n_estimators=200,
    min_samples_split=50,
    random_state=42
)
model.fit(X_train, y_train)

# EVALUATE
preds = model.predict(X_test)
acc = accuracy_score(y_test, preds)

print(f"Improved Market Model Accuracy: {acc*100:.2f}%")

# CLASSIFICATION REPORT
print("\nClassification Report:")
print(classification_report(y_test, preds))

# CONFUSION MATRIX
cm = confusion_matrix(y_test, preds)

plt.figure(figsize=(6,4))
sns.heatmap(cm, annot=True, fmt='d', cmap='Blues')
plt.title("Confusion Matrix")
plt.xlabel("Predicted")
plt.ylabel("Actual")
plt.savefig("confusion_matrix.png")
plt.show()

# FEATURE IMPORTANCE
importances = model.feature_importances_

plt.figure(figsize=(8,5))
sns.barplot(x=importances, y=features)
plt.title("Feature Importance")
plt.savefig("feature_importance.png")
plt.show()

# PREDICTION vs ACTUAL
plt.figure(figsize=(12,6))
plt.plot(y_test.values, label='Actual')
plt.plot(preds, label='Predicted', alpha=0.7)
plt.title("Actual vs Predicted Movement")
plt.legend()
plt.savefig("prediction_vs_actual.png")
plt.show()

# SAVE MODEL
joblib.dump(model, 'market_model.pkl')
print("SUCCESS: Upgraded Stock AI saved.")