
import os
import joblib
import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, classification_report

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

fake = pd.read_csv(os.path.join(BASE_DIR, "dataset", "Fake.csv"))
real = pd.read_csv(os.path.join(BASE_DIR, "dataset", "True.csv"))

fake["label"] = 0
real["label"] = 1

data = pd.concat([fake, real], ignore_index=True)

data["title"] = data["title"].fillna("")
data["text"] = data["text"].fillna("")
data["content"] = data["title"] + " " + data["text"]

data = data[["content", "label"]]
data = data[data["content"].str.strip() != ""]
data = data.drop_duplicates(subset=["content"])

print("Total articles:", len(data))

X_train, X_test, y_train, y_test = train_test_split(
    data["content"],
    data["label"],
    test_size=0.2,
    random_state=42,
    stratify=data["label"]
)

model = Pipeline([
    ("tfidf", TfidfVectorizer(
        stop_words="english",
        max_features=50000,
        ngram_range=(1, 2),
        min_df=2
    )),
    ("classifier", LogisticRegression(max_iter=1000))
])

print("Training started...")

model.fit(X_train, y_train)

predictions = model.predict(X_test)

accuracy = accuracy_score(y_test, predictions)

print("\nAccuracy:", round(accuracy * 100, 2), "%")

print(classification_report(
    y_test,
    predictions,
    target_names=["Fake News", "Real News"]
))

os.makedirs(os.path.join(BASE_DIR, "model"), exist_ok=True)

joblib.dump(
    model,
    os.path.join(BASE_DIR, "model", "fake_news_model.pkl")
)

print("\nMODEL TRAINING COMPLETED!")
