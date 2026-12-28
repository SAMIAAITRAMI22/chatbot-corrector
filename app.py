import os
import json
from flask import Flask, render_template, request, jsonify, send_file
import language_tool_python
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv
from io import BytesIO

load_dotenv()  # لتحميل متغيرات البيئة من .env لو كاين

app = Flask(__name__)

# LanguageTool: لو بغيت تستخدم سيرفر خارجي، ضيف الخيارات هنا
# سيبقى محلياً: language_tool_python سيحاول يشغّل language tool داخلياً (كاتلزم Java)
tool = language_tool_python.LanguageTool('fr')  # 'fr' للفرنسية؛ استعملي 'en-US' للإنجليزية أو 'ar' إذا مدعوم

# ---- Helper: توليد تقرير مفصل ----
def generate_report(text, matches):
    report_items = []
    for m in matches:
        item = {
            "message": m.message,
            "replacements": m.replacements,
            "offset": m.offset,
            "length": m.errorLength,
            "context": m.context,
            "sentence": m.context  # language_tool يعطي سياق
        }
        report_items.append(item)
    return report_items

# ---- Endpoint الصفحة الرئيسية ----
@app.route('/')
def index():
    return render_template('index.html')

# ---- Endpoint معالجة النص ----
@app.route('/api/check', methods=['POST'])
def check_text():
    data = request.json or {}
    text = data.get('text', '')
    email_to = data.get('email', None)  # optional

    if not text.strip():
        return jsonify({"error": "Text is empty"}), 400

    # الحصول على المطابقات (الأخطاء)
    matches = tool.check(text)
    corrected = language_tool_python.utils.correct(text, matches)  # تصحيح مقترح
    report = generate_report(text, matches)

    result = {
        "original": text,
        "corrected": corrected,
        "issues_count": len(matches),
        "report": report
    }

    # لو المستخدم طلب إرسال عبر البريد
    if email_to:
        try:
            send_email_with_report(email_to, result)
            result["email_status"] = "sent"
        except Exception as e:
            result["email_status"] = "failed"
            result["email_error"] = str(e)

    return jsonify(result)

# ---- Endpoint لتحميل النص المصحح كملف txt ----
@app.route('/api/download', methods=['POST'])
def download_corrected():
    data = request.json or {}
    corrected = data.get('corrected', '')
    filename = data.get('filename', 'corrected_report.txt')

    if corrected is None:
        return jsonify({"error": "No corrected text provided"}), 400

    bio = BytesIO()
    bio.write(corrected.encode('utf-8'))
    bio.seek(0)
    return send_file(
        bio,
        as_attachment=True,
        download_name=filename,
        mimetype='text/plain'
    )

# ---- دالة لإرسال البريد (SMTP) ----
def send_email_with_report(to_email, result):
    # قراءة إعدادات SMTP من متغيرات البيئة
    SMTP_HOST = os.getenv('SMTP_HOST')
    SMTP_PORT = int(os.getenv('SMTP_PORT', '587'))
    SMTP_USER = os.getenv('SMTP_USER')
    SMTP_PASS = os.getenv('SMTP_PASS')
    FROM_ADDR = os.getenv('FROM_ADDR', SMTP_USER)

    if not (SMTP_HOST and SMTP_USER and SMTP_PASS):
        raise RuntimeError("SMTP settings not configured. Set SMTP_HOST, SMTP_USER, SMTP_PASS in environment.")

    msg = EmailMessage()
    msg['Subject'] = "Correction du compte-rendu"
    msg['From'] = FROM_ADDR
    msg['To'] = to_email

    body = f"""Bonjour,

Voici la correction automatique de votre compte-rendu.

--- Original ---
{result['original']}

--- Corrected ---
{result['corrected']}

Nombre de problèmes détectés: {result['issues_count']}

Détails (extraits):
"""

    for i, item in enumerate(result['report'][:10]):  # نعرض حتى 10 مشاكل في الإيميل
        body += f"\n{i+1}. Message: {item['message']}\n   Replacements: {item['replacements']}\n   Context: {item['context']}\n"

    msg.set_content(body)

    # إرسال عبر SMTP
    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.send_message(msg)

# ---- تشغيل السيرفر ----
if __name__ == '__main__':
    app.run(debug=True, port=5000)
