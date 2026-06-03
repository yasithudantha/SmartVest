import pandas as pd
import numpy as np
import joblib
import matplotlib.pyplot as plt
import seaborn as sns

from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix
from sklearn.preprocessing import StandardScaler
from sklearn.pipeline import Pipeline

# SETUP 
print("Initializing AI Training Sequence...")
np.random.seed(42)

# LOAD DATASET
df = pd.read_csv('evidence/risk/risk_dataset_with_questions.csv')

# MAP ANSWERS TO NUMBERS FOR MODEL TRAINING
answer_reverse_map = {
    'If markets drop 15%, you:': {"Sell everything (Panic)":1, "Wait it out":2, "Buy more (Aggressive)":3},
    'Primary Investment Goal?': {"Safety / Preservation":1, "Steady Growth":2, "Maximum Profit":3},
    'Investment Horizon?': {"Short Term (<2 years)":1, "Medium Term (2-5 years)":2, "Long Term (5+ years)":3},
    'View on Inflation?': {"I fear losing value (Safe)":1, "I want to keep pace":2, "I want to beat inflation significantly":3},
    'Opinion on Crypto?': {"Too risky, never touch it":1, "Maybe a small amount":2, "High potential, I like it":3},
    'Knowledge Level?': {"Beginner":1, "Intermediate":2, "Expert":3},
    'History during crashes?': {"I have sold in panic before":1, "I have never experienced one":2, "I held or bought more":3},
    'Income Stability?': {"Unstable / Freelance":1, "Stable Job":2, "Very Secure / High Savings":3},
    '% of Wealth to Invest?': {"Small (<10%)":1, "Moderate (10-30%)":2, "Significant (>30%)":3},
    'The "Sleep Test"?': {"I worry about money at night":1, "I am sometimes concerned":2, "I sleep fine regardless of markets":3}
}

numeric_df = pd.DataFrame()
for col, mapping in answer_reverse_map.items():
    numeric_df[col] = df[col].map(mapping)

# the risk label
numeric_df['risk_label'] = df['Risk Label']

print("Dataset loaded and mapped to numeric for training:")
print(numeric_df.head())

# SPLIT DATA
X = numeric_df.drop(columns=['risk_label'])
y = numeric_df['risk_label']
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# BUILD PIPELINE
pipeline = Pipeline([
    ('scaler', StandardScaler()),        
    ('classifier', RandomForestClassifier(n_estimators=200, max_depth=10, random_state=42))
])

# TRAIN MODEL
print("\nTraining Neural Decision Trees...")
pipeline.fit(X_train, y_train)

# PREDICTIONS
predictions = pipeline.predict(X_test)
accuracy = accuracy_score(y_test, predictions)
print(f"Model Accuracy: {accuracy * 100:.2f}%")
print("\nClassification Report:\n", classification_report(y_test, predictions))

# SAVE MODEL
joblib.dump(pipeline, 'risk_model.pkl')
print("SUCCESS: AI Brain saved as 'risk_model.pkl'")

# SAVE TRANSFORMED DATA 
X_train_scaled = pd.DataFrame(pipeline.named_steps['scaler'].transform(X_train), columns=X_train.columns)
X_train_scaled['risk_label'] = y_train.values
X_train_scaled.to_csv('risk_dataset_after_pipeline.csv', index=False)
print("Transformed dataset saved as 'risk_dataset_after_pipeline.csv'")

# VISUALIZATIONS

# 1. Risk Label Distribution
plt.figure(figsize=(6,4))
sns.countplot(data=numeric_df, x='risk_label', palette='Set2', hue=None, legend=False)
plt.title('Risk Label Distribution')
plt.savefig('risk_label_distribution.png')
plt.close()

# 2. Confusion Matrix
cm = confusion_matrix(y_test, predictions, labels=['Conservative', 'Moderate', 'Aggressive'])
plt.figure(figsize=(6,5))
sns.heatmap(cm, annot=True, fmt='d', xticklabels=['Conservative', 'Moderate', 'Aggressive'],
            yticklabels=['Conservative', 'Moderate', 'Aggressive'], cmap='Blues')
plt.ylabel('Actual')
plt.xlabel('Predicted')
plt.title('Confusion Matrix')
plt.savefig('confusion_matrix.png')
plt.close()

# 3. Feature Importance
importances = pipeline.named_steps['classifier'].feature_importances_
feature_names = X.columns
feat_df = pd.DataFrame({'feature': feature_names, 'importance': importances}).sort_values(by='importance', ascending=False)

plt.figure(figsize=(8,5))
sns.barplot(x='importance', y='feature', data=feat_df, palette='viridis', hue=None, legend=False)
plt.title('Feature Importance')
plt.savefig('feature_importance.png')
plt.close()

print("All visualizations saved as PNG files.")