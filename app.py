from flask import Flask, render_template, request, redirect, send_file
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
import sqlite3
import pandas as pd
import shutil
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = "hyundai_secret"

login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = "login"

# -------- USERS (2 PEOPLE LOGIN) --------
users = {
    "admin": {"password": "1234"},
    "staff": {"password": "5678"}
}

class User(UserMixin):
    def __init__(self, id):
        self.id = id

@login_manager.user_loader
def load_user(user_id):
    return User(user_id)

# -------- DATABASE --------
def init_db():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('''
        CREATE TABLE IF NOT EXISTS parts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            part_no TEXT,
            qty INTEGER,
            mrp REAL,
            last_purchase REAL,
            rack TEXT,
            low_stock INTEGER
        )
        ''')
    conn.commit()
    conn.close()

init_db()

# -------- AUTOMATIC BACKUP ON STARTUP --------
def backup_db():
    if os.path.exists('inventory.db'):
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        backup_file = f'backup_inventory_{timestamp}.db'
        shutil.copy('inventory.db', backup_file)
        print(f"Database backed up as {backup_file}")

backup_db()

# -------- LOGIN --------
@app.route('/login', methods=['GET','POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        if username in users and users[username]["password"] == password:
            user = User(username)
            login_user(user)
            return redirect('/')
    return render_template("login.html")

@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect('/login')

# -------- DASHBOARD / INDEX --------
@app.route('/')
@login_required
def index():
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()

    search = request.args.get('search')
    if search:
        c.execute("SELECT * FROM parts WHERE part_no LIKE ?", ('%'+search+'%',))
    else:
        c.execute("SELECT * FROM parts")
    parts = c.fetchall()

    total_value = sum(p[2]*p[3] for p in parts)
    total_profit = sum((p[3]-p[4])*p[2] for p in parts)
    total_parts = len(parts)
    low_stock_count = sum(1 for p in parts if p[2] <= p[6])

    # -------- RACK WISE SUMMARY --------
    rack_summary = {}
    for p in parts:
        rack = p[5]
        qty = p[2]
        if rack in rack_summary:
            rack_summary[rack] += qty
        else:
            rack_summary[rack] = qty

    conn.close()

    return render_template("index.html",
                           parts=parts,
                           total_value=total_value,
                           total_profit=total_profit,
                           total_parts=total_parts,
                           low_stock_count=low_stock_count,
                           rack_summary=rack_summary,
                           role=current_user.id)

# -------- ADD PART --------
@app.route('/add', methods=['POST'])
@login_required
def add():
    data = request.form
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute('''
        INSERT INTO parts (part_no, qty, mrp, last_purchase, rack, low_stock)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', (data['part_no'], data['qty'], data['mrp'],
          data['last_purchase'], data['rack'], data['low_stock']))
    conn.commit()
    conn.close()
    return redirect('/')

# -------- DELETE PART --------
@app.route('/delete/<int:id>')
@login_required
def delete(id):
    if current_user.id != "admin":
        return redirect('/')
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    c.execute("DELETE FROM parts WHERE id=?", (id,))
    conn.commit()
    conn.close()
    return redirect('/')

# -------- EDIT PART --------
@app.route('/edit/<int:id>', methods=['GET','POST'])
@login_required
def edit(id):
    conn = sqlite3.connect('inventory.db')
    c = conn.cursor()
    if request.method == 'POST':
        data = request.form
        c.execute('''
            UPDATE parts
            SET part_no=?, qty=?, mrp=?, last_purchase=?, rack=?, low_stock=?
            WHERE id=?
        ''', (data['part_no'], data['qty'], data['mrp'],
              data['last_purchase'], data['rack'], data['low_stock'], id))
        conn.commit()
        conn.close()
        return redirect('/')
    c.execute("SELECT * FROM parts WHERE id=?", (id,))
    part = c.fetchone()
    conn.close()
    return render_template("edit.html", part=part)

# -------- EXPORT TO EXCEL --------
@app.route('/export')
@login_required
def export():
    conn = sqlite3.connect('inventory.db')
    df = pd.read_sql_query("SELECT * FROM parts", conn)
    conn.close()
    file_path = "inventory_export.xlsx"
    df.to_excel(file_path, index=False)
    return send_file(file_path, as_attachment=True)

# -------- MANUAL BACKUP --------
@app.route('/backup')
@login_required
def backup():
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    backup_file = f'backup_inventory_{timestamp}.db'
    shutil.copy('inventory.db', backup_file)
    return send_file(backup_file, as_attachment=True)

# -------- DAILY STOCK REPORT --------
@app.route('/daily_report')
@login_required
def daily_report():
    conn = sqlite3.connect('inventory.db')
    df = pd.read_sql_query("SELECT part_no, qty, mrp, rack FROM parts", conn)
    df['Total Value'] = df['qty'] * df['mrp']
    conn.close()
    timestamp = datetime.now().strftime('%Y%m%d')
    file_path = f'daily_stock_{timestamp}.xlsx'
    df.to_excel(file_path, index=False)
    return send_file(file_path, as_attachment=True)

if __name__ == '__main__':
    app.run(debug=True)
