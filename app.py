from flask import Flask, request, jsonify
from datetime import datetime, timedelta
from threading import Lock
import atexit

app = Flask(__name__)

# ---------------------- البيانات المخزنة في الذاكرة ----------------------
accounts = {}            # {account_str: expiration_datetime}
default_expiration_days = 7
start_time = datetime.now()
lock = Lock()            # لتجنب مشاكل التعدي المتزامن

# ---------------------- دوال مساعدة ----------------------
def uptime():
    return str(datetime.now() - start_time).split('.')[0]  # HH:MM:SS

def cleanup_expired():
    """حذف الحسابات المنتهية صلاحيتها"""
    now = datetime.now()
    with lock:
        expired = [acc for acc, exp in accounts.items() if exp < now]
        for acc in expired:
            del accounts[acc]
        return expired

def add_account(account, days):
    """إضافة حساب واحد مع مدة صلاحية (أيام)"""
    exp = datetime.now() + timedelta(days=days)
    with lock:
        accounts[account] = exp

def delete_account(account):
    """حذف حساب"""
    with lock:
        if account in accounts:
            del accounts[account]
            return True
        return False

def get_account_info(account):
    """استرجاع معلومات حساب معين"""
    exp = accounts.get(account)
    if exp:
        return {
            "account": account,
            "expires_at": exp.isoformat(),
            "remaining_days": (exp - datetime.now()).days
        }
    return None

# ---------------------- نقطة البداية - تعليمات API ----------------------
@app.route('/api', methods=['GET'])
def api_instructions():
    cleanup_expired()  # تحديث الإحصائيات
    stats = {
        "default_expiration_days": default_expiration_days,
        "total_accounts": len(accounts),
        "وقت التشغيل": uptime()
    }
    response = {
        "current_stats": stats,
        "التعليمات": {
            "إضافة_حسابات_متعددة": "GET /api/accounts/add?accounts=123:ABC,456:DEF,789:GHI&days=7",
            "add_single_account": "GET /api/accounts/add?account=123456:ABC123&days=7",
            "cleanup_expired": "GET /api/cleanup",
            "delete_account": "GET /api/accounts/delete?account=123456:ABC123",
            "export_accounts": "GET /api/export",
            "get_all_accounts": "GET /api/accounts",
            "get_single_account": "GET /api/accounts/get?account=123456:ABC123",
            "get_stats": "GET /api/stats",
            "تحديث_تاريخ_الانتهاء": "GET /api/settings/expiration?days=30"
        },
        "الرسالة": "🎯 واجهة برمجة تطبيقات حسابات الضيوف - GET فقط",
        "ملاحظة": "✅ جميع الطلبات تستخدم طريقة GET فقط مع معلمات الاستعلام.",
        "الحالة": "نشط"
    }
    return jsonify(response)

# ---------------------- إدارة الحسابات ----------------------
@app.route('/api/accounts/add', methods=['GET'])
def add_accounts_endpoint():
    days_param = request.args.get('days')
    days = int(days_param) if days_param and days_param.isdigit() else default_expiration_days

    # حالة إضافة حساب واحد
    single_account = request.args.get('account')
    if single_account:
        if single_account in accounts:
            return jsonify({"error": "الحساب موجود مسبقاً"}), 400
        add_account(single_account, days)
        return jsonify({"message": "تمت الإضافة", "account": single_account, "expires_in_days": days})

    # حالة إضافة عدة حسابات (مفصولة بفواصل)
    multiple_accounts = request.args.get('accounts')
    if multiple_accounts:
        acc_list = [acc.strip() for acc in multiple_accounts.split(',') if acc.strip()]
        added = []
        skipped = []
        for acc in acc_list:
            if acc in accounts:
                skipped.append(acc)
            else:
                add_account(acc, days)
                added.append(acc)
        return jsonify({
            "message": "تمت معالجة الحسابات",
            "added": added,
            "skipped (موجود مسبقاً)": skipped,
            "expires_in_days": days
        })

    return jsonify({"error": "يجب توفير account= أو accounts="}), 400

@app.route('/api/accounts/delete', methods=['GET'])
def delete_account_endpoint():
    acc = request.args.get('account')
    if not acc:
        return jsonify({"error": "يجب توفير account="}), 400
    if delete_account(acc):
        return jsonify({"message": "تم الحذف", "account": acc})
    return jsonify({"error": "الحساب غير موجود"}), 404

@app.route('/api/accounts/get', methods=['GET'])
def get_account_endpoint():
    acc = request.args.get('account')
    if not acc:
        return jsonify({"error": "يجب توفير account="}), 400
    info = get_account_info(acc)
    if info:
        return jsonify(info)
    return jsonify({"error": "الحساب غير موجود"}), 404

@app.route('/api/accounts', methods=['GET'])
def get_all_accounts():
    cleanup_expired()
    result = []
    for acc, exp in accounts.items():
        result.append({
            "account": acc,
            "expires_at": exp.isoformat(),
            "remaining_days": (exp - datetime.now()).days
        })
    return jsonify(result)

# ---------------------- عمليات عامة ----------------------
@app.route('/api/cleanup', methods=['GET'])
def cleanup_endpoint():
    removed = cleanup_expired()
    return jsonify({
        "message": "تم تنظيف الحسابات المنتهية",
        "removed_count": len(removed),
        "removed_accounts": removed
    })

@app.route('/api/export', methods=['GET'])
def export_accounts():
    cleanup_expired()
    # تصدير جميع الحسابات مع تفاصيلها
    export_list = []
    for acc, exp in accounts.items():
        export_list.append({
            "account": acc,
            "expires_at": exp.isoformat()
        })
    return jsonify({
        "exported_at": datetime.now().isoformat(),
        "total": len(export_list),
        "accounts": export_list
    })

@app.route('/api/stats', methods=['GET'])
def stats_endpoint():
    cleanup_expired()
    return jsonify({
        "total_accounts": len(accounts),
        "default_expiration_days": default_expiration_days,
        "uptime": uptime(),
        "start_time": start_time.isoformat()
    })

@app.route('/api/settings/expiration', methods=['GET'])
def set_expiration():
    global default_expiration_days
    days_param = request.args.get('days')
    if not days_param or not days_param.isdigit():
        return jsonify({"error": "يجب توفير days= بقيمة رقمية"}), 400
    default_expiration_days = int(days_param)
    return jsonify({
        "message": "تم تحديث مدة الصلاحية الافتراضية",
        "default_expiration_days": default_expiration_days
    })

# ---------------------- تشغيل السيرفر ----------------------
if __name__ == '__main__':
    # بيانات تجريبية بداية
    add_account("123456:ABC123", 7)
    add_account("789:GHI", 5)
    app.run(debug=True, host='0.0.0.0', port=5000)