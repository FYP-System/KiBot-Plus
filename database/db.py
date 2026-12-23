import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
from config import DATABASE_PATH

def connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    con=sqlite3.connect(DATABASE_PATH)
    con.row_factory=sqlite3.Row
    con.execute("PRAGMA busy_timeout=5000")
    return con

def init_db():
    con=connect()
    con.executescript('''
    CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY, username TEXT UNIQUE NOT NULL, password TEXT NOT NULL, name TEXT NOT NULL, role TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS students(id INTEGER PRIMARY KEY AUTOINCREMENT, matric_no TEXT UNIQUE NOT NULL, name TEXT NOT NULL, created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS attendance(id INTEGER PRIMARY KEY AUTOINCREMENT, student_id INTEGER NOT NULL, course TEXT NOT NULL, attended_at TEXT DEFAULT CURRENT_TIMESTAMP, emotion TEXT, age TEXT, liveness TEXT, FOREIGN KEY(student_id) REFERENCES students(id));
    ''')
    con.executescript('''
    CREATE TABLE IF NOT EXISTS courses(code TEXT PRIMARY KEY,title TEXT NOT NULL,lecturer_id INTEGER,semester TEXT DEFAULT 'Semester 1');
    CREATE TABLE IF NOT EXISTS enrollments(student_id INTEGER NOT NULL,course_code TEXT NOT NULL,PRIMARY KEY(student_id,course_code));
    CREATE TABLE IF NOT EXISTS sessions(id INTEGER PRIMARY KEY AUTOINCREMENT,course_code TEXT NOT NULL,lecturer_id INTEGER NOT NULL,started_at TEXT DEFAULT CURRENT_TIMESTAMP,ended_at TEXT);
    CREATE TABLE IF NOT EXISTS attendance_events(id INTEGER PRIMARY KEY AUTOINCREMENT,session_id INTEGER NOT NULL,student_id INTEGER NOT NULL,checked_at TEXT DEFAULT CURRENT_TIMESTAMP,emotion TEXT,age TEXT,liveness TEXT,UNIQUE(session_id,student_id));
    CREATE TABLE IF NOT EXISTS student_actions(id INTEGER PRIMARY KEY AUTOINCREMENT,student_id INTEGER NOT NULL,action TEXT NOT NULL,note TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP);
    CREATE TABLE IF NOT EXISTS student_flags(student_id INTEGER PRIMARY KEY,barred INTEGER NOT NULL DEFAULT 0);
    ''')
    con.executescript('''
    CREATE INDEX IF NOT EXISTS idx_events_session ON attendance_events(session_id);
    CREATE INDEX IF NOT EXISTS idx_sessions_course ON sessions(course_code,ended_at);
    CREATE INDEX IF NOT EXISTS idx_enrollment_course ON enrollments(course_code);
    ''')
    for row in [(3,'admin','admin','Administrator','admin')]:
        con.execute('INSERT OR IGNORE INTO users VALUES(?,?,?,?,?)',(row[0],row[1],generate_password_hash(row[2]),row[3],row[4]))
    con.commit(); con.close()

def get_user(username):
    with connect() as c: return c.execute('SELECT * FROM users WHERE username=?',(username,)).fetchone()
def add_student(matric_no,name):
    with connect() as c:
        cur=c.execute('INSERT INTO students(matric_no,name) VALUES(?,?)',(matric_no,name)); c.commit(); return cur.lastrowid
def delete_student(student_id):
    with connect() as c:
        for table in ('attendance_events','attendance','enrollments','student_actions','student_flags'):
            c.execute(f'DELETE FROM {table} WHERE student_id=?',(student_id,))
        c.execute('DELETE FROM students WHERE id=?',(student_id,))
def students():
    with connect() as c: return c.execute('SELECT * FROM students ORDER BY name').fetchall()
def student_by_id(i):
    with connect() as c: return c.execute('SELECT * FROM students WHERE id=?',(i,)).fetchone()
def verify_password(user, password):
    if not user: return False
    stored=user['password']
    return check_password_hash(stored,password) if stored.startswith(('scrypt:', 'pbkdf2:')) else stored==password

def courses_for(lecturer_id=None):
    with connect() as c:
        if lecturer_id is None:
            return c.execute('SELECT c.*,u.name AS lecturer_name,(SELECT COUNT(*) FROM enrollments e WHERE e.course_code=c.code) AS enrolled FROM courses c LEFT JOIN users u ON u.id=c.lecturer_id ORDER BY c.code').fetchall()
        return c.execute('SELECT c.*,u.name AS lecturer_name,(SELECT COUNT(*) FROM enrollments e WHERE e.course_code=c.code) AS enrolled FROM courses c LEFT JOIN users u ON u.id=c.lecturer_id WHERE c.lecturer_id=? ORDER BY c.code',(lecturer_id,)).fetchall()

def current_user_id(username):
    u=get_user(username); return u['id'] if u else None

def create_course(code,title,lecturer_id,semester):
    with connect() as c: c.execute('INSERT INTO courses(code,title,lecturer_id,semester) VALUES(?,?,?,?)',(code,title,lecturer_id or None,semester))

def update_course(code,title,lecturer_id,semester):
    with connect() as c: c.execute('UPDATE courses SET title=?,lecturer_id=?,semester=? WHERE code=?',(title,lecturer_id or None,semester,code))

def remove_course(code):
    with connect() as c:
        if c.execute('SELECT 1 FROM sessions WHERE course_code=?',(code,)).fetchone(): return False
        c.execute('DELETE FROM enrollments WHERE course_code=?',(code,)); c.execute('DELETE FROM courses WHERE code=?',(code,)); return True

def enroll(student_id,code):
    with connect() as c: c.execute('INSERT OR IGNORE INTO enrollments(student_id,course_code) VALUES(?,?)',(student_id,code))

def unenroll(student_id,code):
    with connect() as c: c.execute('DELETE FROM enrollments WHERE student_id=? AND course_code=?',(student_id,code))

def student_courses(student_id):
    with connect() as c: return c.execute('SELECT c.* FROM courses c JOIN enrollments e ON c.code=e.course_code WHERE e.student_id=?',(student_id,)).fetchall()

def instructors():
    with connect() as c: return c.execute("SELECT id,username,name FROM users WHERE role='lecturer' ORDER BY name").fetchall()

def start_recorded_session(course,lecturer_id):
    with connect() as c:
        c.execute("UPDATE sqlite_sequence SET seq=COALESCE((SELECT MAX(id) FROM sessions),0) WHERE name='sessions'")
        cur=c.execute('INSERT INTO sessions(course_code,lecturer_id) VALUES(?,?)',(course,lecturer_id))
        return cur.lastrowid

def end_recorded_session(sid):
    with connect() as c: c.execute('UPDATE sessions SET ended_at=CURRENT_TIMESTAMP WHERE id=?',(sid,))

def mark_event(session_id,student_id,emotion=None,age=None):
    with connect() as c:
        permitted=c.execute('SELECT 1 FROM sessions a JOIN enrollments e ON e.course_code=a.course_code LEFT JOIN student_flags f ON f.student_id=e.student_id WHERE a.id=? AND e.student_id=? AND a.ended_at IS NULL AND COALESCE(f.barred,0)=0',(session_id,student_id)).fetchone()
        if not permitted: return False
        c.execute('INSERT OR IGNORE INTO attendance_events(session_id,student_id,emotion,age,liveness) VALUES(?,?,?,?,?)',(session_id,student_id,emotion,age,'live')); return True

def course_sessions(code):
    with connect() as c: return c.execute('SELECT * FROM sessions WHERE course_code=? ORDER BY id DESC',(code,)).fetchall()

def course_report(code,session_id=None):
    with connect() as c:
        if session_id is None:
            s=c.execute('SELECT id FROM sessions WHERE course_code=? ORDER BY id DESC LIMIT 1',(code,)).fetchone()
            session_id=s['id'] if s else -1
        return c.execute("""SELECT st.id,st.matric_no,st.name,e.checked_at,e.emotion,e.age,
             CASE WHEN e.id IS NULL THEN 'Absent' ELSE 'Present' END AS status
             FROM enrollments en JOIN students st ON st.id=en.student_id
             LEFT JOIN attendance_events e ON e.student_id=st.id AND e.session_id=?
             WHERE en.course_code=? ORDER BY st.name""",(session_id,code)).fetchall()

def student_summary():
    with connect() as c:
        return c.execute("""SELECT st.*,COALESCE(f.barred,0) AS barred,
          (SELECT COUNT(*) FROM enrollments en JOIN sessions ss ON ss.course_code=en.course_code WHERE en.student_id=st.id AND ss.ended_at IS NOT NULL) AS possible,
          (SELECT COUNT(*) FROM attendance_events ae JOIN sessions ss ON ss.id=ae.session_id WHERE ae.student_id=st.id AND ss.ended_at IS NOT NULL) AS attended
          FROM students st LEFT JOIN student_flags f ON f.student_id=st.id ORDER BY st.name""").fetchall()

def student_action(student_id,action,note=''):
    with connect() as c:
        c.execute('INSERT INTO student_actions(student_id,action,note) VALUES(?,?,?)',(student_id,action,note))
        if action in ('bar','unbar'):
            c.execute('INSERT INTO student_flags(student_id,barred) VALUES(?,?) ON CONFLICT(student_id) DO UPDATE SET barred=excluded.barred',(student_id,1 if action=='bar' else 0))

def student_history(student_id):
    with connect() as c: return c.execute('SELECT * FROM student_actions WHERE student_id=? ORDER BY id DESC',(student_id,)).fetchall()


def completed_sessions_count(lecturer_id=None):
    with connect() as c:
        if lecturer_id is None:
            return c.execute('SELECT COUNT(*) FROM sessions WHERE ended_at IS NOT NULL').fetchone()[0]
        return c.execute('SELECT COUNT(*) FROM sessions WHERE ended_at IS NOT NULL AND lecturer_id=?',(lecturer_id,)).fetchone()[0]

def latest_completed_rates(lecturer_id=None, limit=10):
    with connect() as c:
        q="""SELECT ss.id,ss.course_code AS code,ss.started_at,
        (SELECT COUNT(*) FROM enrollments en WHERE en.course_code=ss.course_code) AS total,
        (SELECT COUNT(*) FROM attendance_events ae WHERE ae.session_id=ss.id) AS present
        FROM sessions ss WHERE ss.ended_at IS NOT NULL"""
        params=[]
        if lecturer_id is not None: q+=' AND ss.lecturer_id=?'; params.append(lecturer_id)
        q+=' ORDER BY ss.id DESC LIMIT ?'; params.append(limit)
        rows=c.execute(q,params).fetchall()
        return [dict(id=r['id'],code=r['code'],started_at=r['started_at'],rate=round(r['present']*100/r['total'],1) if r['total'] else 0) for r in reversed(rows)]

def completed_course_stats(code):
    with connect() as c:
        total=c.execute('SELECT COUNT(*) FROM enrollments WHERE course_code=?',(code,)).fetchone()[0]
        completed=c.execute('SELECT COUNT(*) FROM sessions WHERE course_code=? AND ended_at IS NOT NULL',(code,)).fetchone()[0]
        sid=c.execute('SELECT id FROM sessions WHERE course_code=? AND ended_at IS NOT NULL ORDER BY id DESC LIMIT 1',(code,)).fetchone()
        present=c.execute('SELECT COUNT(*) FROM attendance_events WHERE session_id=?',(sid['id'],)).fetchone()[0] if sid else 0
        return dict(total=total,present=present,absent=max(0,total-present),percent=round(present*100/total,1) if total else 0,sessions=completed,completed=completed)

def at_risk_count():
    return sum(1 for s in student_summary() if s['possible'] and s['attended']*100/s['possible']<80)

def student_face_count(student_id):
    from config import FACES_DIR
    return len(list((FACES_DIR/str(student_id)).glob('*.jpg')))

def create_instructor(username,name,password):
    if not username or not name or len(password)<8: raise ValueError('Username, name, and password of at least 8 characters are required.')
    with connect() as c:
        c.execute('INSERT INTO users(username,password,name,role) VALUES(?,?,?,?)',(username.lower(),generate_password_hash(password),name,'lecturer'))

def recognized_students(session_id):
    with connect() as c:
        rows=c.execute("""SELECT st.matric_no,st.name,e.checked_at,e.emotion,e.liveness
            FROM attendance_events e JOIN students st ON st.id=e.student_id
            WHERE e.session_id=? ORDER BY e.checked_at DESC""",(session_id,)).fetchall()
        return [dict(r) for r in rows]


def delete_lecturer_session(session_id, lecturer_id):
    """Delete only a session owned by a lecturer still assigned to its course.
    Both records and events are removed in one transaction, including stale
    sessions left open by a previous shutdown (the route blocks live sessions).
    """
    with connect() as c:
        c.execute('BEGIN IMMEDIATE')
        row = c.execute(
            '''SELECT s.course_code FROM sessions s
               JOIN courses co ON co.code=s.course_code
               WHERE s.id=? AND s.lecturer_id=? AND co.lecturer_id=?''',
            (session_id, lecturer_id, lecturer_id)).fetchone()
        if row is None:
            return None
        c.execute('DELETE FROM attendance_events WHERE session_id=?', (session_id,))
        c.execute('DELETE FROM sessions WHERE id=?', (session_id,))
        return row['course_code']
