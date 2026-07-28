"""
===================================================================
     DEPO VE SESLİ ASİSTAN WEB UYGULAMASI (web_app.py)
===================================================================
Canlı web arayüzü sunan Flask sunucusu.
Mikrofondan alınan sesli komutları LLM motoruna iletir ve
veritabanı değişikliklerini web sayfasında canlı olarak günceller.
===================================================================
"""

import os
from flask import Flask, render_template, request, jsonify
import database as db
import llm_engine

app = Flask(__name__, template_folder='templates', static_folder='static')

# Veritabanını başlat
db.init_db()

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/data', methods=['GET'])
def get_data():
    return jsonify({
        "stocks": db.get_all_stocks(),
        "invoices": db.get_all_invoices(),
        "movements": db.get_all_movements()
    })

@app.route('/api/chat', methods=['POST'])
def chat():
    data = request.get_json() or {}
    command = data.get('command', '').strip()
    
    if not command:
        return jsonify({"success": False, "message": "Boş komut gönderildi."}), 400

    # LLM & Otomatik DB İşleyiciyi Çalıştır
    result = llm_engine.process_ai_command(command)
    return jsonify(result)

@app.route('/api/reset-db', methods=['POST'])
def reset_db():
    db.init_db()
    return jsonify({
        "success": True, 
        "message": "Veritabanı sıfırlandı.",
        "stocks": db.get_all_stocks(),
        "invoices": db.get_all_invoices(),
        "movements": db.get_all_movements()
    })

import sys
if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

if __name__ == '__main__':
    print("\n>>> Depo Sesli Asistan Web Portali Baslatiliyor...")
    print(">>> Tarayicinizda acin: http://127.0.0.1:5000\n")
    app.run(host='127.0.0.1', port=5000, debug=False)

