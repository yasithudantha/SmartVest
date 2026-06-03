import numpy as np
import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import seaborn as sns
from sklearn.preprocessing import MinMaxScaler
from sklearn.metrics import confusion_matrix
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
import joblib
import os

if not os.path.exists('evidence'):
    os.makedirs('evidence')

def train_crypto_model(ticker_symbol, coin_name):
    print(f" STARTING PIPELINE FOR {coin_name} ({ticker_symbol})")

    # DATA COLLECTION & EXPORT
    print(f"[1/6] Fetching 4 years of historical data...")
    data = yf.Ticker(ticker_symbol).history(period="4y")
    df = data[['Close']].copy()

    # Save Raw Data Graph & CSV Dataset
    df.to_csv(f'evidence/{coin_name}_raw_dataset.csv')
    print(f"Saved Raw Dataset to evidence/{coin_name}_raw_dataset.csv")

    plt.figure(figsize=(10,5))
    plt.plot(df.index, df['Close'], color='blue')
    plt.title(f'{coin_name} Historical Price (4 Years)')
    plt.xlabel('Date')
    plt.ylabel('Price (USD)')
    plt.grid(True)
    plt.savefig(f'evidence/{coin_name}_raw_data_plot.png')
    plt.close()

    # PREPROCESSING (Scaling & Sequences) 
    print(f"[2/6] Preprocessing and Scaling data for Neural Network...")
    dataset = df.values
    training_data_len = int(np.ceil(len(dataset) * .8))

    scaler = MinMaxScaler(feature_range=(0,1))
    scaled_data = scaler.fit_transform(dataset)
    joblib.dump(scaler, f'ai_engine/{coin_name.lower()}_scaler.pkl')

    train_data = scaled_data[0:int(training_data_len), :]
    x_train, y_train = [], []
    for i in range(60, len(train_data)):
        x_train.append(train_data[i-60:i, 0])
        y_train.append(train_data[i, 0])
        
    x_train, y_train = np.array(x_train), np.array(y_train)
    x_train = np.reshape(x_train, (x_train.shape[0], x_train.shape[1], 1))

    # BUILD THE LSTM NEURAL NETWORK 
    print(f"[3/6] Building the Deep Learning Architecture...")
    model = Sequential()
    model.add(LSTM(units=64, return_sequences=True, input_shape=(x_train.shape[1], 1)))
    model.add(Dropout(0.2))
    model.add(LSTM(units=64, return_sequences=False))
    model.add(Dropout(0.2))
    model.add(Dense(units=32))
    model.add(Dense(units=1))

    model.compile(optimizer='adam', loss='mean_squared_error')

    # TRAINING THE MODEL 
    print(f"[4/6] Training Model (This takes a minute, please wait)...")
    history = model.fit(x_train, y_train, batch_size=32, epochs=20, validation_split=0.1, verbose=1)

    # Save Training Loss Graph
    plt.figure(figsize=(10,5))
    plt.plot(history.history['loss'], label='Training Loss')
    plt.plot(history.history['val_loss'], label='Validation Loss')
    plt.title(f'{coin_name} Model Training Convergence')
    plt.xlabel('Epoch')
    plt.ylabel('Mean Squared Error Loss')
    plt.legend()
    plt.grid(True)
    plt.savefig(f'evidence/{coin_name}_training_loss.png')
    plt.close()

    # EVALUATION & PREDICTIONS
    print(f"[5/6] Evaluating Model on unseen Test Data...")
    test_data = scaled_data[training_data_len - 60: , :]
    x_test = []
    y_test = dataset[training_data_len:, :]
    for i in range(60, len(test_data)):
        x_test.append(test_data[i-60:i, 0])

    x_test = np.array(x_test)
    x_test = np.reshape(x_test, (x_test.shape[0], x_test.shape[1], 1))

    predictions = model.predict(x_test)
    predictions = scaler.inverse_transform(predictions)

    # Compile Final Dataset
    train = df[:training_data_len]
    valid = df[training_data_len:].copy()
    valid['Predictions'] = predictions

    # Save Actual vs Predicted Graph & Final CSV
    valid.to_csv(f'evidence/{coin_name}_predicted_dataset.csv')
    print(f"Saved Post-Pipeline Dataset to evidence/{coin_name}_predicted_dataset.csv")

    plt.figure(figsize=(12,6))
    plt.plot(train['Close'], label='Training Data')
    plt.plot(valid['Close'], label='Actual Price (Test Data)')
    plt.plot(valid['Predictions'], label='LSTM Predicted Price', linestyle='dashed')
    plt.title(f'{coin_name}: Actual vs Predicted Prices')
    plt.xlabel('Date')
    plt.ylabel('Price USD')
    plt.legend()
    plt.grid(True)
    plt.savefig(f'evidence/{coin_name}_actual_vs_predicted.png')
    plt.close()

    # ADVANCED FINANCIAL VISUALIZATIONS 
    print(f"[6/6] Generating Advanced (Confusion Matrix & Residuals)...")
    
    # Residuals (Error) Distribution
    residuals = valid['Close'] - valid['Predictions']
    plt.figure(figsize=(8,5))
    sns.histplot(residuals, kde=True, color='purple')
    plt.title(f'{coin_name} Prediction Error (Residuals) Distribution')
    plt.xlabel('Error in USD (Actual - Predicted)')
    plt.ylabel('Frequency')
    plt.savefig(f'evidence/{coin_name}_error_residuals.png')
    plt.close()

    # 2. Directional Confusion Matrix (Trend Prediction Accuracy)
    valid['Actual_Direction'] = (valid['Close'].diff() > 0).astype(int)
    valid['Predicted_Direction'] = (valid['Predictions'].diff() > 0).astype(int)
    
    # Drop the first NaN row created by .diff()
    valid_clean = valid.dropna()

    cm = confusion_matrix(valid_clean['Actual_Direction'], valid_clean['Predicted_Direction'])
    
    plt.figure(figsize=(6,5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
                xticklabels=['Predicted Down', 'Predicted Up'],
                yticklabels=['Actual Down', 'Actual Up'])
    plt.title(f'{coin_name} Directional Accuracy (Confusion Matrix)')
    plt.ylabel('Real World Truth')
    plt.xlabel('AI Prediction')
    plt.savefig(f'evidence/{coin_name}_directional_confusion_matrix.png')
    plt.close()
    print(f"Saved Confusion Matrix to evidence/{coin_name}_directional_confusion_matrix.png")

    # Save the final brain
    model.save(f'ai_engine/{coin_name.lower()}_lstm.h5')
    print(f"SUCCESS: {coin_name} Pipeline Complete. Model saved!\n")

if not os.path.exists('ai_engine'):
    os.makedirs('ai_engine')

train_crypto_model("BTC-USD", "BTC")
train_crypto_model("ETH-USD", "ETH")