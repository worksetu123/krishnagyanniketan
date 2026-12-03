"""School Website (Flask + SQLite) - Admission, Fee Ledger, Marks, Gallery, Admin Panel.
Run:  pip install flask   ->   python app.py   ->   http://127.0.0.1:5000
Admin: /login   (default password: admin123 - change with ADMIN_PASSWORD env var)
"""
import os, sqlite3, functools, time
from datetime import timedelta
from datetime import date
from flask import (Flask, g, request, redirect, session, flash, render_template,
                   send_from_directory, send_file, abort, Response)
from jinja2 import DictLoader
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB = os.path.join(BASE, 'school.db')
UP = os.path.join(BASE, 'uploads'); os.makedirs(UP, exist_ok=True)
app = Flask(__name__)
def _secret():
    p = os.path.join(BASE, 'secret.key')
    if not os.path.exists(p): open(p, 'w').write(os.urandom(24).hex())
    return os.environ.get('SECRET_KEY') or open(p).read()
app.secret_key = _secret()
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax', MAX_CONTENT_LENGTH=20 * 1024 * 1024)
FAILS = {}
def blocked():
    ip, now = request.remote_addr, time.time()
    FAILS[ip] = [t for t in FAILS.get(ip, []) if now - t < 600]; return len(FAILS[ip]) >= 8
def fail(): FAILS.setdefault(request.remote_addr, []).append(time.time())
ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'admin123')

SCHEMA = """
create table if not exists settings(k text primary key, v text);
create table if not exists students(id integer primary key, adm_no text unique, name text, father text,
  cls text, roll text, phone text, address text);
create table if not exists admissions(id integer primary key, name text, father text, phone text, cls text,
  dob text, address text, status text default 'Pending', created text default (date('now')));
create table if not exists fees(id integer primary key, student_id integer, date text, kind text,
  head text, amount real, note text);
create table if not exists marks(id integer primary key, student_id integer, exam text, subject text,
  obtained real, total real);
create table if not exists gallery(id integer primary key, title text, file text);
create table if not exists teachers(id integer primary key, name text, subject text, photo text);
create table if not exists notices(id integer primary key, title text, body text, date text default (date('now')));
create table if not exists attendance(id integer primary key, student_id integer, date text, status text, unique(student_id,date));
create table if not exists notifications(id integer primary key, student_id integer, title text, body text, created text default (datetime('now','localtime')));
create table if not exists homework(id integer primary key, cls text, date text, subject text, body text, file text);
create table if not exists timetable(id integer primary key, cls text, day text, period text, subject text, teacher text, time text);
create table if not exists examsched(id integer primary key, cls text, exam text, subject text, date text, time text);
create table if not exists leaves(id integer primary key, student_id integer, from_date text, to_date text, reason text, status text default 'Pending', created text default (date('now')));
create table if not exists books(id integer primary key, title text, author text, copies integer default 1);
create table if not exists issues(id integer primary key, book_id integer, student_id integer, issue_date text, due_date text, return_date text);
create table if not exists transport(id integer primary key, route text, stops text, fee text, driver_phone text);
create table if not exists staff(id integer primary key, name text, role text, phone text, salary real);
create table if not exists staff_users(id integer primary key, full_name text not null, username text unique not null, role text not null check(role in ('munshi','principal')), password_hash text not null, active integer default 1, created text default (datetime('now','localtime')));
create table if not exists salary(id integer primary key, staff_id integer, month text, amount real, date text, note text);
create table if not exists expenses(id integer primary key, date text, head text, amount real, note text);
create table if not exists payreq(id integer primary key, student_id integer, amount real, mode text, ref text, proof text, status text default 'Pending', created text default (date('now')));
create table if not exists classes(id integer primary key, name text unique, teacher text, seats text);
create table if not exists rooms(id integer primary key, block text, room_no text, kind text, capacity integer default 4, fee text, mess_fee text);
create table if not exists vehicles(id integer primary key, number text, kind text, model text, capacity integer, driver text, driver_phone text, license_no text, conductor text, conductor_phone text, insurance_exp text, fitness_exp text, puc_exp text, permit_exp text, status text, note text);
create table if not exists troutes(id integer primary key, name text, vehicle_id integer, stops text, morning_time text, evening_time text, fee text);
create table if not exists vlogs(id integer primary key, vehicle_id integer, date text, kind text, amount real, km text, note text);
create table if not exists history(id integer primary key, ts text default (datetime('now','localtime')), who text, action text, detail text, student_id integer);
create table if not exists banners(id integer primary key, title text, file text);
create table if not exists programs(id integer primary key, title text, body text, photo text);
create table if not exists events(id integer primary key, title text, date text, body text, photo text);
create table if not exists downloads(id integer primary key, title text, file text);
create table if not exists testimonials(id integer primary key, name text, role text, body text);
create table if not exists stats(id integer primary key, label text, value text);
create table if not exists fees_plan(id integer primary key, cls text, head text, amount text);
create table if not exists messages(id integer primary key, name text, phone text, body text, created text default (date('now')));
"""
DEFAULTS = {'name': 'Modern School', 'tagline': 'Inspiring Minds. Shaping Futures.',
            'phone': '9999999999', 'email': 'info@school.com', 'address': 'Your Village, District, State',
            'about': 'Hamara school bachchon ko achhi shiksha aur achhe sanskar deta hai.', 'hero': '', 'color': '#1e3a8a', 'color2': '#f59e0b', 'overlay': '0.5',
            'affiliation': 'Admissions Open', 'whatsapp': '', 'facebook': '', 'instagram': '', 'youtube': '', 'map': '',
            'principal_name': 'Principal', 'principal_msg': 'Hum har bachche ko aage badhne ka mauka dete hain.',
            'mission': 'Hamara lakshya: shiksha, sanskar aur safalta.', 'logo': '', 'principal_photo': '', 'upi_id': '', 'sms_key': '', 'bg3d': 'on', 'bg3d_style': 'school', 'bg3d_speed': 'normal', 'bg3d_density': 'medium', 'bg3d_strength': 'medium', 'bg3d_inner': 'light', 'receipt_prefix': 'KGN'}

# generic tables managed from admin: name -> (title, [(column, label, kind)])
CFG = {
    'students': ('Students / विद्यार्थी', [('adm_no', 'Admission No', 'text'), ('name', 'Name', 'text'),
        ('father', "Father's Name", 'text'), ('cls', 'Class', 'cls'), ('roll', 'Roll No', 'text'),
        ('phone', 'Phone', 'text'), ('address', 'Address', 'text'),
        ('dob', 'Date of Birth', 'date'), ('gender', 'Gender', 'text'), ('mother', "Mother's Name", 'text'), ('blood', 'Blood Group', 'text'), ('photo', 'Photo', 'file')]),
    'teachers': ('Teachers / शिक्षक', [('name', 'Name', 'text'), ('subject', 'Subject', 'text'), ('photo', 'Photo', 'file')]),
    'gallery': ('Gallery / गैलरी', [('title', 'Title', 'text'), ('file', 'Photo', 'file')]),
    'notices': ('Notices / सूचना', [('title', 'Title', 'text'), ('body', 'Details', 'area')]),
    'banners': ('Home Banners / होम बैनर (slideshow)', [('title', 'Title', 'text'), ('file', 'Photo (wide)', 'file')]),
    'programs': ('Programs / कार्यक्रम', [('title', 'Title', 'text'), ('body', 'Details', 'area'), ('photo', 'Photo', 'file')]),
    'events': ('Events / समाचार', [('title', 'Title', 'text'), ('date', 'Date', 'date'), ('body', 'Details', 'area'), ('photo', 'Photo', 'file')]),
    'downloads': ('Downloads (PDF etc.)', [('title', 'Title', 'text'), ('file', 'File', 'file')]),
    'testimonials': ('Parents Reviews / समीक्षा', [('name', 'Name', 'text'), ('role', 'Role', 'text'), ('body', 'Review', 'area')]),
    'stats': ('Home Numbers / आँकड़े', [('label', 'Label', 'text'), ('value', 'Value (e.g. 500+)', 'text')]),
    'fees_plan': ('Fee Structure / फीस विवरण (class-wise)', [('cls', 'Class', 'cls'), ('head', 'Fee Head (Tuition, Computer, Exam...)', 'text'), ('amount', 'Amount ₹', 'num'), ('freq', 'Fee Type', 'sel:Monthly|Quarterly|Half-Yearly|Yearly|One-time')]),
    'homework': ('Homework / गृहकार्य', [('cls', 'Class', 'cls'), ('date', 'Date', 'date'), ('subject', 'Subject', 'text'), ('body', 'Homework', 'area'), ('file', 'File (optional)', 'file')]),
    'timetable': ('Time Table / समय सारणी', [('cls', 'Class', 'cls'), ('day', 'Day (Monday...)', 'text'), ('period', 'Period No', 'text'), ('subject', 'Subject', 'text'), ('teacher', 'Teacher', 'text'), ('time', 'Time', 'text')]),
    'examsched': ('Exam Schedule / परीक्षा तिथि', [('cls', 'Class', 'cls'), ('exam', 'Exam', 'text'), ('subject', 'Subject', 'text'), ('date', 'Date', 'date'), ('time', 'Time', 'text')]),
    'staff': ('Staff / स्टाफ', [('name', 'Name', 'text'), ('role', 'Role', 'text'), ('phone', 'Phone', 'text'), ('salary', 'Monthly Salary', 'text')]),
    'expenses': ('Expenses / खर्च', [('date', 'Date', 'date'), ('head', 'Head', 'text'), ('amount', 'Amount', 'text'), ('note', 'Note', 'text')]),
    'books': ('Library Books / किताबें', [('title', 'Title', 'text'), ('author', 'Author', 'text'), ('copies', 'Copies', 'text')]),
    'classes': ('Classes / कक्षाएँ', [('name', 'Class Name (Nursery, 1, 2...)', 'text'), ('teacher', 'Class Teacher', 'text'), ('seats', 'Seats', 'num')]),
    'rooms': ('Hostel Rooms & Fees / हॉस्टल कमरे', [('block', 'Block / Building', 'text'), ('room_no', 'Room No', 'text'), ('kind', 'For', 'sel:Boys|Girls'), ('capacity', 'Beds', 'num'), ('fee', 'Monthly Rent ₹', 'num'), ('mess_fee', 'Monthly Mess ₹', 'num')]),
    'vehicles': ('Vehicles / गाड़ियाँ', [('number', 'Vehicle No (BR-33-..)', 'text'), ('kind', 'Type', 'sel:Bus|Van|Auto|Car|Tempo'), ('model', 'Make / Model / Year', 'text'), ('capacity', 'Seats', 'num'), ('driver', 'Driver Name', 'text'), ('driver_phone', 'Driver Phone', 'text'), ('license_no', 'Driver Licence No', 'text'), ('conductor', 'Conductor / Helper', 'text'), ('conductor_phone', 'Conductor Phone', 'text'), ('insurance_exp', 'Insurance Expiry', 'date'), ('fitness_exp', 'Fitness Expiry', 'date'), ('puc_exp', 'PUC Expiry', 'date'), ('permit_exp', 'Permit Expiry', 'date'), ('status', 'Status', 'sel:Active|In Repair|Retired'), ('note', 'Note', 'text')]),
    'troutes': ('Bus Routes & Fees / रूट', [('name', 'Route Name', 'text'), ('vehicle_id', 'Vehicle', 'veh'), ('stops', 'Stops with time (ek line mein ek)', 'area'), ('morning_time', 'Morning Start', 'text'), ('evening_time', 'Evening Start', 'text'), ('fee', 'Monthly Fee ₹', 'num')]),
    'vlogs': ('Vehicle Fuel / Service Log', [('vehicle_id', 'Vehicle', 'veh'), ('date', 'Date', 'date'), ('kind', 'Type', 'sel:Fuel|Service|Repair|Tyre|Insurance|PUC|Fitness|Other'), ('amount', 'Amount ₹', 'num'), ('km', 'Km Reading', 'text'), ('note', 'Note', 'text')]),
    'messages': ('Messages / संदेश', [('name', 'Name', 'text'), ('phone', 'Phone', 'text'), ('body', 'Message', 'area')]),
}
def grade(p):
    return 'A+' if p >= 90 else 'A' if p >= 80 else 'B+' if p >= 70 else 'B' if p >= 60 else 'C' if p >= 50 else 'D' if p >= 33 else 'F'

# ---------- database helpers ----------
def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB); g.db.row_factory = sqlite3.Row
    return g.db
@app.teardown_appcontext
def _close(e):
    d = g.pop('db', None)
    if d: d.close()
def q(sql, a=()): return db().execute(sql, a).fetchall()
def one(sql, a=()):
    r = q(sql, a); return r[0] if r else None
def run(sql, a=()):
    c = db().execute(sql, a); db().commit(); return c.lastrowid
def init():
    c = sqlite3.connect(DB); c.executescript(SCHEMA)
    for tbl, col in [('fees', 'mode'), ('students', 'dob'), ('students', 'gender'), ('students', 'mother'), ('students', 'blood'), ('students', 'photo'), ('students', 'section'), ('students', 'disc_pct'), ('students', 'disc_flat'), ('students', 'disc_reason'), ('students', 'room_id'), ('students', 'route_id'), ('students', 'stop'), ('fees_plan', 'freq'), ('fees', 'created')]:
        try: c.execute(f'alter table {tbl} add column {col} text')
        except sqlite3.OperationalError: pass
    for k, v in DEFAULTS.items(): c.execute('insert or ignore into settings values(?,?)', (k, v))
    c.execute("create trigger if not exists fees_ct after insert on fees begin update fees set created=datetime('now','localtime') where id=new.id and created is null; end")
    if not c.execute('select 1 from stats').fetchone():
        c.executemany('insert into stats(label,value) values(?,?)', [('Students', '500+'), ('Teachers', '30+'), ('Years of Excellence', '15+'), ('Board Result', '100%')])
    if not c.execute('select 1 from programs').fetchone():
        c.executemany('insert into programs(title,body) values(?,?)', [('Pre-Primary', 'Nursery se UKG: khel ke saath seekhna.'),
            ('Primary (1-5)', 'Majboot buniyaad: Hindi, English, Maths.'), ('Middle (6-8)', 'Science, Computer aur activities.'), ('Secondary (9-12)', 'Board exam ki behtar taiyari.')])
    if not c.execute('select 1 from classes').fetchone():
        c.executemany('insert into classes(name) values(?)', [(x,) for x in ['Nursery', 'LKG', 'UKG'] + [str(i) for i in range(1, 11)]])
    c.execute("update fees_plan set freq='Monthly' where freq is null or freq=''")
    c.commit(); c.close()
def save_file(field):
    f = request.files.get(field)
    if not f or not f.filename: return ''
    if f.filename.rsplit('.', 1)[-1].lower() not in ('png', 'jpg', 'jpeg', 'gif', 'webp', 'pdf', 'doc', 'docx', 'xls', 'xlsx'): return ''
    name = f'{int(time.time()*1000)}_{secure_filename(f.filename)}'
    f.save(os.path.join(UP, name)); return name

@app.context_processor
def ctx():
    return dict(S={r['k']: r['v'] for r in q('select * from settings')}, admin=session.get('admin'), parent=session.get('parent'), teacher=session.get('teacher'),
                CFG=CFG, money=lambda x: f'₹{x:,.2f}')
TEACHER_PATHS = ('/admin/attendance', '/admin/marks', '/admin/homework', '/admin/leaves', '/admin/attreport')
FINANCE_PATHS = ('/admin/ledger', '/admin/bulk', '/admin/dues', '/admin/payreq', '/admin/feereport', '/admin/search', '/admin/receipt')
PRINCIPAL_VIEW_PATHS = ('/admin', '/admin/ledger', '/admin/feereport', '/admin/search', '/admin/history', '/admin/receipt')
def admin_only(f):
    @functools.wraps(f)
    def w(*a, **k):
        path = request.path
        if session.get('admin'): return f(*a, **k)
        if session.get('teacher') and path.startswith(TEACHER_PATHS): return f(*a, **k)
        role = session.get('staff_role')
        if role == 'munshi' and path.startswith(FINANCE_PATHS): return f(*a, **k)
        if role == 'principal' and path.startswith(PRINCIPAL_VIEW_PATHS): return f(*a, **k)
        if role in ('munshi', 'principal'): abort(403)
        return redirect('/login')
    return w
@app.route('/uploads/<path:n>')
def uploads(n): return send_from_directory(UP, n)

# ---------- public pages ----------
@app.route('/')
def home():
    return render_template('home.html', notices=q('select * from notices order by id desc limit 6'),
        teachers=q('select * from teachers limit 4'), photos=q('select * from gallery order by id desc limit 6'),
        banners=q('select * from banners order by id'), stats=q('select * from stats order by id'),
        programs=q('select * from programs order by id limit 4'), events=q('select * from events order by date desc limit 3'),
        reviews=q('select * from testimonials order by id desc limit 3'))
@app.route('/teachers')
def teachers_page(): return render_template('teachers.html', rows=q('select * from teachers'))
@app.route('/gallery')
def gallery_page(): return render_template('gallery.html', rows=q('select * from gallery order by id desc'))
@app.route('/admission', methods=['GET', 'POST'])
def admission():
    if request.method == 'POST':
        f = request.form
        run('insert into admissions(name,father,phone,cls,dob,address) values(?,?,?,?,?,?)',
            [f[k] for k in ('name', 'father', 'phone', 'cls', 'dob', 'address')])
        flash('Aapka admission form jama ho gaya. School aapse sampark karega. / Form submitted.')
        return redirect('/admission')
    return render_template('admission.html')
@app.route('/results', methods=['GET', 'POST'])
def results():
    data = None
    if request.method == 'POST' and blocked():
        flash('Bahut zyada galat koshish. 10 minute baad try karein.'); return render_template('results.html', data=None)
    if request.method == 'POST':
        s = one('select * from students where adm_no=? and phone=?',
                (request.form['adm_no'].strip(), request.form['phone'].strip()))
        if not s: fail(); flash('Admission No ya Phone galat hai. / Not found.')
        else:
            rows = q('select * from marks where student_id=? order by exam,subject', (s['id'],))
            exams = {}
            for r in rows: exams.setdefault(r['exam'], []).append(r)
            data = (s, exams)
    return render_template('results.html', data=data)

# ---------- login ----------
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        if blocked():
            flash('Bahut zyada galat koshish. 10 minute baad try karein.'); return render_template('login.html')
        role = request.form.get('role', 'admin')
        if role == 'teacher':
            h = one("select v from settings where k='teacher_hash'")
            if h and h['v'] and check_password_hash(h['v'], request.form['password']):
                session['teacher'] = True; log('Login', 'Teacher login'); return redirect('/admin/attendance')
        elif role in ('munshi', 'principal'):
            u = one('select * from staff_users where username=? and role=? and active=1',
                    (request.form.get('username','').strip(), role))
            if u and check_password_hash(u['password_hash'], request.form['password']):
                session['staff_user_id'] = u['id']; session['staff_role'] = role
                session['staff_name'] = u['full_name']; log('Login', f'{role.title()} login')
                return redirect('/admin/ledger' if role == 'munshi' else '/admin')
        elif check_admin(request.form['password']):
            session['admin'] = True; log('Login', 'Admin login'); return redirect('/admin')
        fail(); flash('Galat password / Wrong password')
    return render_template('login.html')
@app.route('/logout')
def logout():
    session.clear(); return redirect('/')

# ---------- admin ----------
@app.route('/admin/admissions')
@admin_only
def admissions():
    return render_template('admissions.html', rows=q('select * from admissions order by id desc'))
@app.post('/admin/admissions/<int:i>/<act>')
@admin_only
def admission_act(i, act):
    a = one('select * from admissions where id=?', (i,))
    if not a: abort(404)
    if act == 'approve' and a['status'] != 'Approved':
        adm_no = next_adm_no()
        try:
            run('insert into students(adm_no,name,father,cls,phone,address,dob) values(?,?,?,?,?,?,?)',
                (adm_no, a['name'], a['father'], a['cls'], a['phone'], a['address'], a['dob']))
        except sqlite3.IntegrityError: pass
        run("update admissions set status='Approved' where id=?", (i,))
        flash(f'Approved. Admission No: {adm_no}')
    elif act == 'reject': run("update admissions set status='Rejected' where id=?", (i,))
    elif act == 'delete': run('delete from admissions where id=?', (i,))
    log(f'Admission {act}', f"{a['name']} ({a['phone']})")
    return redirect('/admin/admissions')

@app.route('/admin/<t>')
@admin_only
def table(t):
    if t not in CFG: abort(404)
    return render_template('table.html', t=t, title=CFG[t][0], fields=CFG[t][1],
                           rows=q(f'select * from {t} order by id desc'))
@app.post('/admin/<t>/add')
@admin_only
def add(t):
    if t not in CFG: abort(404)
    cols = [c for c, _, _ in CFG[t][1]]
    vals = [save_file(c) if k == 'file' else request.form.get(c, '') for c, _, k in CFG[t][1]]
    try: run(f'insert into {t}({",".join(cols)}) values({",".join("?" * len(cols))})', vals)
    except sqlite3.IntegrityError: flash('Ye Admission No pehle se hai / Duplicate')
    log(f'Added to {t}', ', '.join(str(v) for v in vals[:3]))
    return redirect(f'/admin/{t}')
@app.post('/admin/<t>/edit/<int:i>')
@admin_only
def edit(t, i):
    if t not in CFG: abort(404)
    for c, _, k in CFG[t][1]:
        v = save_file(c) if k == 'file' else request.form.get(c)
        if v: run(f'update {t} set {c}=? where id=?', (v, i))
    log(f'Edited {t}', f'id {i}')
    return redirect(f'/admin/{t}')
@app.post('/admin/<t>/del/<int:i>')
@admin_only
def delete(t, i):
    if t not in CFG: abort(404)
    if t == 'students':
        run('delete from fees where student_id=?', (i,)); run('delete from attendance where student_id=?', (i,))
        for tb in ('leaves', 'issues', 'notifications', 'payreq'): run(f'delete from {tb} where student_id=?', (i,)); run('delete from marks where student_id=?', (i,))
    snap = one(f'select * from {t} where id=?', (i,)); log(f'Deleted from {t}', dict(snap) if snap else i, i if t == 'students' else None)
    run(f'delete from {t} where id=?', (i,)); return redirect(f'/admin/{t}')

# fee ledger / billing
@app.route('/admin/ledger')
@admin_only
def ledger_index():
    term = request.args.get('q', '').strip()
    sql = """select s.*, coalesce(sum(case f.kind when 'charge' then f.amount when 'payment' then -f.amount when 'discount' then -f.amount else 0 end),0) bal
                from students s left join fees f on f.student_id=s.id where 1=1"""
    args = []
    if term:
        like = f'%{term}%'
        digits = re.findall(r'\d+', term); rid = int(digits[-1]) if digits else -1
        sql += " and (s.adm_no like ? or s.name like ? or s.father like ? or s.phone like ? or s.roll like ? or exists (select 1 from fees fx where fx.student_id=s.id and fx.kind='payment' and (fx.id=? or fx.note like ?)))"
        args += [like, like, like, like, like, rid, like]
    rows = q(sql + ' group by s.id order by s.cls, s.name limit 500', args)
    return render_template('ledger_index.html', rows=rows, term=term)
@app.route('/admin/ledger/<int:sid>')
@admin_only
def ledger(sid):
    s = one('select * from students where id=?', (sid,))
    if not s: abort(404)
    rows, bal = [], 0
    for r in q('select * from fees where student_id=? order by date,id', (sid,)):
        bal += r['amount'] if r['kind'] == 'charge' else -r['amount']; rows.append((r, bal))
    return render_template('ledger.html', s=s, rows=rows, bal=bal, today=date.today().isoformat(), ps=period_statement(sid))
@app.post('/admin/ledger/<int:sid>/add')
@admin_only
def ledger_add(sid):
    if session.get('staff_role') == 'principal': abort(403)
    f = request.form; st = one('select * from students where id=?', (sid,))
    if not st: abort(404)
    kind = f.get('kind', 'charge'); amt = num(f.get('amount'))
    if kind not in ('charge', 'payment', 'discount') or amt <= 0 or not f.get('date') or not f.get('head','').strip():
        flash('Entry galat hai: date, head aur positive amount zaroori hain.'); return redirect(f'/admin/ledger/{sid}')
    if kind == 'payment' and session.get('staff_role') == 'principal': abort(403)
    rid = run('insert into fees(student_id,date,kind,head,amount,note,mode) values(?,?,?,?,?,?,?)',
              (sid, f['date'], kind, f['head'].strip(), amt, f.get('note','').strip(), f.get('mode', '')))
    log('Fee entry', f"{f['kind']} | {f['head']} | Rs {amt:g} | {rno({'id': rid, 'date': f['date']})} | {f.get('mode', '')}", sid)
    if f.get('notify'):
        st = one('select * from students where id=?', (sid,))
        sms = notify(st, fee_msg(st, f['kind'], f['head'], amt, balance(sid), rid), 'Fee Update')
        flash('Parent ko message bhej diya gaya' + (' (SMS bhi)' if sms else ' (app mein)'))
    if f.get('go') == 'receipt' and f['kind'] == 'payment': return redirect(f'/admin/receipt/{rid}')
    return redirect(f'/admin/ledger/{sid}')
@app.post('/admin/ledger/<int:sid>/del/<int:i>')
@admin_only
def ledger_del(sid, i):
    if session.get('staff_role') == 'principal': abort(403)
    snap = one('select * from fees where id=?', (i,)); log('Fee entry DELETED', dict(snap) if snap else i, sid)
    run('delete from fees where id=?', (i,)); return redirect(f'/admin/ledger/{sid}')
@app.route('/admin/receipt/<int:i>')
@admin_only
def receipt(i):
    f = one('select * from fees where id=?', (i,))
    if not f: abort(404)
    return render_template('receipt.html', **receipt_ctx(f))

# marks
@app.route('/admin/marks')
@admin_only
def marks():
    rows = q("""select m.*, s.name, s.adm_no, s.cls from marks m join students s on s.id=m.student_id
                order by m.id desc limit 200""")
    return render_template('marks.html', rows=rows, students=q('select * from students order by cls,name'))
@app.post('/admin/marks/add')
@admin_only
def marks_add():
    f = request.form; sid = f['student_id']; n = 0
    for sub, ob, tt in zip(f.getlist('subject'), f.getlist('obtained'), f.getlist('total')):
        if sub.strip() and ob != '':
            run('delete from marks where student_id=? and exam=? and subject=?', (sid, f['exam'], sub.strip()))
            run('insert into marks(student_id,exam,subject,obtained,total) values(?,?,?,?,?)',
                (sid, f['exam'], sub.strip(), float(ob), float(tt or 100))); n += 1
    log('Marks saved', f"{f['exam']}: {n} subjects", int(sid)); flash(f'{n} subject save hue / saved'); return redirect('/admin/marks')
@app.post('/admin/marks/del/<int:i>')
@admin_only
def marks_del(i):
    run('delete from marks where id=?', (i,)); return redirect('/admin/marks')

# ---------- extra public pages ----------
PUB = {'programs': 'Programs / कार्यक्रम', 'events': 'Events & News / समाचार', 'downloads': 'Downloads / डाउनलोड',
       'fees_plan': 'Fee Structure / फीस विवरण', 'testimonials': 'Parents Reviews / अभिभावक समीक्षा', 'examsched': 'Exam Schedule / परीक्षा तिथि', 'transport': 'Transport / बस सेवा'}
@app.route('/page/<t>')
def pub(t):
    if t not in PUB: abort(404)
    order = 'cls,date' if t == 'examsched' else 'date desc' if t == 'events' else 'id desc' if t != 'fees_plan' else 'cls,id'
    if t == 'transport': rows = q('select r.*, v.number, v.kind from troutes r left join vehicles v on v.id=r.vehicle_id order by r.name')
    else: rows = q(f'select * from {t} order by {order}')
    return render_template('pub.html', t=t, title=PUB[t], rows=rows, rooms=q('select * from rooms order by block,room_no'), routes=q('select * from troutes order by name'))
@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        run('insert into messages(name,phone,body) values(?,?,?)',
            (request.form['name'], request.form['phone'], request.form['body']))
        flash('Dhanyavaad! Aapka sandesh mil gaya. / Message sent.'); return redirect('/contact')
    return render_template('contact.html')

# ---------- parent portal ----------
def parent_only(f):
    @functools.wraps(f)
    def w(*a, **k):
        if not session.get('parent'): return redirect('/parent/login')
        return f(*a, **k)
    return w
@app.route('/parent/login', methods=['GET', 'POST'])
def parent_login():
    if request.method == 'POST' and blocked():
        flash('Bahut zyada galat koshish. 10 minute baad try karein.'); return render_template('parent_login.html')
    if request.method == 'POST':
        s = one('select * from students where adm_no=? and phone=?',
                (request.form['adm_no'].strip(), request.form['phone'].strip()))
        if s: session['parent'] = s['id']; return redirect('/parent')
        fail(); flash('Admission No ya Phone galat hai. / Wrong details.')
    return render_template('parent_login.html')
@app.route('/parent')
@parent_only
def parent():
    s = one('select * from students where id=?', (session['parent'],))
    if not s: session.pop('parent'); return redirect('/parent/login')
    rows, bal = [], 0
    for r in q('select * from fees where student_id=? order by date,id', (s['id'],)):
        bal += r['amount'] if r['kind'] == 'charge' else -r['amount']; rows.append((r, bal))
    exams = {}
    for r in q('select * from marks where student_id=? order by exam,subject', (s['id'],)):
        exams.setdefault(r['exam'], []).append(r)
    att = {r['status']: r['c'] for r in q('select status,count(*) c from attendance where student_id=? group by status', (s['id'],))}
    tot = sum(att.values())
    pct = round(att.get('P', 0) * 100 / tot, 1) if tot else None
    recent = q('select * from attendance where student_id=? order by date desc limit 15', (s['id'],))
    c = s['cls']
    extra = dict(ps=period_statement(s['id']), tr=(one('select t.*, v.number, v.kind vkind, v.driver, v.driver_phone from troutes t left join vehicles v on v.id=t.vehicle_id where t.id=?', (s['route_id'],)) if s['route_id'] else None), rm=(one('select * from rooms where id=?', (s['room_id'],)) if s['room_id'] else None), pr=q('select * from payreq where student_id=? order by id desc limit 5', (s['id'],)), hw=q('select * from homework where cls=? order by date desc,id desc limit 10', (c,)),
        tt=q("select * from timetable where cls=? order by instr('MonTueWedThuFriSat', substr(day,1,3)), period", (c,)),
        ex=q('select * from examsched where cls=? order by date', (c,)), lv=q('select * from leaves where student_id=? order by id desc limit 10', (s['id'],)),
        bk=q('select b.title,i.issue_date,i.due_date,i.return_date from issues i join books b on b.id=i.book_id where i.student_id=? order by i.id desc limit 10', (s['id'],)))
    return render_template('parent.html', **extra, s=s, rows=rows, bal=bal, exams=exams, att=att, pct=pct, recent=recent, msgs=q('select * from notifications where student_id=? order by id desc limit 20', (s['id'],)), upi=sget('upi_id'),
                           notices=q('select * from notices order by id desc limit 5'))
@app.route('/parent/receipt/<int:i>')
@parent_only
def parent_receipt(i):
    f = one("select * from fees where id=? and student_id=? and kind='payment'", (i, session['parent']))
    if not f: abort(404)
    return render_template('receipt.html', **receipt_ctx(f))

# ---------- admin: attendance ----------
@app.route('/admin/attendance', methods=['GET', 'POST'])
@admin_only
def attendance():
    cls = request.values.get('cls', ''); d = request.values.get('date') or date.today().isoformat()
    classes = class_list()
    students = q('select * from students where cls=? order by roll,name', (cls,)) if cls else []
    if request.method == 'POST':
        for s in students:
            run('insert or replace into attendance(student_id,date,status) values(?,?,?)',
                (s['id'], d, request.form.get(f"s{s['id']}", 'P')))
        log('Attendance saved', f'Class {cls} {d}'); flash('Attendance saved / हाज़िरी सेव हुई'); return redirect(f'/admin/attendance?cls={cls}&date={d}')
    cur = {r['student_id']: r['status'] for r in q('select * from attendance where date=?', (d,))}
    return render_template('attendance.html', classes=classes, students=students, cls=cls, d=d, cur=cur)

# ---------- admin: settings / password / backup ----------
TEXT_KEYS = [('name', 'School Name'), ('tagline', 'Big Headline on Banner'), ('affiliation', 'Board / Affiliation (e.g. CBSE)'),
             ('phone', 'Phone'), ('email', 'Email'), ('address', 'Address'), ('whatsapp', 'WhatsApp number (e.g. 919999999999)'),
             ('facebook', 'Facebook link'), ('instagram', 'Instagram link'), ('youtube', 'YouTube link'),
             ('map', 'Google Map embed link (src of iframe)'), ('upi_id', 'UPI ID for fee payment (e.g. school@upi)'), ('receipt_prefix', 'Receipt Number Prefix (e.g. KGN)'), ('sms_key', 'Fast2SMS API Key (optional - parents ko SMS ke liye)'), ('principal_name', 'Principal Name')]
AREA_KEYS = [('about', 'About School'), ('principal_msg', 'Principal Message'), ('mission', 'Mission / Vision')]
FILE_KEYS = [('logo', 'School Logo'), ('principal_photo', 'Principal Photo'), ('hero', 'Banner photo (used if no slideshow banners)')]
@app.route('/admin/accounts', methods=['GET', 'POST'])
@admin_only
def staff_accounts():
    if not session.get('admin'): abort(403)
    if request.method == 'POST':
        f = request.form; name=f.get('full_name','').strip(); username=f.get('username','').strip().lower()
        role=f.get('role',''); password=f.get('password','')
        if not name or not username or role not in ('munshi','principal') or len(password) < 8:
            flash('Name, username, valid role aur kam-se-kam 8 character password zaroori hai.')
        else:
            try:
                run('insert into staff_users(full_name,username,role,password_hash) values(?,?,?,?)',
                    (name, username, role, generate_password_hash(password)))
                log('Staff account created', f'{role}: {username}'); flash('Separate staff profile create ho gaya.')
            except sqlite3.IntegrityError: flash('Ye username pehle se use ho raha hai.')
        return redirect('/admin/accounts')
    return render_template('accounts.html', rows=q('select id,full_name,username,role,active,created from staff_users order by role,full_name'))
@app.post('/admin/accounts/<int:i>/toggle')
@admin_only
def staff_account_toggle(i):
    if not session.get('admin'): abort(403)
    u=one('select * from staff_users where id=?',(i,))
    if u: run('update staff_users set active=? where id=?',(0 if u['active'] else 1,i))
    return redirect('/admin/accounts')

@app.route('/admin/settings', methods=['GET', 'POST'])
@admin_only
def settings():
    if request.method == 'POST':
        for k, _ in TEXT_KEYS + AREA_KEYS + [('color', ''), ('color2', ''), ('overlay', ''), ('bg3d', ''), ('bg3d_style', ''), ('bg3d_speed', ''), ('bg3d_density', ''), ('bg3d_strength', ''), ('bg3d_inner', '')]:
            run('insert or replace into settings values(?,?)', (k, request.form.get(k, '')))
        for k, _ in FILE_KEYS:
            v = save_file(k)
            if v: run('insert or replace into settings values(?,?)', (k, v))
        tp = request.form.get('new_teacher_password', '').strip()
        if tp: run("insert or replace into settings values('teacher_hash',?)", (generate_password_hash(tp),))
        np = request.form.get('new_password', '').strip()
        if np:
            run("insert or replace into settings values('admin_hash',?)", (generate_password_hash(np),))
        log('Settings changed'); flash('Saved / सेव हो गया'); return redirect('/admin/settings')
    return render_template('settings.html', TEXT=TEXT_KEYS, AREA=AREA_KEYS, FILES=FILE_KEYS)
@app.route('/admin/backup')
@admin_only
def backup(): return send_file(DB, as_attachment=True, download_name='school_backup.db')
def check_admin(p):
    h = one("select v from settings where k='admin_hash'")
    return check_password_hash(h['v'], p) if h and h['v'] else p == ADMIN_PASSWORD

# ---------- fees: messages, bulk, dues, report ----------
def sget(k):
    r = one('select v from settings where k=?', (k,)); return r['v'] if r else ''
def phone10(p): return ''.join(c for c in (p or '') if c.isdigit())[-10:]
def balance(sid):
    return one("select coalesce(sum(case kind when 'charge' then amount else -amount end),0) b from fees where student_id=?", (sid,))['b']
def fee_msg(s, kind, head, amt, bal, rid=None):
    n = sget('name')
    if kind == 'charge': return f"{n}: {s['name']} (Class {s['cls']}) ki {head} fees Rs {amt:g} lagi hai. Kul baaki: Rs {bal:g}."
    if kind == 'payment': return f"{n}: {s['name']} ki {head} fees Rs {amt:g} praapt hui (Receipt #{rid}). Baaki: Rs {bal:g}. Dhanyavaad."
    return f"{n}: {s['name']} ko {head} mein Rs {amt:g} ki chhoot mili. Baaki: Rs {bal:g}."
def due_msg(s, bal): return f"{sget('name')}: {s['name']} ki Rs {bal:g} fees baaki hai. Kripya jald jama karein."
def wa_link(name, phone, bal):
    return f"https://wa.me/91{phone10(phone)}?text=" + quote(f"{sget('name')}: {name} ki Rs {bal:g} fees baaki hai. Kripya jald jama karein.")
def send_sms(key, number, text):
    try:
        urlopen(Request('https://www.fast2sms.com/dev/bulkV2', urlencode({'route': 'q', 'message': text, 'numbers': number, 'flash': '0'}).encode(),
                        {'authorization': key}), timeout=8); return True
    except Exception: return False
def notify(s, text, title='School'):
    """Parent portal inbox mein message + (agar SMS key set hai) SMS. Returns True agar SMS gaya."""
    run('insert into notifications(student_id,title,body) values(?,?,?)', (s['id'], title, text))
    key, ph = sget('sms_key'), phone10(s['phone'])
    return bool(key and ph and send_sms(key, ph, text))
def class_list(): return [r['cls'] for r in q('select distinct cls from students order by cls')]
DUES_SQL = """select s.*, coalesce(sum(case f.kind when 'charge' then f.amount else -f.amount end),0) bal
              from students s left join fees f on f.student_id=s.id"""

@app.route('/admin/dues', methods=['GET', 'POST'])
@admin_only
def dues():
    cls = request.values.get('cls', '')
    rows = q(DUES_SQL + (' where s.cls=?' if cls else '') + ' group by s.id having bal>0 order by s.cls,s.name', (cls,) if cls else ())
    if request.method == 'POST':
        n = sum(1 for r in rows if notify(r, due_msg(r, r['bal']), 'Fee Reminder'))
        flash(f'{len(rows)} parents ko reminder bheja gaya ({n} SMS)'); return redirect(f'/admin/dues?cls={cls}')
    return render_template('dues.html', rows=rows, cls=cls, classes=class_list(), total=sum(r['bal'] for r in rows))

@app.route('/admin/broadcast', methods=['GET', 'POST'])
@admin_only
def broadcast():
    if request.method == 'POST':
        f = request.form
        studs = q('select * from students' + ('' if f['cls'] == 'ALL' else ' where cls=?'), () if f['cls'] == 'ALL' else (f['cls'],))
        sms = sum(1 for st in studs if notify(st, f['body'], f['title'] or 'School Notice'))
        flash(f'{len(studs)} parents ko message gaya ({sms} SMS)'); return redirect('/admin/broadcast')
    return render_template('broadcast.html', classes=class_list())

# ---------- more modules ----------
import csv, io
@app.route('/admin')
@admin_only
def dashboard():
    n = lambda sql, a=(): one(sql, a)['c']
    today = date.today().isoformat()
    st = dict(students=n('select count(*) c from students'), pending=n("select count(*) c from admissions where status='Pending'"),
              collected=n("select coalesce(sum(amount),0) c from fees where kind='payment'"), charged=n("select coalesce(sum(amount),0) c from fees where kind='charge'"), discounts=n("select coalesce(sum(amount),0) c from fees where kind='discount'"),
              expenses=n('select coalesce(sum(amount),0) c from expenses') + n('select coalesce(sum(amount),0) c from vlogs'), salary=n('select coalesce(sum(amount),0) c from salary'),
              leaves=n("select count(*) c from leaves where status='Pending'"), messages=n('select count(*) c from messages'),
              present=n("select count(*) c from attendance where date=? and status='P'", (today,)), absent=n("select count(*) c from attendance where date=? and status='A'", (today,)))
    bd = q("select name,cls from students where dob like ?", ('%' + date.today().strftime('-%m-%d'),))
    st['payreq'] = n("select count(*) c from payreq where status='Pending'"); st['vexp'] = len(expiry_alerts())
    chart = q("select substr(date,1,7) m, sum(amount) t from fees where kind='payment' group by m order by m desc limit 6")[::-1]
    return render_template('dashboard.html', st=st, bd=bd, chart=chart, mx=max([c['t'] for c in chart] or [1]), pwwarn=not one("select v from settings where k='admin_hash'"))

# leaves
@app.post('/parent/leave')
@parent_only
def leave_apply():
    f = request.form
    run('insert into leaves(student_id,from_date,to_date,reason) values(?,?,?,?)', (session['parent'], f['from_date'], f['to_date'], f['reason']))
    flash('Chhutti ki arzi bhej di gayi. / Leave applied.'); return redirect('/parent')
@app.route('/admin/leaves')
@admin_only
def leaves():
    return render_template('leaves.html', rows=q('select l.*, s.name, s.cls from leaves l join students s on s.id=l.student_id order by l.id desc'))
@app.post('/admin/leaves/<int:i>/<act>')
@admin_only
def leave_act(i, act):
    l = one('select * from leaves where id=?', (i,))
    if l and act in ('Approved', 'Rejected'):
        run('update leaves set status=? where id=?', (act, i))
        notify(one('select * from students where id=?', (l['student_id'],)), f"Aapki chhutti ki arzi ({l['from_date']} se {l['to_date']}) {act} ho gayi.", 'Leave')
    return redirect('/admin/leaves')

# library
@app.route('/admin/library')
@admin_only
def library():
    books = q('select b.*, b.copies-(select count(*) from issues i where i.book_id=b.id and i.return_date is null) avail from books b order by title')
    out = q('select i.*, b.title, s.name, s.cls from issues i join books b on b.id=i.book_id join students s on s.id=i.student_id where i.return_date is null order by i.due_date')
    return render_template('library.html', books=books, out=out, students=q('select * from students order by cls,name'), today=date.today().isoformat())
@app.post('/admin/library/issue')
@admin_only
def lib_issue():
    f = request.form; d = date.today()
    run('insert into issues(book_id,student_id,issue_date,due_date) values(?,?,?,?)', (f['book_id'], f['student_id'], d.isoformat(), (d + timedelta(days=int(f['days'] or 14))).isoformat()))
    return redirect('/admin/library')
@app.post('/admin/library/return/<int:i>')
@admin_only
def lib_return(i):
    run('update issues set return_date=? where id=?', (date.today().isoformat(), i)); return redirect('/admin/library')

# salary
@app.route('/admin/salary', methods=['GET', 'POST'])
@admin_only
def salary():
    if request.method == 'POST':
        f = request.form
        run('insert into salary(staff_id,month,amount,date,note) values(?,?,?,?,?)', (f['staff_id'], f['month'], float(f['amount'] or 0), f['date'], f['note']))
        flash('Salary entry saved'); return redirect('/admin/salary')
    return render_template('salary.html', staff=q('select * from staff order by name'), today=date.today().isoformat(),
        rows=q('select y.*, t.name, t.role from salary y join staff t on t.id=y.staff_id order by y.id desc limit 100'))
@app.post('/admin/salary/del/<int:i>')
@admin_only
def salary_del(i):
    run('delete from salary where id=?', (i,)); return redirect('/admin/salary')

# certificates / ID / admit card
@app.route('/admin/cert/<int:sid>')
@admin_only
def cert(sid):
    s = one('select * from students where id=?', (sid,))
    if not s: abort(404)
    t = date.today(); y = t.year if t.month >= 4 else t.year - 1
    return render_template('cert.html', s=s, k=request.args.get('k', 'bonafide'), ex=q('select * from examsched where cls=? order by date', (s['cls'],)),
                           today=t.strftime('%d-%m-%Y'), bal=balance(sid), year=f'{y}-{str(y + 1)[2:]}')

# promote class
@app.route('/admin/promote', methods=['GET', 'POST'])
@admin_only
def promote():
    if request.method == 'POST':
        a, b = request.form['frm'], request.form['to'].strip()
        n = one('select count(*) c from students where cls=?', (a,))['c']
        if b: run('update students set cls=? where cls=?', (b, a)); log('Class promoted', f'{a} -> {b} ({n} students)'); flash(f'Class {a} ke {n} students ab Class {b} mein hain.')
        return redirect('/admin/promote')
    return render_template('promote.html', classes=class_list())

# data export / import
EXPORTS = {'students': 'select * from students', 'admissions': 'select * from admissions', 'attendance': 'select a.*, s.name, s.cls from attendance a join students s on s.id=a.student_id',
           'fees': 'select f.*, s.name, s.cls from fees f join students s on s.id=f.student_id', 'marks': 'select m.*, s.name, s.cls from marks m join students s on s.id=m.student_id'}
@app.route('/admin/export/<t>')
@admin_only
def export(t):
    if t not in EXPORTS: abort(404)
    rows = q(EXPORTS[t]); out = io.StringIO(); w = csv.writer(out)
    if rows: w.writerow(rows[0].keys())
    for r in rows: w.writerow(list(r))
    return Response(out.getvalue().encode('utf-8-sig'), mimetype='text/csv', headers={'Content-Disposition': f'attachment; filename={t}.csv'})
@app.route('/admin/data', methods=['GET', 'POST'])
@admin_only
def data_page():
    if request.method == 'POST' and request.files.get('csv'):
        n = 0
        for r in csv.DictReader(io.StringIO(request.files['csv'].read().decode('utf-8-sig'))):
            try:
                run('insert into students(adm_no,name,father,cls,roll,phone,address) values(?,?,?,?,?,?,?)',
                    [(r.get(k) or '').strip() for k in ('adm_no', 'name', 'father', 'cls', 'roll', 'phone', 'address')]); n += 1
            except sqlite3.IntegrityError: pass
        flash(f'{n} students import hue / imported'); return redirect('/admin/data')
    return render_template('data.html', tables=list(EXPORTS))

# public admission status
@app.route('/admission/status', methods=['GET', 'POST'])
def adm_status():
    rows = q('select * from admissions where phone=? order by id desc', (request.form['phone'].strip(),)) if request.method == 'POST' else None
    return render_template('status.html', rows=rows)

# ---------- payment requests, attendance report, backup ----------
import shutil
@app.post('/parent/pay')
@parent_only
def parent_pay():
    f = request.form; amt = num(f.get('amount')); ref = (f.get('ref') or '').strip()
    if amt <= 0:
        flash('Payment amount sahi bharein.'); return redirect('/parent')
    if ref and one("select id from payreq where student_id=? and ref=? and status!='Rejected'", (session['parent'], ref)):
        flash('Ye transaction reference pehle submit ho chuka hai.'); return redirect('/parent')
    run('insert into payreq(student_id,amount,mode,ref,proof) values(?,?,?,?,?)', (session['parent'], amt, f.get('mode','UPI'), ref, save_file('proof')))
    flash('Payment request bhej di gayi hai. School verification ke baad hi ledger aur receipt update honge.'); return redirect('/parent')
@app.route('/admin/payreq')
@admin_only
def payreq():
    return render_template('payreq.html', rows=q('select p.*, s.name, s.cls, s.adm_no from payreq p join students s on s.id=p.student_id order by p.status!=\'Pending\', p.id desc limit 200'))
@app.post('/admin/payreq/<int:i>/<act>')
@admin_only
def payreq_act(i, act):
    p = one('select * from payreq where id=?', (i,))
    if not p or p['status'] != 'Pending' or act not in ('Approved', 'Rejected'): return redirect('/admin/payreq')
    st = one('select * from students where id=?', (p['student_id'],))
    run('update payreq set status=? where id=?', (act, i)); log(f'Payment request {act}', f"Rs {p['amount']:g} {p['mode']} {p['ref']}", st['id'])
    if act == 'Approved':
        rid = run('insert into fees(student_id,date,kind,head,amount,note,mode) values(?,?,?,?,?,?,?)',
                  (st['id'], date.today().isoformat(), 'payment', 'Fee Payment', p['amount'], 'Ref: ' + (p['ref'] or ''), p['mode']))
        notify(st, fee_msg(st, 'payment', 'Fee', p['amount'], balance(st['id']), rid), 'Payment Confirmed')
        flash(f'Payment approve hui, ledger mein entry ho gayi (Receipt #{rid})')
    else: notify(st, f"Aapki Rs {p['amount']:g} ki payment confirm nahi ho saki. School se sampark karein.", 'Payment Rejected')
    return redirect('/admin/payreq')
@app.route('/admin/attreport')
@admin_only
def attreport():
    cls = request.args.get('cls', ''); month = request.args.get('month') or date.today().strftime('%Y-%m')
    rows = q("""select s.*, coalesce(sum(a.status='P'),0) p, coalesce(sum(a.status='A'),0) ab, coalesce(sum(a.status='L'),0) l from students s
                left join attendance a on a.student_id=s.id and substr(a.date,1,7)=? where s.cls=? group by s.id order by s.roll,s.name""", (month, cls)) if cls else []
    return render_template('attreport.html', rows=rows, cls=cls, month=month, classes=class_list())
def auto_backup():
    d = os.path.join(BASE, 'backups'); os.makedirs(d, exist_ok=True)
    f = os.path.join(d, f"school_{date.today():%Y%m%d}.db")
    if os.path.exists(DB) and not os.path.exists(f): shutil.copy(DB, f)
    for old in sorted(os.listdir(d))[:-14]: os.remove(os.path.join(d, old))

# ---------- classes, students, hostel, transport, fee generation ----------
def num(x):
    try: return float(str(x).replace(',', '').strip() or 0)
    except ValueError: return 0.0
def class_names():
    names = [r['name'] for r in q('select name from classes order by id')]
    for r in q("select distinct cls from students where coalesce(cls,'')!=''"):
        if r['cls'] not in names: names.append(r['cls'])
    return names
def class_list(): return class_names()
def next_adm_no():
    y = str(date.today().year); m = 0
    for r in q('select adm_no from students where adm_no like ?', (y + '%',)):
        try: m = max(m, int(r['adm_no'][len(y):]))
        except ValueError: pass
    return f'{y}{m + 1:04d}'
def expiry_alerts(days=30):
    out, t = [], date.today()
    for v in q('select * from vehicles'):
        for col, label in [('insurance_exp', 'Insurance'), ('fitness_exp', 'Fitness'), ('puc_exp', 'PUC'), ('permit_exp', 'Permit')]:
            if v[col]:
                try: left = (date.fromisoformat(v[col]) - t).days
                except ValueError: continue
                if left <= days: out.append((v['number'], label, v[col], left))
    return sorted(out, key=lambda x: x[3])

# ---- students (full profile with fee settings, hostel, transport)
@app.route('/admin/students')
@admin_only
def students_page():
    cls, flt = request.args.get('cls', ''), request.args.get('f', '')
    sql = ('select s.*, r.block, r.room_no, t.name rname from students s left join rooms r on r.id=s.room_id '
           'left join troutes t on t.id=s.route_id where 1=1')
    args = []
    if cls: sql += ' and s.cls=?'; args.append(cls)
    if flt == 'hostel': sql += ' and s.room_id is not null'
    if flt == 'transport': sql += ' and s.route_id is not null'
    if flt == 'disc': sql += ' and (coalesce(s.disc_pct,0)>0 or coalesce(s.disc_flat,0)>0)'
    return render_template('students.html', rows=q(sql + ' order by s.cls,s.roll,s.name', args), cls=cls, flt=flt)

STU_FIELDS = ['adm_no', 'name', 'father', 'mother', 'phone', 'address', 'dob', 'gender', 'blood', 'cls', 'section', 'roll',
              'disc_pct', 'disc_flat', 'disc_reason', 'stop']
@app.route('/admin/student/<sid>', methods=['GET', 'POST'])
@admin_only
def student_edit(sid):
    s = None if sid == 'new' else one('select * from students where id=?', (sid,))
    if sid != 'new' and not s: abort(404)
    if request.method == 'POST':
        f = request.form
        vals = {k: f.get(k, '').strip() for k in STU_FIELDS}
        vals['room_id'] = f.get('room_id') or None; vals['route_id'] = f.get('route_id') or None
        ph = save_file('photo')
        if ph: vals['photo'] = ph
        if not vals['name']: flash('Naam likhna zaroori hai'); return redirect(request.path)
        if vals['room_id']:
            r = one('select * from rooms where id=?', (vals['room_id'],))
            occ = one('select count(*) c from students where room_id=? and id!=?', (vals['room_id'], s['id'] if s else 0))['c']
            if r and occ >= int(num(r['capacity'])): flash('Ye hostel room full hai'); return redirect(request.path)
        if not vals['adm_no']: vals['adm_no'] = s['adm_no'] if s else next_adm_no()
        try:
            if s:
                run('update students set ' + ','.join(f'{k}=?' for k in vals) + ' where id=?', list(vals.values()) + [s['id']]); i = s['id']
            else:
                i = run('insert into students(' + ','.join(vals) + ') values(' + ','.join('?' * len(vals)) + ')', list(vals.values()))
        except sqlite3.IntegrityError: flash('Ye Admission No pehle se hai'); return redirect(request.path)
        log('Student saved', f"{vals['name']} ({vals['adm_no']})", i); flash('Student save ho gaya'); return redirect(f'/admin/student/{i}')
    rooms = [dict(r, occ=one('select count(*) c from students where room_id=? and id!=?', (r['id'], s['id'] if s else 0))['c'])
             for r in q('select * from rooms order by block,room_no')]
    routes = q('select r.*, v.number from troutes r left join vehicles v on v.id=r.vehicle_id order by r.name')
    return render_template('student_edit.html', s=s, rooms=rooms, routes=routes)

# ---- hostel
@app.route('/admin/hostel')
@admin_only
def hostel():
    rooms = []
    for r in q('select * from rooms order by block,room_no'):
        occ = q('select name, cls from students where room_id=? order by name', (r['id'],))
        rooms.append(dict(r, occ=occ, free=int(num(r['capacity'])) - len(occ)))
    return render_template('hostel.html', rooms=rooms, beds=sum(int(num(r['capacity'])) for r in rooms), used=sum(len(r['occ']) for r in rooms))

# ---- transport
@app.route('/admin/transport')
@admin_only
def transport_hub():
    vs = q('select v.*, (select count(*) from troutes r join students s on s.route_id=r.id where r.vehicle_id=v.id) used from vehicles v order by v.number')
    rs = q('select r.*, v.number, v.capacity, (select count(*) from students s where s.route_id=r.id) used from troutes r left join vehicles v on v.id=r.vehicle_id order by r.name')
    spend = one("select coalesce(sum(amount),0) c from vlogs where date >= date('now','-30 day')")['c']
    return render_template('transport.html', vs=vs, rs=rs, alerts=expiry_alerts(30), spend=spend)
@app.route('/admin/route/<int:i>')
@admin_only
def route_students(i):
    r = one('select r.*, v.number, v.driver, v.driver_phone from troutes r left join vehicles v on v.id=r.vehicle_id where r.id=?', (i,))
    if not r: abort(404)
    return render_template('route.html', r=r, rows=q('select * from students where route_id=? order by stop,name', (i,)))

# ---- fee generation (class plan + hostel + transport - discounts)
def fee_lines(st, freq, host, trans, disc_other):
    lines, base, other = [], 0.0, 0.0
    for p in q('select * from fees_plan where cls=? and freq=? order by id', (st['cls'], freq)):
        a = num(p['amount'])
        if a: lines.append((p['head'], a, 'plan')); base += a
    if host and st['room_id']:
        r = one('select * from rooms where id=?', (st['room_id'],))
        if r:
            for h, a in (('Hostel Rent', num(r['fee'])), ('Hostel Mess', num(r['mess_fee']))):
                if a: lines.append((h, a, 'hostel')); other += a
    if trans and st['route_id']:
        t = one('select * from troutes where id=?', (st['route_id'],))
        if t and num(t['fee']): lines.append((f"Transport ({t['name']})", num(t['fee']), 'transport')); other += num(t['fee'])
    pct = num(st['disc_pct'])
    disc = base * pct / 100 + (other * pct / 100 if disc_other else 0) + num(st['disc_flat'])
    return lines, round(min(disc, base + other), 2)

@app.route('/admin/bulk', methods=['GET', 'POST'])
@admin_only
def bulk():
    f, prev = request.form, None
    if request.method == 'POST':
        cls, freq = f['cls'], f['freq']; period = f['period'].strip() or date.today().strftime('%b %Y')
        if freq not in ('Monthly','Quarterly','Half-Yearly','Yearly','One-time'): abort(400)
        if not f.get('date'): f = request.form.copy(); f['date'] = date.today().isoformat()
        host, trans, dother = 'host' in f and freq == 'Monthly', 'trans' in f and freq == 'Monthly', 'dother' in f
        xh, xa = f.get('xhead', '').strip(), num(f.get('xamt'))
        studs = q('select * from students' + ('' if cls == 'ALL' else ' where cls=?') + ' order by cls,name', () if cls == 'ALL' else (cls,))
        prev = []
        for st in studs:
            lines, disc = fee_lines(st, freq, host, trans, dother)
            if xh and xa: lines.append((xh, xa, 'extra'))
            new = [(f'{h} ({period})', a) for h, a, _ in lines
                   if not one("select 1 x from fees where student_id=? and kind='charge' and head=?", (st['id'], f'{h} ({period})'))]
            dh = f'Discount ({period})'
            gross = sum(a for _, a in new)
            dsc = min(disc, gross) if new and not one("select 1 x from fees where student_id=? and kind='discount' and head=?", (st['id'], dh)) else 0
            if new: prev.append(dict(st=st, new=new, gross=gross, disc=dsc, dh=dh))
        if f.get('go') == 'apply':
            sms = 0
            for p in prev:
                st = p['st']
                for h, a in p['new']:
                    run('insert into fees(student_id,date,kind,head,amount,note,mode) values(?,?,?,?,?,?,?)', (st['id'], f['date'], 'charge', h, a, '', ''))
                if p['disc']:
                    run('insert into fees(student_id,date,kind,head,amount,note,mode) values(?,?,?,?,?,?,?)', (st['id'], f['date'], 'discount', p['dh'], p['disc'], st['disc_reason'] or '', ''))
                if 'notify' in f: sms += notify(st, fee_msg(st, 'charge', period, p['gross'] - p['disc'], balance(st['id'])), 'Fee Update')
            log('Fees generated', f'{cls} | {freq} | {period} | {len(prev)} students')
            flash(f'{len(prev)} students ko fees lag gayi' + (f' (SMS: {sms})' if 'notify' in f else '')); return redirect('/admin/ledger')
    return render_template('bulk.html', classes=class_list(), prev=prev, v=f, today=date.today().isoformat(),
                           tot=(sum(p['gross'] for p in prev), sum(p['disc'] for p in prev)) if prev else None)

# ---------- receipts, month-wise statement, search, history ----------
import re
def log(action, detail='', sid=None):
    who = 'Admin' if session.get('admin') else 'Teacher' if session.get('teacher') else 'Parent' if session.get('parent') else 'Public'
    try: run('insert into history(who,action,detail,student_id) values(?,?,?,?)', (who, action, str(detail)[:500], sid))
    except Exception: pass
def rno(f):
    y = (f['date'] or '')[:4] or str(date.today().year)
    return f"{sget('receipt_prefix') or 'RCPT'}/{y}/{int(f['id']):05d}"
def words(n):
    ones = 'Zero One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen Sixteen Seventeen Eighteen Nineteen'.split()
    tens = '_ _ Twenty Thirty Forty Fifty Sixty Seventy Eighty Ninety'.split()
    if n < 20: return ones[n]
    if n < 100: return tens[n // 10] + (' ' + ones[n % 10] if n % 10 else '')
    if n < 1000: return ones[n // 100] + ' Hundred' + (' ' + words(n % 100) if n % 100 else '')
    for div, name in ((10 ** 7, 'Crore'), (10 ** 5, 'Lakh'), (1000, 'Thousand')):
        if n >= div: return words(n // div) + ' ' + name + (' ' + words(n % div) if n % div else '')
def rupees_words(x):
    r = int(x); p = int(round((x - r) * 100))
    return 'Rupees ' + words(r) + (f' and {words(p)} Paise' if p else '') + ' Only'
def period_of(r):
    m = re.search(r'\(([^()]*)\)\s*$', r['head'] or '')
    if m: return m.group(1)
    try: return date.fromisoformat(r['date']).strftime('%b %Y')
    except (ValueError, TypeError): return 'Other'
def period_statement(sid, upto=None):
    per, order, paid = {}, [], 0.0
    for r in q('select * from fees where student_id=? order by date,id', (sid,)):
        if upto and r['id'] > upto: continue
        if r['kind'] == 'payment': paid += r['amount']; continue
        p = period_of(r)
        if p not in per: per[p] = dict(period=p, fee=0.0, disc=0.0, paid=0.0, due=0.0); order.append(p)
        per[p]['fee' if r['kind'] == 'charge' else 'disc'] += r['amount']
    rem = paid
    for p in order:
        due = per[p]['fee'] - per[p]['disc']; pay = min(rem, max(due, 0)); rem -= pay
        per[p]['paid'] = pay; per[p]['due'] = due - pay
    rows = [per[p] for p in order]
    tot = dict(fee=sum(r['fee'] for r in rows), disc=sum(r['disc'] for r in rows), paid=paid)
    tot['due'] = tot['fee'] - tot['disc'] - paid
    return rows, tot
def receipt_ctx(f):
    s = one('select * from students where id=?', (f['student_id'],))
    ps = period_statement(f['student_id'], f['id'])
    tot = ps[1]
    room = one('select * from rooms where id=?', (s['room_id'],)) if s['room_id'] else None
    route = one('select * from troutes where id=?', (s['route_id'],)) if s['route_id'] else None
    net = tot['fee'] - tot['disc']
    wa = f"https://wa.me/91{phone10(s['phone'])}?text=" + quote(f"{sget('name')}: Receipt {rno(f)} - {s['name']} ki Rs {f['amount']:g} fees mili. Baaki: Rs {max(tot['due'], 0):g}. Dhanyavaad.")
    return dict(f=f, s=s, no=rno(f), ps=ps, tot=tot, prev=tot['paid'] - f['amount'], room=room, route=route,
                pct=round(min(tot['paid'] * 100 / net, 100), 1) if net > 0 else 100, words=rupees_words(f['amount']),
                when=((f['created'] or '')[11:16] if f['created'] else ''), wa=wa)

# ---- global search (adm no / name / phone / receipt no)
@app.route('/admin/search')
@admin_only
def search():
    qx = request.args.get('q', '').strip(); students = receipts = adm = []
    if qx:
        like = f'%{qx}%'; dg = re.findall(r'\d+', qx); rid = int(dg[-1]) if dg else -1
        students = q('select * from students where adm_no like ? or name like ? or father like ? or phone like ? or roll=? order by cls,name limit 60', (like, like, like, like, qx))
        receipts = q("""select f.*, s.name, s.cls, s.adm_no from fees f join students s on s.id=f.student_id
                        where f.kind='payment' and (f.id=? or f.note like ? or s.adm_no=?) order by f.id desc limit 40""", (rid, like, qx))
        adm = q('select * from admissions where name like ? or phone like ? order by id desc limit 20', (like, like))
    return render_template('search.html', qx=qx, students=students, receipts=receipts, adm=adm)

# ---- history / activity log
@app.route('/admin/history')
@admin_only
def history():
    qx, sid, who = request.args.get('q', '').strip(), request.args.get('sid', ''), request.args.get('who', '')
    sql = 'select h.*, s.name sname, s.adm_no from history h left join students s on s.id=h.student_id where 1=1'; a = []
    if sid: sql += ' and h.student_id=?'; a.append(sid)
    if who: sql += ' and h.who=?'; a.append(who)
    if qx: sql += ' and (h.action like ? or h.detail like ? or s.adm_no like ? or s.name like ?)'; a += [f'%{qx}%'] * 4
    return render_template('history.html', rows=q(sql + ' order by h.id desc limit 500', a), qx=qx, who=who, sid=sid)

# ---- fee report + receipt history
@app.route('/admin/feereport')
@admin_only
def feereport():
    a = request.args.get('from') or date.today().replace(day=1).isoformat(); b = request.args.get('to') or date.today().isoformat()
    cls, mode, qx = request.args.get('cls', ''), request.args.get('mode', ''), request.args.get('q', '').strip()
    sql = "select f.*, s.name, s.cls, s.adm_no, s.section from fees f join students s on s.id=f.student_id where f.kind='payment'"; args = []
    if qx:
        like = f'%{qx}%'; dg = re.findall(r'\d+', qx); rid = int(dg[-1]) if dg else -1
        sql += ' and (s.adm_no like ? or s.name like ? or s.father like ? or s.phone like ? or f.note like ? or f.id=?)'; args += [like] * 5 + [rid]
    else: sql += ' and f.date between ? and ?'; args += [a, b]
    if cls: sql += ' and s.cls=?'; args.append(cls)
    if mode: sql += " and coalesce(nullif(f.mode,''),'Cash')=?"; args.append(mode)
    rows = q(sql + ' order by f.date desc, f.id desc limit 500', args)
    grp = lambda key: sorted(((k, sum(r['amount'] for r in rows if key(r) == k)) for k in {key(r) for r in rows}), key=lambda x: x[0])
    return render_template('feereport.html', rows=rows, a=a, b=b, cls=cls, mode=mode, qx=qx, classes=class_list(), total=sum(r['amount'] for r in rows),
                           bymode=grp(lambda r: r['mode'] or 'Cash'), bycls=grp(lambda r: r['cls']), bymonth=grp(lambda r: r['date'][:7]))

# ---------- templates ----------
CSS = """*{box-sizing:border-box}html{scroll-behavior:smooth}body{margin:0;font-family:'Segoe UI',system-ui,sans-serif;color:#1e293b;background:linear-gradient(180deg,#e6ecff,#f6f8fc 45%)}
a{color:var(--c);text-decoration:none}.top{background:#0b1b3f;color:#cbd5e1;font-size:13px;padding:6px 20px;display:flex;flex-wrap:wrap;gap:4px 18px}.top a{color:#fde68a}.top .r{margin-left:auto}
header{background:#fff;display:flex;flex-wrap:wrap;gap:12px;align-items:center;padding:8px 20px;box-shadow:0 2px 12px #0001;position:sticky;top:0;z-index:50}
.logo{display:flex;align-items:center;gap:10px;font-weight:800;font-size:20px;color:var(--c);margin-right:auto}.logo img{height:44px}
.dots{position:relative}.dots summary{list-style:none;cursor:pointer;font-size:30px;font-weight:700;width:44px;height:44px;display:flex;align-items:center;justify-content:center;border-radius:50%}
.dots summary::-webkit-details-marker{display:none}.dots summary:hover,.dots[open] summary{background:#eef2ff}
.menu{position:absolute;right:0;top:50px;background:#fff;border-radius:14px;box-shadow:0 12px 40px #0004;min-width:250px;max-height:78vh;overflow:auto;padding:8px}
.menu a{display:block;padding:9px 14px;color:#1e293b;font-weight:600;border-radius:8px;font-size:14px}.menu a:hover{background:#eef2ff}.menu b{display:block;padding:10px 14px 2px;font-size:11px;color:#64748b;letter-spacing:1px}
.btn,button{background:var(--c);color:#fff;border:0;padding:9px 16px;border-radius:8px;cursor:pointer;font-size:14px;font-weight:600;display:inline-block}
.btn.big{padding:14px 28px;font-size:16px;border-radius:50px;background:var(--c2);color:#111;margin:6px 8px 0 0}.btn.ghost{background:transparent;color:#fff;border:2px solid #fff}
.btn.red,button.red{background:#dc2626}.btn.grn,button.grn{background:#16a34a}.btn.gry,button.gry{background:#64748b}
.hero{position:relative;min-height:580px;display:flex;align-items:center;overflow:hidden;color:#fff}.slides,.slide,.ov{position:absolute;inset:0}
.slide{background-size:cover;background-position:center;opacity:0;transition:opacity 1.5s}.slide.on{opacity:1;animation:kb 9s linear forwards}
.slide.def{background:radial-gradient(circle at 15% 25%,#38bdf866,transparent 40%),radial-gradient(circle at 85% 75%,#f59e0b66,transparent 40%),linear-gradient(135deg,var(--c),#0ea5e9,var(--c));background-size:100% 100%,100% 100%,300% 300%;animation:gm 14s ease infinite}
@keyframes kb{to{transform:scale(1.12)}}@keyframes gm{50%{background-position:0 0,0 0,100% 100%}}
.hc{position:relative;max-width:1150px;margin:auto;padding:40px 24px;width:100%}.hc h1{font-size:clamp(34px,6vw,70px);line-height:1.08;margin:14px 0;text-shadow:0 3px 24px #0009;max-width:780px}
.hc p{font-size:20px;max-width:600px}.tag{background:#ffffff33;backdrop-filter:blur(6px);padding:6px 14px;border-radius:30px;font-size:13px;letter-spacing:1px}
.tick{background:var(--c2);color:#111;display:flex;overflow:hidden;font-weight:600}.tick b{padding:10px 16px;background:#0003;z-index:1}.tick span{white-space:nowrap;padding:10px 0;animation:mq 35s linear infinite}
@keyframes mq{from{transform:translateX(100vw)}to{transform:translateX(-100%)}}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));max-width:1000px;margin:-55px auto 0;position:relative;background:#fff;border-radius:18px;box-shadow:0 12px 40px #0003;padding:24px;gap:10px;text-align:center}
.stats b{display:block;font-size:36px;color:var(--c)}main{max-width:1150px;margin:auto;padding:22px}
h2.sec{text-align:center;font-size:32px;color:var(--c);margin:54px 0 8px}h2.sec:after{content:'';display:block;width:70px;height:4px;background:var(--c2);margin:10px auto 26px;border-radius:4px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px}.card{background:#fff;border-radius:14px;padding:18px;box-shadow:0 2px 12px #0001;transition:.3s}
.grid .card:hover{transform:translateY(-6px);box-shadow:0 14px 30px #0002}.card img,.photo{width:100%;height:180px;object-fit:cover;border-radius:10px;margin-bottom:8px}
.two{display:grid;grid-template-columns:1fr 1fr;gap:30px;align-items:center}@media(max-width:760px){.two{grid-template-columns:1fr}.hero{min-height:480px}}
.ph{width:100%;max-height:380px;object-fit:cover;border-radius:16px}.cta{background:linear-gradient(120deg,var(--c),#0ea5e9);color:#fff;text-align:center;border-radius:18px;padding:44px 20px;margin:54px 0}
input,select,textarea{width:100%;padding:9px;border:1px solid #cbd5e1;border-radius:8px;margin:4px 0 10px;font:inherit}label{font-size:13px;font-weight:600}
table{width:100%;border-collapse:collapse;background:#fff;border-radius:10px;overflow:hidden}th,td{padding:9px 10px;border-bottom:1px solid #e2e8f0;text-align:left;font-size:14px}th{background:#eef2ff}
.flash{background:#dcfce7;border:1px solid #86efac;padding:10px 14px;border-radius:8px;margin-bottom:14px}.scroll{overflow-x:auto}.stat{font-size:28px;font-weight:700}.due{color:#dc2626;font-weight:700}.ok{color:#16a34a;font-weight:700}
form.inline{display:inline}.bar{background:#e2e8f0;border-radius:6px;height:6px;margin-top:4px}.bar i{display:block;height:6px;border-radius:6px;background:var(--c2)}
.tile{display:block;text-align:center;font-weight:700;padding:22px 10px;color:var(--c)}.tile span{display:block;font-size:30px}
footer{background:#0b1b3f;color:#cbd5e1;padding:36px 20px 14px;margin-top:40px}.fg{max-width:1100px;margin:auto;display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:24px}
footer a{color:#e2e8f0;display:block;margin:4px 0}.wa{position:fixed;right:16px;bottom:16px;background:#25d366;color:#fff;width:56px;height:56px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:28px;box-shadow:0 4px 14px #0005;z-index:60}
.rv{opacity:0;transform:translateY(26px);transition:.8s}.rv.in{opacity:1;transform:none}
#bg3d{position:fixed;inset:0;width:100%;height:100%;z-index:0;pointer-events:none;opacity:.7}#h3d{position:absolute;inset:0;width:100%;height:100%;z-index:1;pointer-events:none}main,footer,.stats,.tick{position:relative;z-index:2}.hc{z-index:3}.grid .card,.stats{transform-style:preserve-3d;will-change:transform}
.hs{flex:1;max-width:340px;min-width:170px}.hs input{margin:0;border-radius:30px;padding:9px 14px}.rc{max-width:780px;margin:12px auto;border:2px solid var(--c);padding:14px}.mini td{padding:4px 8px;font-size:13px;border:1px solid #e2e8f0}main h2.sec{text-shadow:0 0 10px #fff,0 0 4px #fff}
@media print{.rc{margin:0 auto 6mm;box-shadow:none;break-inside:avoid;font-size:12px}}
@media print{.top,header,footer,.noprint,.wa{display:none!important}body{background:#fff}.rv{opacity:1;transform:none}}"""

T = {}
T['base.html'] = """<!doctype html><html lang="hi"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="{{S.color}}">
<title>{{S.name}}</title><style>:root{--c:{{S.color}};--c2:{{S.color2}}}""" + CSS + """</style></head><body>{% if S.bg3d != 'off' and (S.bg3d_inner != 'off' or request.path == '/') %}<canvas id="bg3d" data-style="{{S.bg3d_style}}" data-speed="{{S.bg3d_speed}}" data-density="{{S.bg3d_density}}" data-strength="{{S.bg3d_strength}}" data-op="{{ 0.2 if request.path.startswith('/admin') else (0.75 if S.bg3d_inner == 'full' else 0.32) }}"></canvas>{% endif %}
<div class="top"><span>📞 {{S.phone}}</span><span>✉ {{S.email}}</span><span class="r"><a href="/parent/login">👨‍👩‍👧 Parent Login</a></span></div>
<header><a class="logo" href="/">{% if S.logo %}<img src="/uploads/{{S.logo}}">{% else %}🎓{% endif %} {{S.name}}</a>{% if admin %}<form class="hs" action="/admin/search"><input name="q" placeholder="🔍 Adm No / Receipt No / Name" value="{{request.args.get('q','') if request.path=='/admin/search' else ''}}"></form>{% endif %}<a class="btn" href="/admission">Admission</a>
<details class="dots"><summary title="Menu">⋮</summary><div class="menu"><b>MENU</b><a href="/">🏠 Home / होम</a><a href="/#about">ℹ️ About / हमारे बारे में</a>
<a href="/page/programs">📚 Programs / कार्यक्रम</a><a href="/page/events">🎉 Events & News</a><a href="/teachers">👩‍🏫 Teachers / शिक्षक</a><a href="/gallery">🖼️ Gallery / गैलरी</a>
<a href="/page/fees_plan">💰 Fee Structure / फीस</a><a href="/page/downloads">📥 Downloads</a><a href="/page/examsched">🗓️ Exam Schedule</a><a href="/page/transport">🚌 Transport</a><a href="/page/testimonials">⭐ Parents Reviews</a><a href="/admission">📝 Admission / दाखिला</a>
<a href="/results">📊 Result / परिणाम</a><a href="/contact">📞 Contact / संपर्क</a>
{% if parent %}<b>PARENT</b><a href="/parent">👨‍👩‍👧 My Child / मेरा बच्चा</a><a href="/logout">Logout</a>{% elif not admin %}<b>LOGIN</b><a href="/parent/login">👨‍👩‍👧 Parent Login</a><a href="/login">🔐 Admin Login</a>{% endif %}
{% if teacher and not admin %}<b>TEACHER</b><a href="/admin/attendance">✅ Attendance</a><a href="/admin/attreport">📈 Attendance Report</a><a href="/admin/marks">📊 Marks</a><a href="/admin/homework">📚 Homework</a><a href="/admin/leaves">📝 Leaves</a><a href="/logout">🚪 Logout</a>{% endif %}
{% if admin %}<b>ADMIN PANEL</b><a href="/admin">📋 Dashboard</a><a href="/admin/search">🔍 Search</a><a href="/admin/admissions">📝 Admissions</a><a href="/admin/students">🎓 Students</a><a href="/admin/ledger">💰 Fee Ledger</a><a href="/admin/bulk">➕ Generate Fees</a><a href="/admin/dues">⏰ Dues & Reminders</a><a href="/admin/payreq">📲 Payment Requests</a><a href="/admin/feereport">🧾 Fee Report / Receipts</a><a href="/admin/history">📜 History</a><a href="/admin/broadcast">📣 Message Parents</a>
<a href="/admin/attendance">✅ Attendance</a><a href="/admin/attreport">📈 Attendance Report</a><a href="/admin/marks">📊 Marks</a><a href="/admin/banners">🌄 Home Banners</a><a href="/admin/programs">📚 Programs</a><a href="/admin/events">🎉 Events</a>
<a href="/admin/teachers">👩‍🏫 Teachers</a><a href="/admin/gallery">🖼️ Gallery</a><a href="/admin/notices">📢 Notices</a><a href="/admin/downloads">📥 Downloads</a><a href="/admin/testimonials">⭐ Reviews</a>
<a href="/admin/stats">🔢 Home Numbers</a><a href="/admin/fees_plan">💵 Fee Structure</a><a href="/admin/messages">✉️ Messages</a><b>SCHOOL</b><a href="/admin/homework">📚 Homework</a><a href="/admin/timetable">🕒 Time Table</a><a href="/admin/examsched">🗓️ Exam Schedule</a><a href="/admin/leaves">📝 Leaves</a><a href="/admin/library">📖 Library</a><a href="/admin/transport">🚌 Transport</a><a href="/admin/hostel">🏠 Hostel</a><a href="/admin/rooms">🛏️ Hostel Rooms</a><a href="/admin/classes">🏫 Classes</a><a href="/admin/staff">👥 Staff</a><a href="/admin/salary">💵 Salary</a><a href="/admin/expenses">🧾 Expenses</a><a href="/admin/promote">⬆️ Promote Class</a><a href="/admin/data">💾 Data / Export</a><a href="/admin/accounts">👤 Staff Profiles</a><a href="/admin/settings">⚙️ Settings</a><a href="/logout">🚪 Logout</a>{% endif %}{% if session.get('staff_role') %}<b>{{session.get('staff_role')|title}} Profile</b><a href="/logout">🚪 Logout</a>{% endif %}</div></details></header>
{% block hero %}{% endblock %}<main>{% for m in get_flashed_messages() %}<div class="flash">{{m}}</div>{% endfor %}{% block body %}{% endblock %}</main>
<footer><div class="fg"><div><b style="color:#fff;font-size:18px">{{S.name}}</b><p>{{S.tagline}}</p></div><div><b style="color:#fff">Quick Links</b><a href="/admission">Admission</a><a href="/results">Result</a><a href="/parent/login">Parent Login</a><a href="/page/fees_plan">Fee Structure</a></div>
<div><b style="color:#fff">Contact</b><p>{{S.address}}<br>📞 {{S.phone}}<br>✉ {{S.email}}</p>{% if S.facebook %}<a href="{{S.facebook}}">Facebook</a>{% endif %}{% if S.instagram %}<a href="{{S.instagram}}">Instagram</a>{% endif %}{% if S.youtube %}<a href="{{S.youtube}}">YouTube</a>{% endif %}</div></div>
<p style="text-align:center;font-size:13px">© {{S.name}}. All rights reserved.</p></footer>
{% if S.whatsapp %}<a class="wa" href="https://wa.me/{{S.whatsapp}}">💬</a>{% endif %}
<script>var s=document.querySelectorAll('.slide');if(s.length>1){var i=0;setInterval(function(){s[i].classList.remove('on');i=(i+1)%s.length;s[i].classList.add('on')},5500)}
var o=new IntersectionObserver(function(e){e.forEach(function(x){if(x.isIntersecting)x.target.classList.add('in')})});document.querySelectorAll('.rv').forEach(function(x){o.observe(x)});
document.addEventListener('click',function(e){var d=document.querySelector('.dots');if(d&&!d.contains(e.target))d.removeAttribute('open')});document.querySelectorAll('.grid .card,.stats').forEach(function(c){c.addEventListener('mousemove',function(e){var r=c.getBoundingClientRect(),x=(e.clientX-r.left)/r.width-.5,y=(e.clientY-r.top)/r.height-.5;c.style.transform='perspective(700px) rotateY('+(x*9)+'deg) rotateX('+(-y*9)+'deg) translateY(-4px)'});c.addEventListener('mouseleave',function(){c.style.transform=''})});if(location.pathname.indexOf('/admin')==0){
document.querySelectorAll('main table').forEach(function(t){if(t.id=='tb'||t.rows.length<6)return;var i=document.createElement('input');i.className='noprint';i.placeholder='🔍 Search (Adm No / Name / Receipt No)...';
i.onkeydown=function(e){if(e.key=='Enter')e.preventDefault()};
i.oninput=function(){var v=i.value.toLowerCase();Array.prototype.forEach.call(t.rows,function(r,k){if(k==0)return;var x=r.innerText+' '+Array.prototype.map.call(r.querySelectorAll('input,select'),function(e){return e.value}).join(' ');r.style.display=x.toLowerCase().indexOf(v)<0?'none':''})};
var w=t.closest('.scroll')||t;w.parentNode.insertBefore(i,w)});
document.querySelectorAll('select[name=student_id],select[name=staff_id],select[name=book_id]').forEach(function(sel){var o=Array.prototype.slice.call(sel.options),i=document.createElement('input');i.placeholder='🔍 Adm No / Name se khojo';
i.onkeydown=function(e){if(e.key=='Enter')e.preventDefault()};i.oninput=function(){var v=i.value.toLowerCase();sel.innerHTML='';o.forEach(function(x){if(x.text.toLowerCase().indexOf(v)>=0)sel.add(x)})};sel.parentNode.insertBefore(i,sel)})}
</script>{% if S.bg3d != 'off' %}<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script><script>(function(){
if(!window.THREE||(window.matchMedia&&matchMedia('(prefers-reduced-motion: reduce)').matches))return;
var h=document.getElementById('h3d'),b=document.getElementById('bg3d'),cv=h||b;if(!cv)return;if(h&&b)b.remove();
var T=THREE,D=cv.dataset,style=D.style||'school';
var spd={slow:.5,normal:1,fast:1.8}[D.speed]||1,dens={low:.5,medium:1,high:1.6}[D.density]||1,str={soft:.55,medium:.85,bold:1}[D.strength]||.85;
if(D.op)cv.style.opacity=D.op;
var R;try{R=new T.WebGLRenderer({canvas:cv,alpha:true,antialias:true})}catch(e){return}
var mob=innerWidth<700;if(mob)dens*=.6;R.setPixelRatio(Math.min(devicePixelRatio||1,mob?1.2:1.6));
var S=new T.Scene(),C=new T.PerspectiveCamera(55,1,.1,200);C.position.z=18;
S.add(new T.AmbientLight(0xffffff,.85));var L=new T.DirectionalLight(0xffffff,.9);L.position.set(5,8,10);S.add(L);
var L2=new T.PointLight(0xf59e0b,.9,70);L2.position.set(-10,-5,8);S.add(L2);
var cs=getComputedStyle(document.documentElement),c1=cs.getPropertyValue('--c').trim()||'#1e3a8a',c2=cs.getPropertyValue('--c2').trim()||'#f59e0b';
var PAL=[c1,c2,'#38bdf8','#ef4444','#22c55e','#a78bfa'];
function M(col,o){return new T.MeshStandardMaterial({color:col,metalness:.3,roughness:.4,flatShading:true,transparent:true,opacity:(o||1)*str})}
function rnd(a){return (Math.random()-.5)*a}
var items=[],upd=[],i;
function put(o,sc){o.position.set(rnd(34),rnd(20),rnd(14)-2);var s=sc||(.6+Math.random()*.8);o.scale.set(s,s,s);
 o.userData={sp:.2+Math.random()*.6,ph:Math.random()*6.28,rx:rnd(.02),ry:rnd(.02),y:o.position.y};S.add(o);items.push(o);return o}
function book(){var g=new T.Group(),col=PAL[Math.floor(Math.random()*PAL.length)];
 var cov=new T.Mesh(new T.BoxGeometry(1.4,1.9,.5),M(col)),pg=new T.Mesh(new T.BoxGeometry(1.35,1.8,.42),M('#ffffff',.95));pg.position.x=.08;g.add(pg);g.add(cov);return g}
function pencil(){var g=new T.Group(),a=new T.Mesh(new T.CylinderGeometry(.16,.16,2.2,6),M('#facc15')),t=new T.Mesh(new T.ConeGeometry(.16,.5,6),M('#fde68a')),p=new T.Mesh(new T.ConeGeometry(.06,.18,6),M('#334155'));
 t.position.y=1.35;p.position.y=1.6;g.add(a);g.add(t);g.add(p);g.rotation.z=Math.random()*3;return g}
function cap(){var g=new T.Group(),top=new T.Mesh(new T.BoxGeometry(2,.12,2),M('#111827')),base=new T.Mesh(new T.CylinderGeometry(.6,.7,.6,16),M('#1f2937')),tas=new T.Mesh(new T.SphereGeometry(.1,8,8),M(c2));
 top.rotation.y=.785;base.position.y=-.35;tas.position.set(1.3,-.15,0);g.add(top);g.add(base);g.add(tas);return g}
function globe(){var g=new T.Group();g.add(new T.Mesh(new T.SphereGeometry(1,20,14),M('#38bdf8',.9)));
 g.add(new T.Mesh(new T.SphereGeometry(1.04,14,10),new T.MeshBasicMaterial({color:0xffffff,wireframe:true,transparent:true,opacity:.35*str})));
 var r=new T.Mesh(new T.TorusGeometry(1.5,.04,8,40),M(c2));r.rotation.x=1.2;g.add(r);return g}
function shape(k){var r=k%6,g;
 if(r==0)g=new T.IcosahedronGeometry(1,0);else if(r==1)g=new T.TorusGeometry(.9,.3,12,24);else if(r==2)g=new T.BoxGeometry(1.8,1.3,.35);
 else if(r==3)g=new T.OctahedronGeometry(1.1);else if(r==4)g=new T.TorusKnotGeometry(.7,.22,48,8);else g=new T.CylinderGeometry(.18,.18,2.4,10);
 return new T.Mesh(g,M(PAL[k%PAL.length]))}
function stars(n,sp,sz){var g=new T.BufferGeometry(),a=new Float32Array(n*3),k;for(k=0;k<n*3;k++)a[k]=rnd(sp);
 g.setAttribute('position',new T.BufferAttribute(a,3));var p=new T.Points(g,new T.PointsMaterial({color:0xffffff,size:sz||.12,transparent:true,opacity:.7*str}));S.add(p);return p}
var st=stars(Math.round(380*dens),55);
function floaters(){upd.push(function(t){for(var k=0;k<items.length;k++){var q=items[k],u=q.userData;q.rotation.x+=u.rx*spd+.004*spd;q.rotation.y+=u.ry*spd+.006*spd;q.position.y=u.y+Math.sin(t*u.sp*spd+u.ph)*1.2}})}
if(style=='school'){var mk=[book,pencil,cap,globe,book,pencil],N=Math.round(24*dens);for(i=0;i<N;i++)put(mk[i%mk.length](),i%4==3?.9:null);floaters()}
else if(style=='shapes'){var N2=Math.round(28*dens);for(i=0;i<N2;i++)put(shape(i));floaters();
 var gw=new T.Mesh(new T.SphereGeometry(3.2,24,16),new T.MeshBasicMaterial({color:0x38bdf8,wireframe:true,transparent:true,opacity:.25*str}));gw.position.set(9,-1,-4);S.add(gw);upd.push(function(t){gw.rotation.y=t*.15*spd})}
else if(style=='galaxy'){var pn=Math.round(2600*dens),pos=new Float32Array(pn*3),col=new Float32Array(pn*3),ca=new T.Color(c2),cb=new T.Color('#38bdf8'),cc=new T.Color(c1),tmp=new T.Color(),k2,r,an,arm;
 for(k2=0;k2<pn;k2++){r=Math.random()*15;arm=Math.floor(Math.random()*3);an=r*.55+arm*2.094+rnd(.7);pos[k2*3]=Math.cos(an)*r+rnd(1.2);pos[k2*3+1]=rnd(1.4)*(1-r/17);pos[k2*3+2]=Math.sin(an)*r+rnd(1.2);
  tmp.copy(ca).lerp(r<6?cb:cc,Math.min(1,r/12));tmp.lerp(new T.Color('#ffffff'),.25);col[k2*3]=tmp.r;col[k2*3+1]=tmp.g;col[k2*3+2]=tmp.b}
 var gg=new T.BufferGeometry();gg.setAttribute('position',new T.BufferAttribute(pos,3));gg.setAttribute('color',new T.BufferAttribute(col,3));
 var gal=new T.Points(gg,new T.PointsMaterial({size:.14,vertexColors:true,transparent:true,opacity:str,depthWrite:false}));gal.rotation.x=1.15;gal.position.set(4,0,-6);S.add(gal);
 for(i=0;i<3;i++)put(shape(1),.8);for(i=0;i<3;i++)put(globe(),.9);floaters();upd.push(function(t){gal.rotation.z=t*.06*spd})}
else if(style=='globe'){var big=new T.Group();big.add(new T.Mesh(new T.SphereGeometry(5,30,20),new T.MeshStandardMaterial({color:c1,transparent:true,opacity:.45*str,flatShading:true})));
 big.add(new T.Mesh(new T.SphereGeometry(5.1,24,16),new T.MeshBasicMaterial({color:0x7dd3fc,wireframe:true,transparent:true,opacity:.4*str})));big.position.set(7,-1,-4);S.add(big);
 var sats=[];for(i=0;i<4;i++){var rg=new T.Mesh(new T.TorusGeometry(7+i*1.1,.03,8,80),new T.MeshBasicMaterial({color:i%2?0xf59e0b:0x38bdf8,transparent:true,opacity:.6*str}));rg.rotation.x=1.2+i*.35;rg.rotation.y=i*.7;rg.position.copy(big.position);S.add(rg);
  var sp=new T.Mesh(new T.SphereGeometry(.28,12,10),M(PAL[i]));S.add(sp);sats.push({m:sp,r:7+i*1.1,rx:rg.rotation.x,ry:rg.rotation.y,ph:i*1.7,v:.35+i*.1})}
 for(i=0;i<5;i++)put(book(),.8);for(i=0;i<3;i++)put(cap(),.8);floaters();
 upd.push(function(t){big.rotation.y=t*.12*spd;sats.forEach(function(s){var a=t*s.v*spd+s.ph,x=Math.cos(a)*s.r,y=Math.sin(a)*s.r,cx=Math.cos(s.rx),sx=Math.sin(s.rx);
  s.m.position.set(big.position.x+x*Math.cos(s.ry)+y*sx*Math.sin(s.ry),big.position.y+y*cx,big.position.z-x*Math.sin(s.ry)+y*sx*Math.cos(s.ry))})})}
else{var GX=Math.round(56*Math.sqrt(dens)),GZ=GX,wp=new Float32Array(GX*GZ*3),wc=new Float32Array(GX*GZ*3),ix=0,gx,gz,cA=new T.Color(c2),cB=new T.Color('#38bdf8');
 for(gx=0;gx<GX;gx++)for(gz=0;gz<GZ;gz++){wp[ix*3]=(gx-GX/2)*.75;wp[ix*3+1]=0;wp[ix*3+2]=(gz-GZ/2)*.75;wc[ix*3]=cA.r;wc[ix*3+1]=cA.g;wc[ix*3+2]=cA.b;ix++}
 var wg=new T.BufferGeometry(),wat=new T.BufferAttribute(wp,3),cat=new T.BufferAttribute(wc,3);wg.setAttribute('position',wat);wg.setAttribute('color',cat);
 var wv=new T.Points(wg,new T.PointsMaterial({size:.16,vertexColors:true,transparent:true,opacity:str,depthWrite:false}));wv.position.set(0,-6,-4);S.add(wv);
 for(i=0;i<6;i++)put(i%2?globe():shape(i),.8);floaters();var tc=new T.Color();
 upd.push(function(t){var j=0,y,m;for(gx=0;gx<GX;gx++)for(gz=0;gz<GZ;gz++){y=Math.sin(gx*.35+t*spd*1.2)*.9+Math.cos(gz*.3+t*spd)*.9;wp[j*3+1]=y;m=(y+1.8)/3.6;tc.copy(cB).lerp(cA,Math.max(0,Math.min(1,m)));wc[j*3]=tc.r;wc[j*3+1]=tc.g;wc[j*3+2]=tc.b;j++}
  wat.needsUpdate=true;cat.needsUpdate=true})}
var mx=0,my=0,vis=true;addEventListener('pointermove',function(e){mx=e.clientX/innerWidth-.5;my=e.clientY/innerHeight-.5});
function rs(){var w=cv.clientWidth||innerWidth,hh=cv.clientHeight||innerHeight;R.setSize(w,hh,false);C.aspect=w/hh;C.updateProjectionMatrix()}
rs();addEventListener('resize',rs);
if(window.IntersectionObserver)new IntersectionObserver(function(e){vis=e[0].isIntersecting}).observe(cv);
function an2(t){requestAnimationFrame(an2);if(!vis||document.hidden)return;t*=.001;
 for(var k=0;k<upd.length;k++)upd[k](t);st.rotation.y=t*.02*spd;var sy=h?0:scrollY*.002;
 C.position.x+=(mx*5-C.position.x)*.04;C.position.y+=(-my*3-sy-C.position.y)*.04;C.lookAt(0,0,0);R.render(S,C)}
requestAnimationFrame(an2);
})();
</script>{% endif %}</body></html>"""

T['home.html'] = """{% extends 'base.html' %}{% block hero %}<section class="hero"><div class="slides">
{% for b in banners %}<div class="slide{{' on' if loop.first}}" style="background-image:url('/uploads/{{b.file}}')"></div>
{% else %}{% if S.hero %}<div class="slide on" style="background-image:url('/uploads/{{S.hero}}')"></div>{% else %}<div class="slide on def"></div>{% endif %}{% endfor %}</div>
<div class="ov" style="background:linear-gradient(90deg,rgba(0,0,0,{{S.overlay}}),rgba(0,0,0,.05))"></div>{% if S.bg3d != 'off' %}<canvas id="h3d" data-style="{{S.bg3d_style}}" data-speed="{{S.bg3d_speed}}" data-density="{{S.bg3d_density}}" data-strength="{{S.bg3d_strength}}"></canvas>{% endif %}
<div class="hc"><span class="tag">{{S.affiliation}}</span><h1>{{S.tagline}}</h1><p>{{S.name}}</p><a class="btn big" href="/admission">Admission Open / दाखिला शुरू</a>
<a class="btn big ghost" href="/parent/login">Parent Login</a></div></section>
{% if notices %}<div class="tick"><b>📢 NEWS</b><span>{% for n in notices %}{{n.title}} &nbsp;•&nbsp; {% endfor %}</span></div>{% endif %}
<div class="stats rv">{% for x in stats %}<div><b>{{x.value}}</b>{{x.label}}</div>{% endfor %}</div>{% endblock %}
{% block body %}<h2 class="sec" id="about">About Us / हमारे बारे में</h2><div class="two rv"><div><p style="font-size:17px;line-height:1.7">{{S.about}}</p><p>{{S.mission}}</p></div>
<div class="card"><div style="display:flex;gap:14px;align-items:center">{% if S.principal_photo %}<img src="/uploads/{{S.principal_photo}}" style="width:90px;height:90px;border-radius:50%;margin:0">{% endif %}
<div><b>{{S.principal_name}}</b><br><small>Principal / प्रधानाचार्य</small></div></div><p>“{{S.principal_msg}}”</p></div></div>
<h2 class="sec">Why Choose Us / हमें क्यों चुनें</h2><div class="grid rv">{% for i, t, d in [('🏫','Smart Classes','Digital learning'),('🛡️','Safe Campus','CCTV & care'),('👩‍🏫','Expert Teachers','Experienced staff'),('⚽','Sports','Games & fitness'),('📖','Library','Rich book collection'),('🚌','Transport','Safe bus facility')] %}<div class="card" style="text-align:center"><div style="font-size:38px">{{i}}</div><b>{{t}}</b><br>{{d}}</div>{% endfor %}</div>
{% if programs %}<h2 class="sec">Our Programs / कार्यक्रम</h2><div class="grid rv">{% for p in programs %}<div class="card">{% if p.photo %}<img src="/uploads/{{p.photo}}">{% endif %}<b>{{p.title}}</b><p>{{p.body}}</p></div>{% endfor %}</div>{% endif %}
{% if events %}<h2 class="sec">Events / कार्यक्रम</h2><div class="grid rv">{% for e in events %}<div class="card">{% if e.photo %}<img src="/uploads/{{e.photo}}">{% endif %}<small>{{e.date}}</small><br><b>{{e.title}}</b><p>{{e.body}}</p></div>{% endfor %}</div>{% endif %}
{% if teachers %}<h2 class="sec">Our Teachers / शिक्षक</h2><div class="grid rv">{% for t in teachers %}<div class="card" style="text-align:center">{% if t.photo %}<img src="/uploads/{{t.photo}}">{% endif %}<b>{{t.name}}</b><br>{{t.subject}}</div>{% endfor %}</div>{% endif %}
{% if photos %}<h2 class="sec">Gallery / गैलरी</h2><div class="grid rv">{% for p in photos %}<div class="card"><img src="/uploads/{{p.file}}">{{p.title}}</div>{% endfor %}</div><p style="text-align:center"><a class="btn" href="/gallery">See all photos</a></p>{% endif %}
{% if reviews %}<h2 class="sec">Parents Say / अभिभावक क्या कहते हैं</h2><div class="grid rv">{% for r in reviews %}<div class="card">“{{r.body}}”<br><b>— {{r.name}}</b> <small>{{r.role}}</small></div>{% endfor %}</div>{% endif %}
<div class="cta rv"><h2>Admission Open / दाखिला शुरू है</h2><p>Aaj hi apne bachche ka admission karayein.</p><a class="btn big" href="/admission">Apply Now</a><a class="btn big ghost" href="/contact">Contact Us</a></div>
{% if S.map %}<iframe src="{{S.map}}" width="100%" height="320" style="border:0;border-radius:16px" loading="lazy"></iframe>{% endif %}{% endblock %}"""
T['teachers.html'] = """{% extends 'base.html' %}{% block body %}<h2>Teachers / शिक्षक</h2><div class="grid">{% for t in rows %}<div class="card">{% if t.photo %}<img src="/uploads/{{t.photo}}">{% endif %}<b>{{t.name}}</b><br>{{t.subject}}</div>{% endfor %}</div>{% endblock %}"""
T['gallery.html'] = """{% extends 'base.html' %}{% block body %}<h2>Gallery / गैलरी</h2><div class="grid">{% for p in rows %}<div class="card"><img src="/uploads/{{p.file}}"><br>{{p.title}}</div>{% endfor %}</div>{% endblock %}"""
T['admission.html'] = """{% extends 'base.html' %}{% block body %}<h2>Admission Form / दाखिला फॉर्म</h2><form method="post" class="card" style="max-width:560px">
<label>Student Name / बच्चे का नाम</label><input name="name" required><label>Father's Name / पिता का नाम</label><input name="father" required>
<label>Phone / मोबाइल</label><input name="phone" required><label>Class / कक्षा</label><select name="cls" required>{% for c in class_names() %}<option>{{c}}</option>{% endfor %}</select>
<label>Date of Birth / जन्म तिथि</label><input type="date" name="dob" required><label>Address / पता</label><textarea name="address" required></textarea><button>Submit / जमा करें</button> <a href="/admission/status">Status check / स्थिति देखें</a></form>{% endblock %}"""
T['results.html'] = """{% extends 'base.html' %}{% from '_rc.html' import card %}{% block body %}<h2 class="sec">Result / परिणाम</h2><form method="post" class="card noprint" style="max-width:420px;margin:auto">
<label>Admission No</label><input name="adm_no" required><label>Registered Phone</label><input name="phone" required><button>Check / देखें</button></form>
{% if data %}{% set s, exams = data %}<h3>{{s.name}} — Class {{s.cls}} (Adm {{s.adm_no}}) · Father: {{s.father}}</h3>{{ card(exams) }}{% if not exams %}<p>Abhi koi marks nahi daale gaye.</p>{% endif %}
<p class="noprint"><button onclick="print()">🖨️ Print / प्रिंट</button></p>{% endif %}{% endblock %}"""
T['dashboard.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Dashboard</h2><div class="grid"><div class="card">Students<div class="stat">{{st.students}}</div></div>
<div class="card">Pending Admissions<div class="stat"><a href="/admin/admissions">{{st.pending}}</a></div></div><div class="card">Fees Collected<div class="stat ok">{{money(st.collected)}}</div></div>
<div class="card">Fees Due<div class="stat due">{{money(st.charged - st.discounts - st.collected)}}</div></div>
<div class="card">Today Present / Absent<div class="stat">{{st.present}} / {{st.absent}}</div></div><div class="card">Pending Leaves<div class="stat"><a href="/admin/leaves">{{st.leaves}}</a></div></div><div class="card">New Messages (total)<div class="stat"><a href="/admin/messages">{{st.messages}}</a></div></div>
<div class="card">Expenses + Salary<div class="stat due">{{money(st.expenses + st.salary)}}</div></div><div class="card">Net (Collected − Expenses)<div class="stat {{'ok' if st.collected - st.expenses - st.salary >= 0 else 'due'}}">{{money(st.collected - st.expenses - st.salary)}}</div></div></div>
{% if bd %}<div class="card" style="margin-top:14px">🎂 <b>Aaj ka Birthday:</b> {% for b in bd %}{{b.name}} ({{b.cls}}){{', ' if not loop.last}}{% endfor %}</div>{% endif %}<div></div>{% if st.students==0 %}<div class="card" style="margin-bottom:14px"><b>🚀 Shuru kaise karein</b><ol><li><a href="/admin/classes">Classes</a> check karo</li><li><a href="/admin/fees_plan">Fee Structure</a> mein har class ki fees bharo</li><li><a href="/admin/rooms">Hostel Rooms</a> aur <a href="/admin/vehicles">Vehicles</a> / <a href="/admin/troutes">Routes</a> bharo</li><li><a href="/admin/student/new">Students add karo</a> (discount, hostel, bus wahin set hota hai)</li><li><a href="/admin/bulk">Generate Fees</a> se poori class mein fees lagao</li></ol></div>{% endif %}
{% if st.vexp %}<div class="flash" style="background:#fee2e2;border-color:#fca5a5">🚌 {{st.vexp}} gaadi ke document expire ho gaye ya hone wale hain. <a href="/admin/transport">Dekho</a></div>{% endif %}
{% if pwwarn %}<div class="flash" style="background:#fee2e2;border-color:#fca5a5">⚠️ Abhi default password (admin123) chal raha hai. <a href="/admin/settings">Settings</a> mein turant naya password daalo.</div>{% endif %}
{% if st.payreq %}<div class="flash" style="background:#fef9c3;border-color:#fde047">📲 {{st.payreq}} payment request pending hai. <a href="/admin/payreq">Dekho</a></div>{% endif %}
<h3>Fee Collection (last 6 months)</h3><div class="card" style="display:flex;gap:14px;align-items:flex-end;height:190px">{% for c in chart %}<div style="flex:1;text-align:center"><small>{{money(c.t)}}</small><div style="background:var(--c);border-radius:6px 6px 0 0;height:{{ (c.t*110/mx)|int + 4 }}px"></div><small>{{c.m}}</small></div>{% else %}<span>Abhi koi payment nahi.</span>{% endfor %}</div>
<h2 class="sec">Quick Access</h2><div class="grid">
{% for u, i, n in [('admissions','📝','Admissions'),('students','🎓','Students'),('ledger','💰','Fee Ledger'),('bulk','➕','Generate Fees'),('dues','⏰','Dues & Reminders'),('payreq','📲','Payment Requests'),('attreport','📈','Attendance Report'),('feereport','🧾','Fee Report / Receipts'),('history','📜','History'),('search','🔍','Search'),('broadcast','📣','Message Parents'),('attendance','✅','Attendance'),('marks','📊','Marks'),('banners','🌄','Home Banners'),('programs','📚','Programs'),('events','🎉','Events'),('teachers','👩‍🏫','Teachers'),('gallery','🖼️','Gallery'),('notices','📢','Notices'),('downloads','📥','Downloads'),('testimonials','⭐','Reviews'),('stats','🔢','Home Numbers'),('fees_plan','💵','Fee Structure'),('messages','✉️','Messages'),('homework','📚','Homework'),('timetable','🕒','Time Table'),('examsched','🗓️','Exam Schedule'),('leaves','📝','Leaves'),('library','📖','Library'),('transport','🚌','Transport'),('hostel','🏠','Hostel'),('rooms','🛏️','Hostel Rooms'),('classes','🏫','Classes'),('vehicles','🚐','Vehicles'),('troutes','🛣️','Bus Routes'),('vlogs','⛽','Vehicle Log'),('staff','👥','Staff'),('salary','💵','Salary'),('expenses','🧾','Expenses'),('promote','⬆️','Promote Class'),('data','💾','Data / Export'),('accounts','👤','Staff Profiles'),('settings','⚙️','Settings')] %}
<a class="card tile" href="/admin/{{u}}"><span>{{i}}</span>{{n}}</a>{% endfor %}</div>{% endblock %}"""
T['admissions.html'] = """{% extends 'base.html' %}{% block body %}<h2>Admissions</h2><div class="scroll"><table><tr><th>Name</th><th>Father</th><th>Phone</th><th>Class</th><th>DOB</th><th>Date</th><th>Status</th><th></th></tr>
{% for a in rows %}<tr><td>{{a.name}}</td><td>{{a.father}}</td><td>{{a.phone}}</td><td>{{a.cls}}</td><td>{{a.dob}}</td><td>{{a.created}}</td><td>{{a.status}}</td><td>
{% for act, cls in [('approve','grn'),('reject','gry'),('delete','red')] %}<form class="inline" method="post" action="/admin/admissions/{{a.id}}/{{act}}"><button class="{{cls}}">{{act|title}}</button></form> {% endfor %}</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['table.html'] = """{% extends 'base.html' %}{% block body %}
{% macro fld(c, k, val, fm, t) %}{% set v = '' if val is none else val %}{% if k == 'file' %}<input {% if fm %}form="{{fm}}"{% endif %} type="file" name="{{c}}" {% if t != 'downloads' %}accept="image/*"{% endif %}>
{% elif k == 'area' %}<textarea {% if fm %}form="{{fm}}"{% endif %} name="{{c}}" rows="2">{{v}}</textarea>
{% elif k == 'cls' %}<select {% if fm %}form="{{fm}}"{% endif %} name="{{c}}"><option value="">--</option>{% for n in class_names() %}<option {{'selected' if n == v}}>{{n}}</option>{% endfor %}</select>
{% elif k == 'veh' %}<select {% if fm %}form="{{fm}}"{% endif %} name="{{c}}"><option value="">--</option>{% for x in vehicle_list() %}<option value="{{x.id}}" {{'selected' if (x.id|string) == (v|string)}}>{{x.number}}</option>{% endfor %}</select>
{% elif k.startswith('sel:') %}<select {% if fm %}form="{{fm}}"{% endif %} name="{{c}}">{% for o in k[4:].split('|') %}<option {{'selected' if o == v}}>{{o}}</option>{% endfor %}</select>
{% else %}<input {% if fm %}form="{{fm}}"{% endif %} type="{{'date' if k == 'date' else 'number' if k == 'num' else 'text'}}" {% if k == 'num' %}step="any"{% endif %} name="{{c}}" value="{{v}}">{% endif %}{% endmacro %}
<h2 class="sec">{{title}}</h2><form method="post" action="/admin/{{t}}/add" enctype="multipart/form-data" class="card"><b>Add New / नया जोड़ें</b><div class="grid">
{% for c, l, k in fields %}<div><label>{{l}}</label>{{ fld(c, k, '', '', t) }}</div>{% endfor %}</div><button>Add / जोड़ें</button></form><br>
<input class="noprint" placeholder="🔍 Search / खोजें..." oninput="var v=this.value.toLowerCase();document.querySelectorAll('#tb tr.r').forEach(function(r){var t=r.innerText+Array.from(r.querySelectorAll('input,textarea,select')).map(function(i){return i.value}).join(' ');r.style.display=t.toLowerCase().indexOf(v)<0?'none':''})">
<div class="scroll"><table id="tb"><tr>{% for c, l, k in fields %}<th>{{l}}</th>{% endfor %}<th></th></tr>{% for r in rows %}<tr class="r"><form method="post" action="/admin/{{t}}/edit/{{r.id}}" enctype="multipart/form-data" id="f{{r.id}}"></form>
{% for c, l, k in fields %}<td>{% if k == 'file' and r[c] %}{% if r[c].lower().endswith(('.png','.jpg','.jpeg','.gif','.webp')) %}<img src="/uploads/{{r[c]}}" width="70">{% else %}<a href="/uploads/{{r[c]}}">📄 file</a>{% endif %}<br>{% endif %}{{ fld(c, k, r[c], 'f' ~ r.id, t) }}</td>{% endfor %}
<td style="white-space:nowrap"><button form="f{{r.id}}" class="grn">Save</button> {% if t == 'troutes' %}<a class="btn" href="/admin/route/{{r.id}}">Students</a> {% endif %}
<button class="red" formmethod="post" formaction="/admin/{{t}}/del/{{r.id}}" form="f{{r.id}}" onclick="return confirm('Delete?')">Delete</button></td></tr>{% endfor %}</table></div>{% endblock %}"""

T['ledger_index.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Fee Ledger / फीस बही</h2><p class="noprint">{% if session.get('staff_role') != 'principal' %}<a class="btn" href="/admin/bulk">➕ Generate Monthly Fees</a> {% endif %}<a class="btn red" href="/admin/dues">⏰ Dues</a> <a class="btn gry" href="/admin/feereport">🧾 Reports</a></p>
<form method="get" class="card noprint"><label>Search student / receipt: Name, Admission No, Father, Phone, Roll or Receipt No</label><input name="q" value="{{term}}" placeholder="Type and search…"><button>Search Ledger</button> <a class="btn gry" href="/admin/ledger">Clear</a></form>
<div class="scroll"><table><tr><th>Admission No</th><th>Student</th><th>Class</th><th>Parent Phone</th><th>Balance Due</th><th></th></tr>
{% for r in rows %}<tr><td>{{r.adm_no}}</td><td><b>{{r.name}}</b></td><td>{{r.cls}}</td><td>{{r.phone}}</td><td class="{{'due' if r.bal>0 else 'ok'}}">{{money(r.bal)}}</td><td><a class="btn" href="/admin/ledger/{{r.id}}">Open Ledger</a></td></tr>{% else %}<tr><td colspan="6">No matching student / koi record nahi mila.</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['ledger.html'] = """{% extends 'base.html' %}{% from '_ps.html' import pstate %}{% block body %}<h2>Ledger: {{s.name}} (Class {{s.cls}}, Adm {{s.adm_no}})</h2>
<h3>📅 Month-wise Fee / माहवार हिसाब</h3>{{ pstate(ps) }}<br>{% if session.get('staff_role') != 'principal' %}<form method="post" action="/admin/ledger/{{s.id}}/add" class="card noprint"><div class="grid"><div><label>Date</label><input type="date" name="date" value="{{today}}"></div>
<div><label>Type</label><select name="kind"><option value="charge">Charge (fee lagi)</option><option value="payment">Payment (fee jama)</option><option value="discount">Discount (chhoot)</option></select></div><div><label>Mode</label><select name="mode"><option>Cash</option><option>UPI</option><option>Cheque</option><option>Bank</option><option>Online</option></select></div>
<div><label>Head (Tuition/Exam/Bus...)</label><input name="head" required></div><div><label>Amount ₹</label><input type="number" step="0.01" name="amount" required></div>
<div><label>Note</label><input name="note"></div></div><label><input type="checkbox" name="notify" value="1" checked style="width:auto"> Parent ko message bhejo</label><br><button>Add Entry</button> <button name="go" value="receipt" class="grn">Add &amp; Print Receipt</button></form>{% endif %}<br><div class="scroll"><table><tr><th>Date</th><th>Head</th><th>Charge</th><th>Paid</th><th>Balance</th><th>Note</th><th class="noprint"></th></tr>
{% for r, b in rows %}<tr><td>{{r.date}} <small>{{(r.created or '')[11:16]}}</small></td><td>{{r.head}}{% if r.kind=='payment' %}<br><small>{{rno(r)}}</small>{% endif %}</td><td>{{money(r.amount) if r.kind=='charge' else ''}}</td><td>{{money(r.amount) if r.kind!='charge' else ''}}</td><td>{{money(b)}}</td><td>{{r.note}}</td>
<td class="noprint">{% if r.kind=='payment' %}<a class="btn grn" href="/admin/receipt/{{r.id}}">Receipt</a> {% endif %}{% if session.get('staff_role') != 'principal' %}<form class="inline" method="post" action="/admin/ledger/{{s.id}}/del/{{r.id}}"><button class="red" onclick="return confirm('Delete?')">X</button></form>{% endif %}</td></tr>{% endfor %}</table></div>
<p class="noprint"><a class="btn grn" target="_blank" href="{{wa_link(s.name,s.phone,bal)}}">💬 WhatsApp Reminder</a> <a class="btn gry" href="/admin/history?sid={{s.id}}">📜 History</a> <a class="btn gry" href="/admin/student/{{s.id}}">👤 Student</a></p><h3>Balance Due: <span class="{{'due' if bal>0 else 'ok'}}">{{money(bal)}}</span></h3><button class="noprint" onclick="print()">Print</button>{% endblock %}"""
T['_rc.html'] = """{% macro card(exams) %}{% for e, rows in exams.items() %}{% set o = rows|sum(attribute='obtained') %}{% set t = rows|sum(attribute='total') %}{% set p = (o*100/t) if t else 0 %}
{% set ns = namespace(f=0) %}{% for r in rows %}{% if r.total and r.obtained*100/r.total < 33 %}{% set ns.f = ns.f + 1 %}{% endif %}{% endfor %}
<div class="card" style="margin:16px 0"><h3 style="margin-top:0">📝 {{e}}</h3><div class="scroll"><table><tr><th>Subject / विषय</th><th>Obtained</th><th>Total</th><th>Percentage</th><th>Grade</th><th>Result</th></tr>
{% for r in rows %}{% set sp = (r.obtained*100/r.total) if r.total else 0 %}<tr><td>{{r.subject}}</td><td>{{r.obtained}}</td><td>{{r.total}}</td><td>{{'%.1f'|format(sp)}}%<div class="bar"><i style="width:{{sp}}%"></i></div></td><td><b>{{grade(sp)}}</b></td>
<td class="{{'ok' if sp>=33 else 'due'}}">{{'Pass' if sp>=33 else 'Fail'}}</td></tr>{% endfor %}
<tr><th>Grand Total</th><th>{{o}}</th><th>{{t}}</th><th>{{'%.1f'|format(p)}}%</th><th>{{grade(p)}}</th><th class="{{'ok' if ns.f==0 else 'due'}}">{{'PASS' if ns.f==0 else 'FAIL (' ~ ns.f ~ ' subject)'}}</th></tr></table></div></div>{% endfor %}{% endmacro %}"""

T['marks.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Marks / अंक</h2><form method="post" action="/admin/marks/add" class="card"><div class="grid">
<div><label>Student</label><select name="student_id">{% for s in students %}<option value="{{s.id}}">{{s.cls}} - {{s.name}} ({{s.adm_no}})</option>{% endfor %}</select></div>
<div><label>Exam (e.g. Half Yearly)</label><input name="exam" required></div></div><table id="sub"><tr><th>Subject</th><th>Obtained</th><th>Total</th></tr>
{% for s in ['Hindi','English','Maths','Science','Social Science','Computer'] %}<tr><td><input name="subject" value="{{s}}"></td><td><input name="obtained" type="number" step="0.5"></td><td><input name="total" type="number" value="100"></td></tr>{% endfor %}</table>
<button type="button" class="gry" onclick="var t=document.getElementById('sub').tBodies[0];var r=t.rows[1].cloneNode(true);r.querySelectorAll('input').forEach(function(i){i.value=i.name=='total'?100:''});t.appendChild(r)">+ Add Subject</button>
<button>Save All Subjects</button></form><br><div class="scroll"><table><tr><th>Student</th><th>Class</th><th>Exam</th><th>Subject</th><th>Marks</th><th></th></tr>{% for r in rows %}<tr><td>{{r.name}} ({{r.adm_no}})</td><td>{{r.cls}}</td><td>{{r.exam}}</td><td>{{r.subject}}</td><td>{{r.obtained}}/{{r.total}}</td>
<td><form class="inline" method="post" action="/admin/marks/del/{{r.id}}"><button class="red">X</button></form></td></tr>{% endfor %}</table></div>{% endblock %}"""

T['settings.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Website Settings</h2><form method="post" enctype="multipart/form-data" class="card" style="max-width:700px;margin:auto">
{% for k, l in TEXT %}<label>{{l}}</label><input name="{{k}}" value="{{S[k]}}">{% endfor %}{% for k, l in AREA %}<label>{{l}}</label><textarea name="{{k}}" rows="3">{{S[k]}}</textarea>{% endfor %}
{% for k, l in FILES %}<label>{{l}}</label>{% if S[k] %}<br><img src="/uploads/{{S[k]}}" height="50">{% endif %}<input type="file" name="{{k}}" accept="image/*">{% endfor %}
<div class="grid"><div><label>Main colour</label><input type="color" name="color" value="{{S.color}}"></div><div><label>Accent colour</label><input type="color" name="color2" value="{{S.color2}}"></div>
<div><label>3D Animated Background</label><select name="bg3d"><option value="on" {{'selected' if S.bg3d != 'off'}}>On (3D)</option><option value="off" {{'selected' if S.bg3d == 'off'}}>Off</option></select></div>
{% for k, l, opts in [('bg3d_style','3D Style',[('school','🎓 School (books, pencil, cap, globe)'),('shapes','🔷 Geometric shapes'),('galaxy','🌌 Galaxy'),('globe','🌍 Big Globe + orbits'),('waves','🌊 Waves')]),('bg3d_speed','Speed',[('slow','Slow'),('normal','Normal'),('fast','Fast')]),('bg3d_density','How many objects',[('low','Few'),('medium','Medium'),('high','Many')]),('bg3d_strength','Brightness',[('soft','Soft'),('medium','Medium'),('bold','Bold')]),('bg3d_inner','Inner pages background',[('full','Full'),('light','Light (padhne mein aasaan)'),('off','Off')])] %}<div><label>{{l}}</label><select name="{{k}}">{% for v, n in opts %}<option value="{{v}}" {{'selected' if S[k]==v}}>{{n}}</option>{% endfor %}</select></div>{% endfor %}
<div><label>Banner darkness</label><select name="overlay">{% for v, n in [('0.1','Very light'),('0.35','Light'),('0.5','Medium'),('0.65','Dark')] %}<option value="{{v}}" {{'selected' if S.overlay==v}}>{{n}}</option>{% endfor %}</select></div></div>
<label>New Admin Password (khali chhodo to same rahega)</label><input type="password" name="new_password"><label>Teacher Login Password (teachers ko do; wo sirf attendance, marks, homework dekh sakte hain)</label><input type="password" name="new_teacher_password"><button>Save / सेव</button> <a class="btn gry" href="/admin/backup">⬇ Backup Database</a></form>
<p style="text-align:center">Home banner badalne ke liye menu → <a href="/admin/banners">Home Banners</a> mein photo upload karo (kai photos = slideshow).</p>{% endblock %}"""

T['pub.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">{{title}}</h2>{% if t=='fees_plan' %}<div class="scroll"><table><tr><th>Class</th><th>Fee Head</th><th>Amount</th><th>Type</th></tr>{% for r in rows %}<tr><td>{{r.cls}}</td><td>{{r.head}}</td><td>₹{{r.amount}}</td><td>{{r.freq}}</td></tr>{% endfor %}</table></div>{% if rooms %}<h3>🏠 Hostel Fees</h3><div class="scroll"><table><tr><th>Room</th><th>For</th><th>Beds</th><th>Rent / month</th><th>Mess / month</th></tr>{% for r in rooms %}<tr><td>{{r.block}}-{{r.room_no}}</td><td>{{r.kind}}</td><td>{{r.capacity}}</td><td>₹{{r.fee}}</td><td>₹{{r.mess_fee}}</td></tr>{% endfor %}</table></div>{% endif %}{% if routes %}<h3>🚌 Transport Fees</h3><div class="scroll"><table><tr><th>Route</th><th>Fee / month</th></tr>{% for r in routes %}<tr><td>{{r.name}}</td><td>₹{{r.fee}}</td></tr>{% endfor %}</table></div>{% endif %}
{% elif t=='examsched' %}<div class="scroll"><table><tr><th>Class</th><th>Exam</th><th>Subject</th><th>Date</th><th>Time</th></tr>{% for r in rows %}<tr><td>{{r.cls}}</td><td>{{r.exam}}</td><td>{{r.subject}}</td><td>{{r.date}}</td><td>{{r.time}}</td></tr>{% endfor %}</table></div>{% elif t=='transport' %}<div class="scroll"><table><tr><th>Route</th><th>Vehicle</th><th>Stops &amp; Timing</th><th>Fee / month</th></tr>{% for r in rows %}<tr><td><b>{{r.name}}</b></td><td>{{r.number}} {{r.kind}}</td><td style="white-space:pre-line">{{r.stops}}<br><small>Morning {{r.morning_time}} · Evening {{r.evening_time}}</small></td><td>₹{{r.fee}}</td></tr>{% endfor %}</table></div>{% elif t=='downloads' %}<div class="scroll"><table>{% for r in rows %}<tr><td>📄 {{r.title}}</td><td><a class="btn" href="/uploads/{{r.file}}">Download</a></td></tr>{% endfor %}</table></div>
{% else %}<div class="grid">{% for r in rows %}<div class="card">{% if r.photo %}<img src="/uploads/{{r.photo}}">{% endif %}{% if r.date %}<small>{{r.date}}</small><br>{% endif %}<b>{{r.title or r.name}}</b><p>{{r.body}}</p>{% if r.role %}<small>{{r.role}}</small>{% endif %}</div>{% endfor %}</div>{% endif %}
{% if not rows %}<p style="text-align:center">Jaldi hi jodi jayegi.</p>{% endif %}{% endblock %}"""

T['contact.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Contact Us / संपर्क</h2><div class="two"><form method="post" class="card"><label>Name</label><input name="name" required><label>Phone</label><input name="phone" required><label>Message</label><textarea name="body" rows="4" required></textarea><button>Send / भेजें</button></form>
<div class="card"><p>📍 {{S.address}}</p><p>📞 {{S.phone}}</p><p>✉ {{S.email}}</p></div></div>{% if S.map %}<br><iframe src="{{S.map}}" width="100%" height="320" style="border:0;border-radius:16px" loading="lazy"></iframe>{% endif %}{% endblock %}"""

T['parent_login.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Parent Login / अभिभावक लॉगिन</h2><form method="post" class="card" style="max-width:400px;margin:auto"><p>Apne bachche ki fees, marks aur hajri dekhein.</p>
<label>Admission No</label><input name="adm_no" required><label>Registered Phone</label><input name="phone" required><button>Login</button></form>{% endblock %}"""

T['parent.html'] = """{% extends 'base.html' %}{% from '_rc.html' import card %}{% from '_ps.html' import pstate %}{% block body %}<h2 class="sec">{{s.name}}</h2><div class="grid"><div class="card">Class<div class="stat">{{s.cls}}</div>Adm No: {{s.adm_no}}<br>Father: {{s.father}}</div>
<div class="card">Fee Balance Due<div class="stat {{'due' if bal>0 else 'ok'}}">{{money(bal)}}</div></div><div class="card">Attendance<div class="stat">{{ (pct ~ '%') if pct is not none else '—' }}</div>Present {{att.get('P',0)}} · Absent {{att.get('A',0)}} · Leave {{att.get('L',0)}}</div></div>
{% if upi and bal>0 %}<p style="text-align:center"><a class="btn big grn" href="upi://pay?pa={{upi}}&amp;pn={{S.name|urlencode}}&amp;am={{bal}}&amp;cu=INR">📲 Pay Now (UPI) {{money(bal)}}</a></p>{% endif %}
<h2 class="sec">Pay Fees / फीस जमा करें</h2><div class="card" style="max-width:560px;margin:auto">
{% if upi %}<div style="text-align:center"><p>UPI ID: <b>{{upi}}</b></p><div id="qr" style="display:inline-block;padding:8px;background:#fff"></div><p><a class="btn grn" href="upi://pay?pa={{upi}}&amp;pn={{S.name|urlencode}}&amp;cu=INR{% if bal>0 %}&amp;am={{bal}}{% endif %}">📲 Open UPI App</a></p></div>{% endif %}
<form method="post" action="/parent/pay" enctype="multipart/form-data"><b>UPI se payment karein, phir UTR/reference submit karein. School verify karega; verification se pehle balance/receipt update nahi hogi:</b><label>Amount ₹</label><input type="number" step="0.01" name="amount" required><label>Mode</label><select name="mode"><option>UPI</option><option>Bank Transfer</option><option>Cash (school mein diya)</option></select>
<label>Transaction / UTR No</label><input name="ref"><label>Screenshot (optional)</label><input type="file" name="proof" accept="image/*"><button>Submit Payment Info</button></form>
{% for p in pr %}<p>₹{{p.amount}} · {{p.mode}} · {{p.created}} · <b class="{{'ok' if p.status=='Approved' else 'due' if p.status=='Rejected' else ''}}">{{p.status}}</b></p>{% endfor %}</div>
{% if upi %}<script src="https://cdnjs.cloudflare.com/ajax/libs/qrcodejs/1.0.0/qrcode.min.js"></script><script>if(window.QRCode)new QRCode(document.getElementById('qr'),{text:'upi://pay?pa={{upi}}&pn={{S.name|urlencode}}&cu=INR{% if bal>0 %}&am={{bal}}{% endif %}',width:170,height:170})</script>{% endif %}
<h2 class="sec">School Messages / संदेश</h2>{% for m in msgs %}<div class="card" style="margin-bottom:10px"><b>{{m.title}}</b> <small>{{m.created}}</small><br>{{m.body}}</div>{% else %}<p style="text-align:center">Abhi koi message nahi.</p>{% endfor %}
<h2 class="sec">Month-wise Fee / माहवार फीस</h2>{{ pstate(ps) }}<h2 class="sec">Fee Ledger / फीस हिसाब</h2><div class="scroll"><table><tr><th>Date</th><th>Head</th><th>Charge</th><th>Paid</th><th>Balance</th><th></th></tr>{% for r, b in rows %}<tr><td>{{r.date}} <small>{{(r.created or '')[11:16]}}</small></td><td>{{r.head}}{% if r.kind=='payment' %}<br><small>{{rno(r)}}</small>{% endif %}</td><td>{{money(r.amount) if r.kind=='charge' else ''}}</td><td>{{money(r.amount) if r.kind!='charge' else ''}}</td><td>{{money(b)}}</td>
<td>{% if r.kind=='payment' %}<a class="btn grn" href="/parent/receipt/{{r.id}}">Receipt</a>{% endif %}</td></tr>{% endfor %}</table></div>
<h2 class="sec">Marks / परिणाम</h2>{{ card(exams) }}{% if not exams %}<p style="text-align:center">Abhi marks nahi aaye.</p>{% endif %}
<h2 class="sec">Attendance / हाज़िरी (last 15 days)</h2><div class="grid">{% for a in recent %}<div class="card">{{a.date}}<br><b class="{{'ok' if a.status=='P' else 'due'}}">{{ {'P':'Present','A':'Absent','L':'Leave'}[a.status] }}</b></div>{% endfor %}</div>
{% if tr or rm %}<h2 class="sec">Transport &amp; Hostel</h2><div class="grid">{% if tr %}<div class="card">🚌 <b>{{tr.name}}</b><br>Vehicle: {{tr.number}} ({{tr.vkind}})<br>Stop: {{s.stop}}<br>Morning: {{tr.morning_time}} · Evening: {{tr.evening_time}}<br>Driver: {{tr.driver}} <a href="tel:{{tr.driver_phone}}">📞 {{tr.driver_phone}}</a><br>Fee: ₹{{tr.fee}}/month</div>{% endif %}
{% if rm %}<div class="card">🏠 Hostel Room <b>{{rm.block}}-{{rm.room_no}}</b><br>Rent ₹{{rm.fee}} · Mess ₹{{rm.mess_fee}} / month</div>{% endif %}</div>{% endif %}
{% if s.disc_pct or s.disc_flat %}<p style="text-align:center">🎁 Fee concession: {{s.disc_pct or 0}}% + ₹{{s.disc_flat or 0}} {{s.disc_reason or ''}}</p>{% endif %}
<h2 class="sec">Homework / गृहकार्य</h2>{% for h in hw %}<div class="card" style="margin-bottom:10px"><small>{{h.date}}</small> <b>{{h.subject}}</b><br>{{h.body}}{% if h.file %} <a href="/uploads/{{h.file}}">📎 file</a>{% endif %}</div>{% else %}<p style="text-align:center">Koi homework nahi.</p>{% endfor %}
{% if tt %}<h2 class="sec">Time Table / समय सारणी</h2><div class="scroll"><table><tr><th>Day</th><th>Period</th><th>Subject</th><th>Teacher</th><th>Time</th></tr>{% for r in tt %}<tr><td>{{r.day}}</td><td>{{r.period}}</td><td>{{r.subject}}</td><td>{{r.teacher}}</td><td>{{r.time}}</td></tr>{% endfor %}</table></div>{% endif %}
{% if ex %}<h2 class="sec">Exam Schedule / परीक्षा तिथि</h2><div class="scroll"><table><tr><th>Exam</th><th>Subject</th><th>Date</th><th>Time</th></tr>{% for r in ex %}<tr><td>{{r.exam}}</td><td>{{r.subject}}</td><td>{{r.date}}</td><td>{{r.time}}</td></tr>{% endfor %}</table></div>{% endif %}
<h2 class="sec">Leave Application / छुट्टी की अर्ज़ी</h2><form method="post" action="/parent/leave" class="card noprint"><div class="grid"><div><label>From</label><input type="date" name="from_date" required></div><div><label>To</label><input type="date" name="to_date" required></div></div><label>Reason</label><textarea name="reason" rows="2" required></textarea><button>Apply / भेजें</button></form>
{% for l in lv %}<div class="card" style="margin-top:8px">{{l.from_date}} → {{l.to_date}} · {{l.reason}} · <b class="{{'ok' if l.status=='Approved' else 'due' if l.status=='Rejected' else ''}}">{{l.status}}</b></div>{% endfor %}
{% if bk %}<h2 class="sec">Library / पुस्तकालय</h2>{% for b in bk %}<div class="card" style="margin-bottom:8px">📖 {{b.title}} · Due {{b.due_date}} · {{'Returned ' ~ b.return_date if b.return_date else 'Not returned'}}</div>{% endfor %}{% endif %}
<h2 class="sec">Notices</h2>{% for n in notices %}<div class="card" style="margin-bottom:10px"><b>{{n.title}}</b> <small>{{n.date}}</small><br>{{n.body}}</div>{% endfor %}<p class="noprint"><button onclick="print()">🖨️ Print</button> <a class="btn gry" href="/logout">Logout</a></p>{% endblock %}"""

T['attendance.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Attendance / हाज़िरी</h2><form method="get" class="card"><div class="grid"><div><label>Class</label><select name="cls">{% for c in classes %}<option {{'selected' if c==cls}}>{{c}}</option>{% endfor %}</select></div>
<div><label>Date</label><input type="date" name="date" value="{{d}}"></div></div><button>Open</button></form>{% if students %}<br><form method="post" class="card"><input type="hidden" name="cls" value="{{cls}}"><input type="hidden" name="date" value="{{d}}">
<table><tr><th>Roll</th><th>Name</th><th>Present</th><th>Absent</th><th>Leave</th></tr>{% for s in students %}{% set v = cur.get(s.id,'P') %}<tr><td>{{s.roll}}</td><td>{{s.name}}</td>
{% for code in ['P','A','L'] %}<td><input type="radio" style="width:auto" name="s{{s.id}}" value="{{code}}" {{'checked' if v==code}}></td>{% endfor %}</tr>{% endfor %}</table><br><button>Save Attendance</button></form>{% endif %}{% endblock %}"""

T['dues.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Dues & Reminders / बकाया फीस</h2><form method="get" class="card noprint"><label>Class</label><select name="cls"><option value="">All Classes</option>{% for c in classes %}<option {{'selected' if c==cls}}>{{c}}</option>{% endfor %}</select><button>Filter</button></form>
<h3>Total Due: <span class="due">{{money(total)}}</span> ({{rows|length}} students)</h3><div class="scroll"><table><tr><th>Adm No</th><th>Name</th><th>Class</th><th>Phone</th><th>Due</th><th></th></tr>
{% for r in rows %}<tr><td>{{r.adm_no}}</td><td>{{r.name}}</td><td>{{r.cls}}</td><td>{{r.phone}}</td><td class="due">{{money(r.bal)}}</td><td><a class="btn grn" target="_blank" href="{{wa_link(r.name,r.phone,r.bal)}}">WhatsApp</a> <a class="btn" href="/admin/ledger/{{r.id}}">Ledger</a></td></tr>{% endfor %}</table></div>
{% if rows %}<br><form method="post" class="noprint" onsubmit="return confirm('Sab parents ko reminder bheju?')"><input type="hidden" name="cls" value="{{cls}}"><button class="red">📨 Send Reminder to All Listed Parents</button></form>{% endif %}{% endblock %}"""
T['broadcast.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Message Parents / अभिभावकों को संदेश</h2><form method="post" class="card" style="max-width:560px;margin:auto"><label>To</label><select name="cls"><option value="ALL">All Parents</option>{% for c in classes %}<option value="{{c}}">Class {{c}}</option>{% endfor %}</select>
<label>Title</label><input name="title" placeholder="School Notice"><label>Message</label><textarea name="body" rows="4" required></textarea><button>Send / भेजें</button><p><small>Message parent portal mein dikhega. Settings mein SMS key ho to SMS bhi jayega.</small></p></form>{% endblock %}"""
T['accounts.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Separate Staff Profiles / अलग लॉगिन</h2><form method="post" class="card" style="max-width:650px;margin:auto"><div class="grid"><div><label>Full Name</label><input name="full_name" required></div><div><label>Username</label><input name="username" required></div><div><label>Profile</label><select name="role"><option value="munshi">Accounts / Munshi</option><option value="principal">Principal</option></select></div><div><label>Initial Password (8+ characters)</label><input type="password" name="password" minlength="8" required></div></div><button>Create Profile</button></form><h3>Existing Accounts</h3><div class="scroll"><table><tr><th>Name</th><th>Username</th><th>Profile</th><th>Status</th><th></th></tr>{% for u in rows %}<tr><td>{{u.full_name}}</td><td>{{u.username}}</td><td>{{u.role|title}}</td><td>{{'Active' if u.active else 'Disabled'}}</td><td><form method="post" action="/admin/accounts/{{u.id}}/toggle"><button class="{{'red' if u.active else 'grn'}}">{{'Disable' if u.active else 'Enable'}}</button></form></td></tr>{% else %}<tr><td colspan="5">No staff profiles yet.</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['login.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Staff Login / कर्मचारी लॉगिन</h2><form method="post" class="card" style="max-width:420px;margin:auto"><label>Profile</label><select name="role" id="role" onchange="document.getElementById('userbox').style.display=(this.value==='munshi'||this.value==='principal')?'block':'none'"><option value="admin">Administrator</option><option value="principal">Principal</option><option value="munshi">Accounts / Munshi</option><option value="teacher">Teacher</option></select><div id="userbox" style="display:none"><label>Username</label><input name="username" autocomplete="username"></div><label>Password</label><input type="password" name="password" required autocomplete="current-password"><button>Login</button></form>{% endblock %}"""
T['leaves.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Leave Applications / छुट्टी की अर्ज़ी</h2><div class="scroll"><table><tr><th>Student</th><th>Class</th><th>From</th><th>To</th><th>Reason</th><th>Status</th><th></th></tr>
{% for r in rows %}<tr><td>{{r.name}}</td><td>{{r.cls}}</td><td>{{r.from_date}}</td><td>{{r.to_date}}</td><td>{{r.reason}}</td><td>{{r.status}}</td><td>{% for a, c in [('Approved','grn'),('Rejected','red')] %}<form class="inline" method="post" action="/admin/leaves/{{r.id}}/{{a}}"><button class="{{c}}">{{a}}</button></form> {% endfor %}</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['library.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Library / पुस्तकालय</h2><p><a class="btn" href="/admin/books">📚 Add / Edit Books</a></p>
<form method="post" action="/admin/library/issue" class="card"><b>Issue Book</b><div class="grid"><div><label>Book</label><select name="book_id">{% for b in books if b.avail>0 %}<option value="{{b.id}}">{{b.title}} ({{b.avail}} available)</option>{% endfor %}</select></div>
<div><label>Student</label><select name="student_id">{% for s in students %}<option value="{{s.id}}">{{s.cls}} - {{s.name}} ({{s.adm_no}})</option>{% endfor %}</select></div><div><label>Days</label><input type="number" name="days" value="14"></div></div><button>Issue</button></form>
<h3>Issued Books / जारी किताबें</h3><div class="scroll"><table><tr><th>Book</th><th>Student</th><th>Issued</th><th>Due</th><th></th></tr>{% for i in out %}<tr><td>{{i.title}}</td><td>{{i.name}} ({{i.cls}})</td><td>{{i.issue_date}}</td><td class="{{'due' if i.due_date<today}}">{{i.due_date}}</td>
<td><form class="inline" method="post" action="/admin/library/return/{{i.id}}"><button class="grn">Return</button></form></td></tr>{% endfor %}</table></div>{% endblock %}"""
T['salary.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Staff Salary / वेतन</h2><p><a class="btn" href="/admin/staff">👥 Add / Edit Staff</a></p><form method="post" class="card"><div class="grid">
<div><label>Staff</label><select name="staff_id" onchange="document.getElementById('am').value=this.selectedOptions[0].dataset.s">{% for t in staff %}<option value="{{t.id}}" data-s="{{t.salary}}">{{t.name}} ({{t.role}})</option>{% endfor %}</select></div>
<div><label>Month</label><input type="month" name="month" required></div><div><label>Amount ₹</label><input id="am" type="number" step="0.01" name="amount" value="{{staff[0].salary if staff}}"></div><div><label>Date</label><input type="date" name="date" value="{{today}}"></div><div><label>Note</label><input name="note"></div></div><button>Pay Salary</button></form><br>
<div class="scroll"><table><tr><th>Date</th><th>Staff</th><th>Month</th><th>Amount</th><th></th></tr>{% for r in rows %}<tr><td>{{r.date}}</td><td>{{r.name}} ({{r.role}})</td><td>{{r.month}}</td><td>{{money(r.amount)}}</td><td><form class="inline" method="post" action="/admin/salary/del/{{r.id}}"><button class="red">X</button></form></td></tr>{% endfor %}</table></div>{% endblock %}"""
T['cert.html'] = """{% extends 'base.html' %}{% block body %}<p class="noprint">{% for k2, n in [('bonafide','Bonafide'),('tc','Transfer Certificate'),('character','Character'),('id','ID Card'),('admit','Admit Card')] %}<a class="btn {{'' if k==k2 else 'gry'}}" href="?k={{k2}}">{{n}}</a> {% endfor %}<button onclick="print()">🖨️ Print</button></p>
<div class="card" style="max-width:720px;margin:auto;border:3px double var(--c);padding:28px"><div style="text-align:center">{% if S.logo %}<img src="/uploads/{{S.logo}}" style="height:70px;width:auto;margin:0">{% endif %}<h2 style="margin:4px;color:var(--c)">{{S.name}}</h2><div>{{S.address}} · {{S.phone}}</div><div>{{S.affiliation}}</div></div><hr>
{% if k=='bonafide' %}<h3 style="text-align:center">BONAFIDE CERTIFICATE / अध्ययन प्रमाण पत्र</h3><p style="line-height:2">This is to certify that <b>{{s.name}}</b>, S/O D/O <b>{{s.father}}</b>, Admission No. <b>{{s.adm_no}}</b>, is a bonafide student of this school and is studying in Class <b>{{s.cls}}</b> in the session {{year}}.</p>
{% elif k=='tc' %}<h3 style="text-align:center">TRANSFER CERTIFICATE / स्थानांतरण प्रमाण पत्र</h3><table><tr><td>Student Name</td><td>{{s.name}}</td></tr><tr><td>Father's Name</td><td>{{s.father}}</td></tr><tr><td>Mother's Name</td><td>{{s.mother}}</td></tr><tr><td>Date of Birth</td><td>{{s.dob}}</td></tr><tr><td>Admission No</td><td>{{s.adm_no}}</td></tr><tr><td>Last Class</td><td>{{s.cls}}</td></tr><tr><td>Pending Dues</td><td>{{money(bal)}}</td></tr><tr><td>Conduct</td><td>Good</td></tr></table>
{% elif k=='character' %}<h3 style="text-align:center">CHARACTER CERTIFICATE / चरित्र प्रमाण पत्र</h3><p style="line-height:2">This is to certify that <b>{{s.name}}</b>, child of <b>{{s.father}}</b>, studied in this school in Class <b>{{s.cls}}</b>. His/Her character and conduct have been <b>good</b>.</p>
{% elif k=='id' %}<h3 style="text-align:center">STUDENT ID CARD</h3><div style="display:flex;gap:20px;align-items:center">{% if s.photo %}<img src="/uploads/{{s.photo}}" style="width:120px;height:140px;margin:0">{% else %}<div style="width:120px;height:140px;border:1px dashed #999"></div>{% endif %}
<div style="line-height:1.9"><b style="font-size:20px">{{s.name}}</b><br>Class: {{s.cls}} · Roll: {{s.roll}}<br>Adm No: {{s.adm_no}}<br>Father: {{s.father}}<br>Phone: {{s.phone}}<br>Blood Group: {{s.blood}}</div></div>
{% else %}<h3 style="text-align:center">ADMIT CARD / प्रवेश पत्र</h3><p><b>{{s.name}}</b> · Class {{s.cls}} · Roll {{s.roll}} · Adm No {{s.adm_no}}</p><table><tr><th>Exam</th><th>Subject</th><th>Date</th><th>Time</th></tr>{% for e in ex %}<tr><td>{{e.exam}}</td><td>{{e.subject}}</td><td>{{e.date}}</td><td>{{e.time}}</td></tr>{% endfor %}</table>{% endif %}
<p style="margin-top:50px;display:flex;justify-content:space-between"><span>Date: {{today}}</span><span>Principal / Signature</span></p></div>{% endblock %}"""
T['promote.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Promote Class / अगली क्लास में भेजें</h2><form method="post" class="card" style="max-width:480px;margin:auto" onsubmit="return confirm('Pakka? Poori class badal jayegi.')"><label>From Class</label><select name="frm">{% for c in classes %}<option>{{c}}</option>{% endfor %}</select>
<label>To Class (e.g. 6, ya 'Passed Out')</label><input name="to" required><button>Promote All</button><p><small>Pehle upar wali badi class promote karo, phir neeche wali, nahi to students mil jayenge.</small></p></form>{% endblock %}"""
T['data.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Data: Export / Import / Backup</h2><div class="card"><b>Excel (CSV) download</b><p>{% for t in tables %}<a class="btn" href="/admin/export/{{t}}">⬇ {{t|title}}</a> {% endfor %}<a class="btn gry" href="/admin/backup">⬇ Full Backup (.db)</a></p></div><br>
<form method="post" enctype="multipart/form-data" class="card"><b>Import Students (CSV)</b><p>Columns: <code>adm_no,name,father,cls,roll,phone,address</code></p><input type="file" name="csv" accept=".csv" required><button>Import</button></form>{% endblock %}"""
T['status.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Admission Status / दाखिला स्थिति</h2><form method="post" class="card" style="max-width:400px;margin:auto"><label>Phone number (form mein diya tha)</label><input name="phone" required><button>Check</button></form>
{% if rows is not none %}<br>{% for r in rows %}<div class="card" style="margin-bottom:10px"><b>{{r.name}}</b> (Class {{r.cls}}) — <b class="{{'ok' if r.status=='Approved' else 'due' if r.status=='Rejected' else ''}}">{{r.status}}</b> <small>{{r.created}}</small></div>{% else %}<p style="text-align:center">Koi form nahi mila.</p>{% endfor %}{% endif %}{% endblock %}"""
T['payreq.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Payment Requests / भुगतान की सूचना</h2><p>Parent ne jo paisa bheja uski jaankari. Bank/UPI mein paisa check karke Approve karo, ledger mein entry apne aap ho jayegi.</p>
<div class="scroll"><table><tr><th>Date</th><th>Student</th><th>Amount</th><th>Mode</th><th>UTR / Ref</th><th>Proof</th><th>Status</th><th></th></tr>{% for r in rows %}<tr><td>{{r.created}}</td><td>{{r.name}} ({{r.cls}})</td><td>{{money(r.amount)}}</td><td>{{r.mode}}</td><td>{{r.ref}}</td>
<td>{% if r.proof %}<a href="/uploads/{{r.proof}}" target="_blank">📎 dekho</a>{% endif %}</td><td>{{r.status}}</td><td>{% if r.status=='Pending' %}{% for a, c in [('Approved','grn'),('Rejected','red')] %}<form class="inline" method="post" action="/admin/payreq/{{r.id}}/{{a}}"><button class="{{c}}">{{a}}</button></form> {% endfor %}{% endif %}</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['attreport.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Attendance Report / हाज़िरी रिपोर्ट</h2><form method="get" class="card noprint"><div class="grid"><div><label>Class</label><select name="cls">{% for c in classes %}<option {{'selected' if c==cls}}>{{c}}</option>{% endfor %}</select></div><div><label>Month</label><input type="month" name="month" value="{{month}}"></div></div><button>Show</button> <button type="button" class="gry" onclick="print()">Print</button></form><br>
<div class="scroll"><table><tr><th>Roll</th><th>Name</th><th>Present</th><th>Absent</th><th>Leave</th><th>%</th></tr>{% for r in rows %}{% set t = r.p + r.ab + r.l %}<tr><td>{{r.roll}}</td><td>{{r.name}}</td><td>{{r.p}}</td><td class="{{'due' if r.ab>0}}">{{r.ab}}</td><td>{{r.l}}</td><td>{{ ((r.p*100/t)|round(1) ~ '%') if t else '-' }}</td></tr>{% endfor %}</table></div>{% endblock %}"""
T['students.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Students / विद्यार्थी</h2><p class="noprint"><a class="btn grn" href="/admin/student/new">➕ New Student</a> <a class="btn gry" href="/admin/data">📥 Import CSV</a></p>
<form method="get" class="card noprint"><div class="grid"><div><label>Class</label><select name="cls"><option value="">All Classes</option>{% for c in class_names() %}<option {{'selected' if c==cls}}>{{c}}</option>{% endfor %}</select></div>
<div><label>Filter</label><select name="f">{% for k, n in [('','All'),('hostel','Hostel students'),('transport','Transport students'),('disc','Discount wale')] %}<option value="{{k}}" {{'selected' if k==flt}}>{{n}}</option>{% endfor %}</select></div></div><button>Show</button></form>
<p><b>{{rows|length}}</b> students</p><input class="noprint" placeholder="🔍 Search..." oninput="var v=this.value.toLowerCase();document.querySelectorAll('#tb tr.r').forEach(function(r){r.style.display=r.innerText.toLowerCase().indexOf(v)<0?'none':''})">
<div class="scroll"><table id="tb"><tr><th></th><th>Adm No</th><th>Name</th><th>Class</th><th>Father</th><th>Phone</th><th>Hostel</th><th>Transport</th><th>Discount</th><th></th></tr>
{% for r in rows %}<tr class="r"><td>{% if r.photo %}<img src="/uploads/{{r.photo}}" width="36" style="border-radius:50%">{% endif %}</td><td>{{r.adm_no}}</td><td><b>{{r.name}}</b></td><td>{{r.cls}} {{r.section}}</td><td>{{r.father}}</td><td>{{r.phone}}</td>
<td>{{ (r.block ~ '-' ~ r.room_no) if r.room_no else '' }}</td><td>{{r.rname or ''}}</td><td>{% if r.disc_pct or r.disc_flat %}{{r.disc_pct or 0}}% + ₹{{r.disc_flat or 0}}{% endif %}</td>
<td style="white-space:nowrap"><a class="btn" href="/admin/student/{{r.id}}">Edit</a> <a class="btn grn" href="/admin/ledger/{{r.id}}">Ledger</a> <a class="btn gry" href="/admin/cert/{{r.id}}">Cert/ID</a></td></tr>{% endfor %}</table></div>{% endblock %}"""

T['student_edit.html'] = """{% extends 'base.html' %}{% block body %}{% set s = s or {} %}<h2 class="sec">{{ s.name or 'New Student / नया विद्यार्थी' }}</h2>
<form method="post" enctype="multipart/form-data" class="card"><h3>👤 Basic Details</h3><div class="grid">
<div><label>Admission No (khali = auto)</label><input name="adm_no" value="{{s.adm_no or ''}}"></div><div><label>Student Name *</label><input name="name" value="{{s.name or ''}}" required></div>
<div><label>Father's Name</label><input name="father" value="{{s.father or ''}}"></div><div><label>Mother's Name</label><input name="mother" value="{{s.mother or ''}}"></div>
<div><label>Parent Mobile (parent login isi se)</label><input name="phone" value="{{s.phone or ''}}"></div><div><label>Address</label><input name="address" value="{{s.address or ''}}"></div>
<div><label>Date of Birth</label><input type="date" name="dob" value="{{s.dob or ''}}"></div><div><label>Gender</label><select name="gender">{% for g in ['','Male','Female','Other'] %}<option {{'selected' if g==s.gender}}>{{g}}</option>{% endfor %}</select></div>
<div><label>Blood Group</label><input name="blood" value="{{s.blood or ''}}"></div><div><label>Photo</label>{% if s.photo %}<img src="/uploads/{{s.photo}}" width="60"><br>{% endif %}<input type="file" name="photo" accept="image/*"></div></div>
<h3>🏫 Class</h3><div class="grid"><div><label>Class</label><select name="cls"><option value="">--</option>{% for c in class_names() %}<option {{'selected' if c==s.cls}}>{{c}}</option>{% endfor %}</select></div>
<div><label>Section</label><input name="section" value="{{s.section or ''}}"></div><div><label>Roll No</label><input name="roll" value="{{s.roll or ''}}"></div></div>
<h3>💸 Fee Discount / छूट (is student ke liye)</h3><div class="grid"><div><label>Discount % (class ki fees par)</label><input type="number" step="any" name="disc_pct" value="{{s.disc_pct or ''}}"></div>
<div><label>Flat Discount ₹ (har baar fees lagne par)</label><input type="number" step="any" name="disc_flat" value="{{s.disc_flat or ''}}"></div><div><label>Reason (sibling / staff child / merit...)</label><input name="disc_reason" value="{{s.disc_reason or ''}}"></div></div>
<h3>🏠 Hostel</h3><div class="grid"><div><label>Hostel Room</label><select name="room_id"><option value="">Hostel nahi</option>{% for r in rooms %}<option value="{{r.id}}" {{'selected' if r.id==s.room_id}} {{'disabled' if r.occ >= (r.capacity|int(0)) and r.id!=s.room_id}}>{{r.block}}-{{r.room_no}} ({{r.kind}}) · {{r.occ}}/{{r.capacity}} beds · ₹{{r.fee}} + mess ₹{{r.mess_fee}}</option>{% endfor %}</select></div></div>
<h3>🚌 Transport</h3><div class="grid"><div><label>Bus Route</label><select name="route_id"><option value="">Transport nahi</option>{% for r in routes %}<option value="{{r.id}}" {{'selected' if r.id==s.route_id}}>{{r.name}} · {{r.number or 'no vehicle'}} · ₹{{r.fee}}/month</option>{% endfor %}</select></div>
<div><label>Pickup / Drop Stop</label><input name="stop" value="{{s.stop or ''}}"></div></div><br><button>💾 Save Student</button>
{% if s.id %} <a class="btn grn" href="/admin/ledger/{{s.id}}">Ledger</a> <a class="btn gry" href="/admin/cert/{{s.id}}">Certificates / ID</a>
<button class="red" formmethod="post" formaction="/admin/students/del/{{s.id}}" onclick="return confirm('Student aur uska saara data delete ho jayega. Pakka?')">Delete</button>{% endif %}</form>{% endblock %}"""

T['hostel.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Hostel / छात्रावास</h2><p><a class="btn" href="/admin/rooms">🛏️ Add / Edit Rooms &amp; Fees</a></p><div class="grid"><div class="card">Rooms<div class="stat">{{rooms|length}}</div></div><div class="card">Total Beds<div class="stat">{{beds}}</div></div>
<div class="card">Occupied<div class="stat">{{used}}</div></div><div class="card">Vacant<div class="stat ok">{{beds-used}}</div></div></div><br><div class="grid">{% for r in rooms %}<div class="card"><b>{{r.block}}-{{r.room_no}}</b> <small>({{r.kind}})</small><br>Beds: {{r.occ|length}}/{{r.capacity}} · Free: <b class="{{'ok' if r.free>0 else 'due'}}">{{r.free}}</b><br>Rent ₹{{r.fee}} · Mess ₹{{r.mess_fee}}
<hr>{% for o in r.occ %}<div>🎓 {{o.name}} ({{o.cls}})</div>{% else %}<small>Khali</small>{% endfor %}</div>{% endfor %}</div>{% endblock %}"""

T['transport.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Transport / परिवहन</h2><p class="noprint"><a class="btn" href="/admin/vehicles">🚐 Vehicles</a> <a class="btn" href="/admin/troutes">🛣️ Routes &amp; Fees</a> <a class="btn" href="/admin/vlogs">⛽ Fuel / Service Log</a></p>
{% if alerts %}<div class="flash" style="background:#fee2e2;border-color:#fca5a5"><b>⚠️ Document Alerts</b>{% for a in alerts %}<div>{{a[0]}} — {{a[1]}} {{a[2]}} {{ ('expire ho gaya (' ~ (-a[3]) ~ ' din pehle)') if a[3]<0 else ('expire hoga ' ~ a[3] ~ ' din mein') }}</div>{% endfor %}</div>{% endif %}
<div class="grid"><div class="card">Vehicles<div class="stat">{{vs|length}}</div></div><div class="card">Routes<div class="stat">{{rs|length}}</div></div><div class="card">Transport Students<div class="stat">{{ rs|sum(attribute='used') }}</div></div><div class="card">Vehicle Kharcha (30 din)<div class="stat due">{{money(spend)}}</div></div></div>
<h3>Vehicles / गाड़ियाँ</h3><div class="scroll"><table><tr><th>Number</th><th>Type</th><th>Seats</th><th>Students</th><th>Driver</th><th>Conductor</th><th>Insurance</th><th>Fitness</th><th>PUC</th><th>Permit</th><th>Status</th></tr>
{% for v in vs %}<tr><td><b>{{v.number}}</b><br><small>{{v.model}}</small></td><td>{{v.kind}}</td><td>{{v.capacity}}</td><td class="{{'due' if v.capacity and v.used > (v.capacity|int(0))}}">{{v.used}}</td><td>{{v.driver}}<br><a href="tel:{{v.driver_phone}}">{{v.driver_phone}}</a><br><small>DL: {{v.license_no}}</small></td><td>{{v.conductor}}<br>{{v.conductor_phone}}</td>
<td>{{v.insurance_exp}}</td><td>{{v.fitness_exp}}</td><td>{{v.puc_exp}}</td><td>{{v.permit_exp}}</td><td>{{v.status}}</td></tr>{% endfor %}</table></div>
<h3>Routes / रूट</h3><div class="scroll"><table><tr><th>Route</th><th>Vehicle</th><th>Stops</th><th>Timing</th><th>Fee</th><th>Students</th><th></th></tr>{% for r in rs %}<tr><td><b>{{r.name}}</b></td><td>{{r.number}}</td><td style="white-space:pre-line">{{r.stops}}</td><td>Morning {{r.morning_time}}<br>Evening {{r.evening_time}}</td><td>{{money(r.fee|float(0))}}</td>
<td class="{{'due' if r.capacity and r.used > (r.capacity|int(0))}}">{{r.used}} / {{r.capacity}}</td><td><a class="btn" href="/admin/route/{{r.id}}">Student List</a></td></tr>{% endfor %}</table></div>{% endblock %}"""

T['route.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">{{r.name}}</h2><p>Vehicle: <b>{{r.number}}</b> · Driver: {{r.driver}} {{r.driver_phone}} · Fee: ₹{{r.fee}}/month</p><p style="white-space:pre-line">{{r.stops}}</p>
<div class="scroll"><table><tr><th>#</th><th>Student</th><th>Class</th><th>Stop</th><th>Parent</th><th>Phone</th></tr>{% for s in rows %}<tr><td>{{loop.index}}</td><td>{{s.name}}</td><td>{{s.cls}}</td><td>{{s.stop}}</td><td>{{s.father}}</td><td>{{s.phone}}</td></tr>{% endfor %}</table></div>
<p class="noprint"><button onclick="print()">🖨️ Print</button></p>{% endblock %}"""

T['bulk.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Generate Fees / फीस लगाएँ</h2><form method="post" class="card"><div class="grid">
<div><label>Class</label><select name="cls"><option value="ALL">All Classes</option>{% for c in classes %}<option {{'selected' if c==v.get('cls')}}>{{c}}</option>{% endfor %}</select></div>
<div><label>Fee Type (Fee Structure mein kaunsi)</label><select name="freq">{% for o in ['Monthly','Quarterly','Half-Yearly','Yearly','One-time'] %}<option {{'selected' if o==v.get('freq')}}>{{o}}</option>{% endfor %}</select></div>
<div><label>Period (e.g. Dec 2026)</label><input name="period" value="{{v.get('period','')}}"></div><div><label>Date</label><input type="date" name="date" value="{{v.get('date', today)}}"></div></div>
<label><input type="checkbox" name="host" style="width:auto" {{'checked' if not v or 'host' in v}}> Hostel fees (room ke hisaab se, sirf Monthly par) bhi lagao</label><br><label><input type="checkbox" name="trans" style="width:auto" {{'checked' if not v or 'trans' in v}}> Transport fees (route ke hisaab se, sirf Monthly par) bhi lagao</label><br>
<label><input type="checkbox" name="dother" style="width:auto" {{'checked' if 'dother' in v}}> Discount % hostel/transport par bhi lagao</label><br><label><input type="checkbox" name="notify" style="width:auto" {{'checked' if not v or 'notify' in v}}> Parents ko message bhejo</label>
<div class="grid"><div><label>Extra charge head (optional, e.g. Exam Fee)</label><input name="xhead" value="{{v.get('xhead','')}}"></div><div><label>Extra amount ₹ (sab ko, discount nahi lagta)</label><input type="number" step="any" name="xamt" value="{{v.get('xamt','')}}"></div></div><br>
<button name="go" value="preview" class="gry">👁️ Preview</button> <button name="go" value="apply" onclick="return confirm('Fees lagani hai? (Pehle se lagi hui dobara nahi lagti)')">✅ Apply Fees</button>
<p><small>Class ki fees: menu → Fee Structure se. Discount: Student edit page par har bachche ka alag. Same period ki fees dobara click karne par duplicate nahi lagti.</small></p></form>
{% if prev is not none %}<h3>Preview / Result</h3><div class="scroll"><table><tr><th>Student</th><th>Class</th><th>Fees lines</th><th>Gross</th><th>Discount</th><th>Net</th></tr>{% for p in prev %}<tr><td>{{p.st.name}}</td><td>{{p.st.cls}}</td><td>{% for h, a in p.new %}{{h}}: ₹{{'%g'|format(a)}}<br>{% endfor %}</td><td>{{money(p.gross)}}</td><td>{{money(p.disc)}}</td><td><b>{{money(p.gross-p.disc)}}</b></td></tr>
{% else %}<tr><td colspan="6">Koi nayi fees nahi lagegi (ya to Fee Structure khali hai, ya pehle se lag chuki hai).</td></tr>{% endfor %}{% if tot %}<tr><th colspan="3">Total</th><th>{{money(tot[0])}}</th><th>{{money(tot[1])}}</th><th>{{money(tot[0]-tot[1])}}</th></tr>{% endif %}</table></div>{% endif %}{% endblock %}"""
T['_ps.html'] = """{% macro pstate(ps) %}{% set rows, t = ps %}<div class="scroll"><table><tr><th>Month / Period</th><th>Fee</th><th>Discount</th><th>Paid</th><th>Due</th></tr>
{% for r in rows %}<tr><td>{{r.period}}</td><td>{{money(r.fee)}}</td><td>{{money(r.disc)}}</td><td class="ok">{{money(r.paid)}}</td><td class="{{'due' if r.due>0 else 'ok'}}">{{money(r.due)}}</td></tr>{% else %}<tr><td colspan="5">Abhi koi fees nahi lagi.</td></tr>{% endfor %}
<tr><th>Total</th><th>{{money(t.fee)}}</th><th>{{money(t.disc)}}</th><th>{{money(t.paid)}}</th><th>{{money(t.due)}}</th></tr></table></div>{% endmacro %}"""

T['receipt.html'] = """{% extends 'base.html' %}{% from '_ps.html' import pstate %}{% block body %}<p class="noprint"><button onclick="print()">🖨️ Print (2 copy)</button> {% if admin %}<a class="btn grn" target="_blank" href="{{wa}}">💬 WhatsApp</a> <a class="btn gry" href="/admin/ledger/{{s.id}}">Ledger</a>{% endif %} <a class="btn gry" href="javascript:history.back()">⬅ Back</a></p>
{% for copy in ['Parent Copy / अभिभावक प्रति', 'School Copy / विद्यालय प्रति'] %}<div class="card rc"><div style="display:flex;gap:12px;align-items:center;justify-content:center;text-align:center">{% if S.logo %}<img src="/uploads/{{S.logo}}" style="height:60px;width:auto;margin:0">{% endif %}
<div><h2 style="margin:0;color:var(--c)">{{S.name}}</h2><div style="font-size:13px">{{S.address}} · 📞 {{S.phone}}{% if S.affiliation %} · {{S.affiliation}}{% endif %}</div></div></div>
<div style="display:flex;justify-content:space-between;align-items:center;border-top:2px solid var(--c);border-bottom:2px solid var(--c);margin:8px 0;padding:4px 0"><b>FEE RECEIPT / फीस रसीद</b><small>{{copy}}</small></div>
<table class="mini"><tr><td>Receipt No</td><td><b>{{no}}</b></td><td>Date / Time</td><td><b>{{f.date}}{% if when %} · {{when}}{% endif %}</b></td></tr>
<tr><td>Student</td><td><b>{{s.name}}</b></td><td>Admission No</td><td><b>{{s.adm_no}}</b></td></tr><tr><td>Class</td><td>{{s.cls}} {{s.section}} · Roll {{s.roll}}</td><td>Father</td><td>{{s.father}} · {{s.phone}}</td></tr>
<tr><td>Payment Mode</td><td>{{f.mode or 'Cash'}}</td><td>Ref / Note</td><td>{{f.note}}</td></tr>{% if room or route %}<tr><td>Hostel</td><td>{{ (room.block ~ '-' ~ room.room_no) if room else '—' }}</td><td>Transport</td><td>{{route.name if route else '—'}}</td></tr>{% endif %}
{% if s.disc_pct or s.disc_flat %}<tr><td>Concession</td><td colspan="3">{{s.disc_pct or 0}}% + ₹{{s.disc_flat or 0}} {{s.disc_reason or ''}}</td></tr>{% endif %}</table>
<b>Month-wise Fee Statement (is receipt tak)</b>{{ pstate(ps) }}
<table class="mini"><tr><td>Total Fee</td><td>{{money(tot.fee)}}</td><td>Total Discount</td><td>{{money(tot.disc)}}</td></tr><tr><td>Pehle Jama</td><td>{{money(prev)}}</td><td><b>Is Receipt Mein Jama</b></td><td><b style="font-size:18px">{{money(f.amount)}}</b></td></tr>
<tr><td>Kul Jama</td><td>{{money(tot.paid)}}</td><td><b>Baaki (Balance)</b></td><td><b class="{{'due' if tot.due>0 else 'ok'}}" style="font-size:18px">{{money(tot.due if tot.due>0 else 0)}}</b>{% if tot.due<0 %} <small>(Advance {{money(-tot.due)}})</small>{% endif %}</td></tr></table>
<div style="margin:6px 0">Paid {{pct}}% <div class="bar"><i style="width:{{pct}}%"></i></div></div><p style="margin:4px 0"><b>In words:</b> {{words}}</p>
<div style="display:flex;justify-content:space-between;margin-top:34px"><span>Parent Signature</span><span>Received by / Seal</span></div></div>{% endfor %}{% endblock %}"""

T['feereport.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Fee Report &amp; Receipt History</h2><form method="get" class="card noprint"><div class="grid"><div><label>From</label><input type="date" name="from" value="{{a}}"></div><div><label>To</label><input type="date" name="to" value="{{b}}"></div>
<div><label>Class</label><select name="cls"><option value="">All</option>{% for c in classes %}<option {{'selected' if c==cls}}>{{c}}</option>{% endfor %}</select></div>
<div><label>Mode</label><select name="mode"><option value="">All</option>{% for m in ['Cash','UPI','Cheque','Bank','Online','Bank Transfer'] %}<option {{'selected' if m==mode}}>{{m}}</option>{% endfor %}</select></div>
<div><label>🔍 Adm No / Receipt No / Name / Phone (date ignore hoti hai)</label><input name="q" value="{{qx}}"></div></div><button>Show</button> <button type="button" class="gry" onclick="print()">Print</button></form>
<h3>Total Collected: <span class="ok">{{money(total)}}</span> <small>({{rows|length}} receipts)</small></h3>
<div class="grid"><div class="card"><b>Mode-wise</b>{% for k, v in bymode %}<div>{{k}}: {{money(v)}}</div>{% endfor %}</div><div class="card"><b>Class-wise</b>{% for k, v in bycls %}<div>{{k}}: {{money(v)}}</div>{% endfor %}</div><div class="card"><b>Month-wise</b>{% for k, v in bymonth %}<div>{{k}}: {{money(v)}}</div>{% endfor %}</div></div><br>
<div class="scroll"><table><tr><th>Receipt No</th><th>Date &amp; Time</th><th>Student</th><th>Adm No</th><th>Class</th><th>Head</th><th>Mode</th><th>Ref</th><th>Amount</th><th class="noprint"></th></tr>
{% for r in rows %}<tr><td>{{rno(r)}}</td><td>{{r.date}} <small>{{(r.created or '')[11:16]}}</small></td><td>{{r.name}}</td><td>{{r.adm_no}}</td><td>{{r.cls}} {{r.section}}</td><td>{{r.head}}</td><td>{{r.mode or 'Cash'}}</td><td>{{r.note}}</td><td><b>{{money(r.amount)}}</b></td>
<td class="noprint"><a class="btn grn" href="/admin/receipt/{{r.id}}">Receipt</a> <a class="btn gry" href="/admin/ledger/{{r.student_id}}">Ledger</a></td></tr>{% else %}<tr><td colspan="10">Koi receipt nahi mili.</td></tr>{% endfor %}</table></div>{% endblock %}"""

T['search.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">Search: {{qx}}</h2>
<form method="get" class="card" style="max-width:520px;margin:auto"><label>🔍 Admission No / Receipt No / Name / Phone</label><input name="q" value="{{qx}}" autofocus><button>Search</button></form>
{% if qx %}<h3>🎓 Students ({{students|length}})</h3><div class="scroll"><table><tr><th>Adm No</th><th>Name</th><th>Class</th><th>Father</th><th>Phone</th><th></th></tr>{% for s in students %}<tr><td>{{s.adm_no}}</td><td><b>{{s.name}}</b></td><td>{{s.cls}} {{s.section}}</td><td>{{s.father}}</td><td>{{s.phone}}</td>
<td style="white-space:nowrap"><a class="btn grn" href="/admin/ledger/{{s.id}}">Ledger</a> <a class="btn" href="/admin/student/{{s.id}}">Edit</a> <a class="btn gry" href="/admin/history?sid={{s.id}}">History</a> <a class="btn gry" href="/admin/cert/{{s.id}}">Cert/ID</a></td></tr>{% else %}<tr><td colspan="6">Koi student nahi mila.</td></tr>{% endfor %}</table></div>
<h3>🧾 Receipts ({{receipts|length}})</h3><div class="scroll"><table><tr><th>Receipt No</th><th>Date &amp; Time</th><th>Student</th><th>Amount</th><th>Mode</th><th></th></tr>{% for r in receipts %}<tr><td>{{rno(r)}}</td><td>{{r.date}} <small>{{(r.created or '')[11:16]}}</small></td><td>{{r.name}} ({{r.adm_no}})</td><td>{{money(r.amount)}}</td><td>{{r.mode or 'Cash'}}</td><td><a class="btn grn" href="/admin/receipt/{{r.id}}">Open</a></td></tr>{% else %}<tr><td colspan="6">Koi receipt nahi mili.</td></tr>{% endfor %}</table></div>
{% if adm %}<h3>📝 Admission Forms</h3>{% for a in adm %}<div class="card" style="margin-bottom:8px">{{a.name}} · {{a.phone}} · Class {{a.cls}} · <b>{{a.status}}</b> · <a href="/admin/admissions">dekho</a></div>{% endfor %}{% endif %}{% endif %}{% endblock %}"""

T['history.html'] = """{% extends 'base.html' %}{% block body %}<h2 class="sec">History / Activity Log</h2><form method="get" class="card noprint"><div class="grid"><div><label>🔍 Search (Adm No, name, kya hua)</label><input name="q" value="{{qx}}"></div>
<div><label>Kisne</label><select name="who"><option value="">All</option>{% for w in ['Admin','Teacher','Parent','Public'] %}<option {{'selected' if w==who}}>{{w}}</option>{% endfor %}</select></div></div><input type="hidden" name="sid" value="{{sid}}"><button>Show</button> <a class="btn gry" href="/admin/history">Clear</a></form>
<div class="scroll"><table><tr><th>Date &amp; Time</th><th>Kisne</th><th>Kya hua</th><th>Details</th><th>Student</th></tr>{% for h in rows %}<tr><td>{{h.ts}}</td><td>{{h.who}}</td><td><b>{{h.action}}</b></td><td>{{h.detail}}</td><td>{% if h.student_id %}<a href="/admin/ledger/{{h.student_id}}">{{h.sname}} ({{h.adm_no}})</a>{% endif %}</td></tr>{% else %}<tr><td colspan="5">Abhi koi history nahi.</td></tr>{% endfor %}</table></div>{% endblock %}"""
app.jinja_env.loader = DictLoader(T)
app.jinja_env.globals['grade'] = grade
app.jinja_env.globals['wa_link'] = wa_link
app.jinja_env.globals.update(money=lambda x: f'₹{x:,.2f}', rno=rno)
app.jinja_env.globals.update(class_names=class_names, vehicle_list=lambda: q('select * from vehicles order by number'))
init()
if __name__ == '__main__':
    auto_backup()
    app.run(host='0.0.0.0', port=int(os.environ.get('PORT', 5000)), debug=False)
