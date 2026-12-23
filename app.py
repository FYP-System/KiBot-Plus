from flask import Flask,render_template,request,redirect,url_for,session,Response,jsonify
import cv2,time,atexit,shutil,os
import csv, io, secrets, hmac
from chatbot import answer_question
import numpy as np
from uuid import uuid4
from flask import send_file
from camera.camera import Camera
from ai.face_detector import detect_faces
from ai.face_recognition import train_model,load_recognizer,recognize
from ai.liveness_detector import PassiveLiveness
from ai.emotion_detector import predict_emotion
from database.db import *
from config import FACES_DIR

app=Flask(__name__); app.secret_key=os.environ.get('KIBOT_SECRET_KEY','kibot-local-development-change-me')
cam=Camera(); session_running=False; current_session_id=None; current_lecturer_id=None; recognizer=None; live=PassiveLiveness(); last_mark={}
init_db()
def reload_recognizer():
    global recognizer; recognizer=load_recognizer()
reload_recognizer(); atexit.register(cam.release)
def require(role): return session.get('role')==role

@app.get('/')
def home():
    return render_template('home.html')

@app.route('/login',methods=['GET','POST'])
def login():
    error=None
    if request.method=='POST':
        u=get_user(request.form.get('username','').strip().lower()); pw=request.form.get('password',''); role=request.form.get('role','lecturer')
        if not verify_password(u,pw): error='Invalid username or password.'
        elif u['role']!=role: error='The selected role does not match this account.'
        else:
            session.update(username=u['username'],name=u['name'],role=u['role'])
            return redirect(url_for('admin_dashboard' if role=='admin' else 'lecturer_dashboard'))
    return render_template('login.html',error=error)

@app.route('/lecturer')
def lecturer_dashboard():
    if not require('lecturer'): return redirect(url_for('login'))
    uid=current_user_id(session['username']); assigned=courses_for(uid)
    trend=latest_completed_rates(uid)
    return render_template('lecturer/lecturer-dashboard.html',lecturer_name=session.get('name','Lecturer'),courses=assigned,stats=[dict(course=c,**completed_course_stats(c['code'])) for c in assigned],completed_count=completed_sessions_count(uid),trend=trend,latest_rate=trend[-1]['rate'] if trend else None)
@app.route('/admin')
def admin_dashboard():
    if not require('admin'): return redirect(url_for('login'))
    return render_template('admin/admin-dashboard.html',admin_name=session.get('name'),student_count=len(students()),course_count=len(courses_for()),completed_count=completed_sessions_count(),at_risk_count=at_risk_count(),stats=[dict(course=c,**completed_course_stats(c['code'])) for c in courses_for()])

@app.route('/students',methods=['GET','POST'])
def student_list():
    if not require('admin'): return redirect(url_for('login'))
    error=None
    if request.method=='POST':
        try:
            sid=add_student(request.form['matric_no'].strip(),request.form['name'].strip()); return redirect(url_for('upload_student' if request.form.get('method')=='upload' else 'capture_student',student_id=sid))
        except Exception: error='Please enter both fields. The matric number must be unique.'
    return render_template('admin/students.html',rows=student_summary(),error=error,face_counts={s['id']:student_face_count(s['id']) for s in students()})
@app.post('/students/<int:student_id>/delete')
def remove_student(student_id):
    if not require('admin'): return 'Unauthorized',403
    if session_running: return 'End the attendance session before deleting students.',409
    if student_by_id(student_id) is None: return 'Student not found',404
    shutil.rmtree(FACES_DIR/str(student_id),ignore_errors=True)
    delete_student(student_id); train_model(); reload_recognizer()
    return redirect(url_for('student_list'))
@app.route('/students/<int:student_id>/capture')
def capture_student(student_id):
    if not require('admin'): return redirect(url_for('login'))
    s=student_by_id(student_id); return render_template('admin/capture-student.html',student=s) if s else ('Not found',404)
@app.post('/api/students/<int:student_id>/capture')
def api_capture(student_id):
    if not require('admin'): return jsonify(ok=False,message='Unauthorized'),403
    if session_running: return jsonify(ok=False,message='Camera busy with an attendance session.'),409
    if student_by_id(student_id) is None: return jsonify(ok=False,message='Student not found'),404
    if not cam.open(): return jsonify(ok=False,message='Camera unavailable'),503
    ok,frame=cam.read()
    if not ok: return jsonify(ok=False,message='Camera could not be opened.'),500
    gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY); faces=detect_faces(gray)
    if len(faces)!=1: return jsonify(ok=False,message='Show exactly one face to the camera.'),400
    x,y,w,h=faces[0]; face=cv2.resize(gray[y:y+h,x:x+w],(200,200)); folder=FACES_DIR/str(student_id); folder.mkdir(parents=True,exist_ok=True)
    count=len(list(folder.glob('*.jpg')))+1
    if not cv2.imwrite(str(folder/f'{time.time_ns()}.jpg'),face): return jsonify(ok=False,message='Could not save face image.'),500
    return jsonify(ok=True,message=f'Captured image {count}. Model will update when a session starts.',count=count)
@app.route('/students/<int:student_id>/upload', methods=['GET','POST'])
def upload_student(student_id):
    if not require('admin'): return redirect(url_for('login'))
    student=student_by_id(student_id)
    if student is None: return 'Student not found',404
    messages=[]; saved=0
    if request.method=='POST':
        if session_running: return 'End the attendance session before uploading faces.',409
        files=request.files.getlist('photos')
        if not files or len(files)>25:
            messages.append('Select between 1 and 25 photos.')
        else:
            for i,photo in enumerate(files,1):
                try:
                    raw=photo.stream.read(8*1024*1024+1)
                    if not raw or len(raw)>8*1024*1024:
                        messages.append(f'Photo {i}: empty or exceeds 8 MB.'); continue
                    if not (raw.startswith(b'\xff\xd8\xff') or raw.startswith(b'\x89PNG\r\n\x1a\n')):
                        messages.append(f'Photo {i}: use JPEG or PNG.'); continue
                    gray=cv2.imdecode(np.frombuffer(raw,dtype=np.uint8),cv2.IMREAD_GRAYSCALE)
                    if gray is None or gray.size==0:
                        messages.append(f'Photo {i}: invalid image.'); continue
                    faces=detect_faces(gray)
                    if len(faces)!=1:
                        messages.append(f'Photo {i}: exactly one detectable face required.'); continue
                    x,y,w,h=faces[0]
                    face=cv2.resize(gray[y:y+h,x:x+w],(200,200))
                    folder=FACES_DIR/str(student_id); folder.mkdir(parents=True,exist_ok=True)
                    if not cv2.imwrite(str(folder/f'{uuid4().hex}.jpg'),face):
                        messages.append(f'Photo {i}: could not save face.'); continue
                    saved+=1
                except (cv2.error,OSError,ValueError):
                    messages.append(f'Photo {i}: could not process image.')
            if saved:
                try:
                    ok,msg=train_model(); reload_recognizer()
                    messages.append(f'{saved} face image(s) saved. {msg}')
                    if not ok: messages.append('Training incomplete; retry before attendance.')
                except Exception:
                    messages.append(f'{saved} face image(s) saved, but training failed. Retry training before attendance.')
    return render_template('admin/upload-student.html',student=student,messages=messages,count=student_face_count(student_id))

@app.post('/api/train')
def api_train():
    if not require('admin'): return jsonify(ok=False,message='Unauthorized'),403
    ok,msg=train_model(); reload_recognizer(); return jsonify(ok=ok,message=msg),200 if ok else 400

@app.route('/attendance-session')
def attendance_session():
    if not require('lecturer'): return redirect(url_for('login'))
    return render_template('lecturer/attendance-session.html',lecturer_name=session.get('name','Lecturer'),courses=courses_for(current_user_id(session['username'])))
@app.post('/start-session')
def start_session():
    global session_running,current_session_id,current_lecturer_id
    if not require('lecturer'): return jsonify(ok=False,message='Unauthorized'),403
    selected=request.form.get('course','')
    uid=current_user_id(session['username'])
    if selected not in [c['code'] for c in courses_for(uid)]: return jsonify(ok=False,message='Course not assigned to you.'),403
    if session_running: return jsonify(ok=False,message='Another session is active.'),409
    try:
        trained, training_message = train_model(); reload_recognizer()
    except Exception as exc:
        return jsonify(ok=False,message=f'Face model error: {exc}'),500
    if not cam.open(): return jsonify(ok=False,message='Camera could not be opened.'),500
    live.reset(); liveness_ready=live.load()
    current_lecturer_id=uid; current_session_id=start_recorded_session(selected,uid)
    last_mark.clear()
    session_running=True
    warning='' if liveness_ready else ' Liveness unavailable: run python setup_liveness.py on this computer, then restart KiBot+. Attendance remains blocked until verification succeeds.'
    return jsonify(ok=True,message=f'Attendance session started. {training_message}'+warning,session_id=current_session_id,liveness_ready=liveness_ready)
@app.post('/end-session')
def end_session():
    global session_running,current_session_id,current_lecturer_id
    if not require('lecturer'): return jsonify(ok=False,message='Unauthorized'),403
    if current_lecturer_id!=current_user_id(session['username']): return jsonify(ok=False,message='Not your session.'),403
    session_running=False
    if current_session_id: end_recorded_session(current_session_id)
    current_session_id=None; current_lecturer_id=None; cam.release(); return jsonify(ok=True,message='Attendance session ended.')

def generate_frames():
    while True:
        if not session_running: time.sleep(.1); continue
        ok,frame=cam.read()
        if not ok: time.sleep(.1); continue
        gray=cv2.cvtColor(frame,cv2.COLOR_BGR2GRAY)
        clean_frame=frame.copy()
        for box in detect_faces(gray):
            x,y,w,h=[int(v) for v in box]
            sid,distance=recognize(recognizer,gray,box) if recognizer is not None else (None,None)
            student=student_by_id(sid) if sid is not None else None
            emotion=predict_emotion(clean_frame,box)
            name='Unknown'; is_live,live_detail=live.check(clean_frame,box,sid if student else None); attendance='Not recorded'
            color=(0,165,255)
            if student:
                name=f"{student['name']} ({student['matric_no']})"
                color=(0,200,0) if is_live else (0,165,255)
                if sid in last_mark: attendance='Recorded'
                elif not is_live: attendance='Waiting for liveness'
                elif session_running and current_session_id:
                    if mark_event(current_session_id,sid,emotion,None):
                        last_mark[sid]=True; attendance='Recorded'
                    else: attendance='Not eligible for this course'
            elif recognizer is None: attendance='No trained faces'
            lines=[name, f"Emotion: {emotion or 'Unavailable'}", f"Liveness: {live_detail}", f"Attendance: {attendance}"]
            cv2.rectangle(frame,(x,y),(x+w,y+h),color,2)
            font=cv2.FONT_HERSHEY_SIMPLEX; scale=.52; step=22
            width=max(cv2.getTextSize(t,font,scale,1)[0][0] for t in lines)+12
            left=max(0,min(x,frame.shape[1]-width)); height=step*len(lines)+8
            top=y+h+3 if y+h+3+height<=frame.shape[0] else max(0,y-height-3)
            cv2.rectangle(frame,(left,top),(min(frame.shape[1]-1,left+width),min(frame.shape[0]-1,top+height)),(20,20,20),-1)
            for i,t in enumerate(lines):
                cv2.putText(frame,t,(left+6,top+18+i*step),font,scale,color if i==0 else (255,255,255),1,cv2.LINE_AA)
        ok,buf=cv2.imencode('.jpg',frame)
        if ok: yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'+buf.tobytes()+b'\r\n'
@app.route('/video-feed')
def video_feed():
    if not require('lecturer') or current_lecturer_id!=current_user_id(session['username']): return 'Unauthorized',403
    return Response(generate_frames(),mimetype='multipart/x-mixed-replace; boundary=frame')
@app.route('/capture-feed')
def capture_feed():
    if not require('admin'): return 'Unauthorized',403
    if session_running: return 'Camera is currently in an attendance session.',409
    if not cam.open(): return 'Camera unavailable',503
    def raw():
        while True:
            ok,f=cam.read()
            if not ok: time.sleep(.1); continue
            gray=cv2.cvtColor(f,cv2.COLOR_BGR2GRAY)
            for x,y,w,h in detect_faces(gray): cv2.rectangle(f,(x,y),(x+w,y+h),(255,255,255),2)
            ok,b=cv2.imencode('.jpg',f)
            if ok: yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n'+b.tobytes()+b'\r\n'
    return Response(raw(),mimetype='multipart/x-mixed-replace; boundary=frame')
@app.route('/api/session/recognized')
def session_recognized():
    if not require('lecturer') or current_lecturer_id!=current_user_id(session['username']):
        return jsonify(ok=False,message='Unauthorized'),403
    if current_session_id is None:
        return jsonify(ok=True,students=[])
    return jsonify(ok=True,students=recognized_students(current_session_id))

@app.route('/attendance-report')
def attendance_report():
    if session.get('role') not in ('lecturer','admin'): return redirect(url_for('login'))
    uid=current_user_id(session['username']) if session['role']=='lecturer' else None
    available=courses_for(uid); code=request.args.get('course',available[0]['code'] if available else '')
    if not available: return render_template('lecturer/attendance-report.html',courses=[],selected='',session_id=None,sessions=[],rows=[],stats=dict(total=0,present=0,absent=0,percent=0))
    if code not in [c['code'] for c in available]: return 'Forbidden',403
    sessions_list=course_sessions(code); sid=request.args.get('session',type=int)
    if sid and sid not in [x['id'] for x in sessions_list]: return 'Invalid session',400
    selected_session=next((s for s in sessions_list if s['id']==sid),None) if sid else (sessions_list[0] if sessions_list else None)
    if 'session_delete_token' not in session:
        session['session_delete_token']=secrets.token_urlsafe(32)
    report_message=session.pop('session_report_message',None)
    return render_template('lecturer/attendance-report.html',courses=available,selected=code,session_id=sid,sessions=sessions_list,rows=course_report(code,sid) if sessions_list else [],stats=completed_course_stats(code),selected_session=selected_session,viewer_id=uid,active_session_id=current_session_id if session_running else None,deletion_token=session['session_delete_token'],report_message=report_message)

@app.post('/attendance-report/session/<int:session_id>/delete')
def delete_attendance_session(session_id):
    if not require('lecturer'): return 'Unauthorized',403
    uid=current_user_id(session.get('username'))
    token=session.get('session_delete_token','')
    if uid is None or not token or not hmac.compare_digest(token.encode(),request.form.get('csrf_token','').encode()):
        return 'Forbidden',403
    if current_session_id==session_id:
        return 'End the live attendance session before deleting it.',409
    code=delete_lecturer_session(session_id,uid)
    if code is None: return 'Session not found or not assigned to you.',404
    session['session_report_message']=f'Session #{session_id} and its attendance records were deleted.'
    return redirect(url_for('attendance_report',course=code))

@app.post('/api/chatbot')
def chatbot_query():
    data=request.get_json(silent=True)
    if not isinstance(data,dict) or not isinstance(data.get('question'),str):
        return jsonify(answer='Please enter a question about KiBot+.'),400
    question=data['question'].strip()
    if not question or len(question)>500:
        return jsonify(answer='Please ask a question of up to 500 characters.'),400
    history=data.get('history',[])
    if not isinstance(history,list): history=[]
    history=[item['content'][:500] for item in history[-4:] if isinstance(item,dict) and item.get('role')=='user' and isinstance(item.get('content'),str)]
    reply,mode=answer_question(question,history)
    return jsonify(answer=reply,mode=mode)
@app.get('/attendance-report/export')
def export_attendance_report():
    role=session.get('role')
    if role not in ('lecturer','admin'): return redirect(url_for('login'))
    uid=current_user_id(session.get('username')) if role=='lecturer' else None
    if role=='lecturer' and uid is None: return 'Forbidden',403
    available=courses_for(uid)
    code=request.args.get('course',available[0]['code'] if available else '')
    if code not in [c['code'] for c in available]: return 'Forbidden',403
    sessions_list=course_sessions(code)
    if not sessions_list: return 'No sessions recorded',400
    raw_sid=request.args.get('session','')
    try: sid=int(raw_sid) if raw_sid else sessions_list[0]['id']
    except ValueError: return 'Invalid session',400
    if sid not in [x['id'] for x in sessions_list]: return 'Invalid session',400
    def safe_cell(value):
        text=str(value) if value is not None else ''
        if text.lstrip().startswith(('=','+','-','@')) or text.startswith(('\t','\r','\n')):
            return "'"+text
        return text
    output=io.StringIO(newline='')
    writer=csv.writer(output)
    writer.writerow(['Course code','Session ID','Matric no.','Name','Status','Check-in (UTC)','Expression label'])
    for r in course_report(code,sid):
        writer.writerow([safe_cell(v) for v in (code,sid,r['matric_no'],r['name'],r['status'],r['checked_at'],r['emotion'])])
    filename_code=''.join(c for c in code if c.isascii() and (c.isalnum() or c in '-_')) or 'course'
    response=send_file(io.BytesIO(output.getvalue().encode('utf-8-sig')),mimetype='text/csv',as_attachment=True,download_name=f'KiBot+_{filename_code}_session_{sid}.csv',max_age=0)
    response.headers['Cache-Control']='no-store'
    return response

@app.route('/daily-summary')
def daily_summary():
    if not require('lecturer'): return redirect(url_for('login'))
    items=[dict(course=c,**completed_course_stats(c['code'])) for c in courses_for(current_user_id(session['username']))]
    return render_template('lecturer/daily-summary.html',items=items)

@app.route('/my-courses')
def my_courses():
    if not require('lecturer'): return redirect(url_for('login'))
    return render_template('lecturer/my-courses.html',courses=courses_for(current_user_id(session['username'])))

@app.route('/admin/courses',methods=['GET','POST'])
def admin_courses():
    if not require('admin'): return redirect(url_for('login'))
    error=None
    if request.method=='POST':
        try:
            code=request.form['code'].strip().upper(); title=request.form['title'].strip()
            if not code or not title: raise ValueError('Code and title required')
            if request.form.get('mode')=='edit': update_course(code,title,request.form.get('lecturer_id'),request.form.get('semester','Semester 1'))
            else: create_course(code,title,request.form.get('lecturer_id'),request.form.get('semester','Semester 1'))
            return redirect(url_for('admin_courses'))
        except Exception as exc: error=str(exc)
    lecturer_rows=[dict(row) for row in instructors()]
    course_rows=[dict(row) for row in courses_for()]
    course_groups=[]
    for lecturer in lecturer_rows:
        assigned=[course for course in course_rows if course['lecturer_id']==lecturer['id']]
        if assigned:
            course_groups.append({'name':lecturer['name'],'username':lecturer['username'],'courses':assigned})
    known_lecturer_ids={lecturer['id'] for lecturer in lecturer_rows}
    unassigned=[course for course in course_rows if course['lecturer_id'] not in known_lecturer_ids]
    if unassigned:
        course_groups.append({'name':'Unassigned lecturer','username':None,'courses':unassigned})
    return render_template('admin/admin-courses.html',courses=course_rows,instructors=lecturer_rows,course_groups=course_groups,error=error)

@app.post('/admin/courses/<code>/delete')
def admin_delete_course(code):
    if not require('admin'): return 'Unauthorized',403
    if not remove_course(code): return 'Cannot delete a course with recorded sessions.',409
    return redirect(url_for('admin_courses'))

@app.route('/admin/students/<int:student_id>')
def student_profile(student_id):
    if not require('admin'): return redirect(url_for('login'))
    student=student_by_id(student_id)
    if not student: return 'Not found',404
    return render_template('admin/student-profile.html',student=student,courses=courses_for(),enrolled={c['code'] for c in student_courses(student_id)},history=student_history(student_id))

@app.post('/admin/students/<int:student_id>/enrollment')
def student_enrollment(student_id):
    if not require('admin'): return 'Unauthorized',403
    code=request.form.get('course',''); action=request.form.get('action')
    if code not in [c['code'] for c in courses_for()]: return 'Invalid course',400
    (enroll if action=='enroll' else unenroll)(student_id,code)
    return redirect(url_for('student_profile',student_id=student_id))

@app.post('/admin/students/<int:student_id>/action')
def admin_student_action(student_id):
    if not require('admin'): return 'Unauthorized',403
    action=request.form.get('action','')
    if action not in ('warn','bar','unbar'): return 'Invalid action',400
    student_action(student_id,action,request.form.get('note','').strip())
    return redirect(url_for('student_profile',student_id=student_id))

@app.route('/admin/instructors',methods=['POST'])
def admin_add_instructor():
    if not require('admin'): return 'Unauthorized',403
    try: create_instructor(request.form.get('username','').strip(),request.form.get('name','').strip(),request.form.get('password',''))
    except Exception as e: return f'Could not create lecturer: {e}',400
    return redirect(url_for('admin_courses'))

@app.route('/students/<int:student_id>/face')
def registered_face(student_id):
    if not require('admin'): return 'Unauthorized',403
    folder=FACES_DIR/str(student_id)
    faces=sorted(folder.glob('*.jpg'))
    if not faces: return 'No registered face',404
    return send_file(faces[0],mimetype='image/jpeg')

@app.route('/logout')
def logout():
    global session_running
    # Logging out must not terminate another instructor's active session.
    session.clear(); return redirect(url_for('login'))
if __name__=='__main__': app.run(host='0.0.0.0',port=5000,debug=False,threaded=True)
