TRUTHGUARD AI - শুরু করার নিয়ম

১) ZIP extract করে D:\TruthGuard-AI ফোল্ডারে রাখুন।
২) VS Code-এ D:\TruthGuard-AI ফোল্ডার Open Folder করুন।
৩) Terminal খুলে চালান:
   venv\Scripts\activate
   (venv না থাকলে: python -m venv venv, তারপর activate করুন)
৪) Packages install:
   python -m pip install -r requirements.txt
৫) Website চালু:
   python app.py
৬) Browser:
   http://127.0.0.1:5000
৭) Backend health check:
   http://127.0.0.1:5000/api/health

গুরুত্বপূর্ণ:
- app.py, requirements.txt এবং train_model.py মূল TruthGuard-AI ফোল্ডারে থাকবে।
- index.html থাকবে templates ফোল্ডারে।
- style.css থাকবে static/css ফোল্ডারে।
- script.js থাকবে static/js ফোল্ডারে।
- এই সংস্করণে Dashboard ও Flask health-check কাজ করে।
- Fake/Real machine-learning prediction, URL extraction, OCR, video transcription,
  login এবং SQLite history এখনো পরবর্তী ধাপে যোগ করতে হবে।
- AI prediction কখনো সত্যতার চূড়ান্ত প্রমাণ নয়; নির্ভরযোগ্য উৎস দিয়ে যাচাই করুন।
