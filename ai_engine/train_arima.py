import pandas as pd
import yfinance as yf
import matplotlib.pyplot as plt
import seaborn as sns
import os
import numpy as np
from statsmodels.tsa.arima.model import ARIMA
from statsmodels.graphics.tsaplots import plot_acf, plot_pacf
from sklearn.metrics import confusion_matrix
import warnings

warnings.filterwarnings("ignore")

# Ensure folders exist
if not os.path.exists('evidence'):
    os.makedirs('evidence')
if not os.path.exists('ai_engine'):
    os.makedirs('ai_engine')

def train_safe_haven_model(ticker_symbol, asset_name, order=(5, 1, 0)):
    print(f" STARTING ARIMA PIPELINE FOR {asset_name} ({ticker_symbol})")

    # DATA COLLECTION
    print(f"[1/6] Fetching 4 years of historical data...")
    data = yf.Ticker(ticker_symbol).history(period="4y")
    df = data[['Close']].copy()
    
    # Save Raw Dataset
    df.to_csv(f'evidence/{asset_name}_raw_dataset.csv')

    # Raw Data Plot
    plt.figure(figsize=(10,5))
    plt.plot(df.index, df['Close'], color='goldenrod')
    plt.title(f'{asset_name} Historical Price (4 Years)')
    plt.xlabel('Date')
    plt.ylabel('Price (USD)')
    plt.grid(True)
    plt.savefig(f'evidence/{asset_name}_raw_data_plot.png')
    plt.close()
    print(f"Saved Raw Data & Plot")

    # TIME-SERIES MATH (ACF/PACF) 
    print(f"[2/6] Generating Autocorrelation ...")
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    plot_acf(df['Close'].dropna(), ax=axes[0], lags=40)
    plot_pacf(df['Close'].dropna(), ax=axes[1], lags=40)
    plt.suptitle(f'{asset_name} Autocorrelation (ACF) & Partial Autocorrelation (PACF)')
    plt.savefig(f'evidence/{asset_name}_acf_pacf.png')
    plt.close()

    # TRAINING THE ARIMA MODEL
    print(f"[3/6] Training ARIMA Model (Order: {order})...")
    model = ARIMA(df['Close'], order=order)
    fitted_model = model.fit()

    # PREDICTIONS & FIT EVIDENCE 
    print(f"[4/6] Evaluating Model Fit...")
    df['Fitted'] = fitted_model.fittedvalues
    df.to_csv(f'evidence/{asset_name}_predicted_dataset.csv')

    plt.figure(figsize=(12, 6))
    plt.plot(df.index, df['Close'], label='Actual Price', color='blue')
    plt.plot(df.index[1:], df['Fitted'][1:], label='ARIMA Fitted Price', color='orange', linestyle='--')
    plt.title(f'{asset_name} ARIMA Model Fit (Actual vs Predicted)')
    plt.xlabel('Date')
    plt.ylabel('Price (USD)')
    plt.legend()
    plt.grid(True)
    plt.savefig(f'evidence/{asset_name}_arima_fit.png')
    plt.close()

    # ADVANCED METRICS (Residuals & Confusion Matrix) 
    print(f"[5/6] Generating Advanced Risk & Directional Evidence...")
    
    # Residuals (Error Distribution)
    residuals = fitted_model.resid[1:]
    plt.figure(figsize=(8, 5))
    sns.histplot(residuals, kde=True, color='purple')
    plt.title(f'{asset_name} ARIMA Error (Residual) Distribution')
    plt.xlabel('Error (Actual - Predicted)')
    plt.ylabel('Frequency')
    plt.grid(True)
    plt.savefig(f'evidence/{asset_name}_arima_residuals.png')
    plt.close()

    # Directional Confusion Matrix
    actual_dir = (df['Close'].diff() > 0).astype(int)[1:]
    pred_dir = (df['Fitted'].diff() > 0).astype(int)[1:]
    
    cm = confusion_matrix(actual_dir, pred_dir)
    plt.figure(figsize=(6,5))
    sns.heatmap(cm, annot=True, fmt='d', cmap='Blues', 
                xticklabels=['Predicted Down', 'Predicted Up'],
                yticklabels=['Actual Down', 'Actual Up'])
    plt.title(f'{asset_name} Directional Accuracy (Confusion Matrix)')
    plt.ylabel('Real World Truth')
    plt.xlabel('AI Prediction')
    plt.savefig(f'evidence/{asset_name}_directional_confusion_matrix.png')
    plt.close()

    # SAVE THE MODEL 
    print(f"[6/6] Saving the trained AI model...")
    model_path = f'ai_engine/{asset_name.lower()}_arima.pkl'
    fitted_model.save(model_path)
    
    print(f" SUCCESS: {asset_name} Pipeline Complete. Model saved as {model_path}\n")

# Run the pipeline for all 3 Safe Haven assets
train_safe_haven_model("GC=F", "Gold", order=(5, 1, 0))
train_safe_haven_model("CL=F", "Oil", order=(5, 1, 0))
train_safe_haven_model("VNQ", "RealEstate", order=(2, 1, 2))