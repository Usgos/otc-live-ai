OTC LIVE AI V5 CANDIDATE
=========================

V4 foundation par safer candidate build. WebSocket OTC ticks -> 1m candles -> pre-entry snapshot -> adaptive model -> CALL/PUT/NO TRADE -> outcome tracking. Automatic broker orders nahi hain.

V5 changes:
- Raw feed parser list/dict dono handle karta hai.
- Duplicate samples clean hote hain.
- Warm-up 240 valid samples.
- Action threshold 60%; warna NO TRADE.
- Data quality checker included.

IMPORTANT: bundled history abhi bhi high-accuracy proof ke liye chhoti hai. 90/95% claim nahi.

Run: pip install -r requirements.txt ; python run_v4.py
Data check: python data_quality.py
