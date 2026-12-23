# KiBot+ — KICT Smart Attendance and Emotion Recognition System (prototype)

## Folder layout
- `app.py` — Flask routes, camera and session logic
- `database/db.py` — SQLite tables and queries (database is created automatically)
- `templates/admin/` — administrator pages
- `templates/lecturer/` — lecturer pages
- `templates/base.html` — shared sidebar/navigation
- `static/dashboard.css`, `static/dashboard.js` — new responsive interface
- `ai/`, `camera/` — existing experimental recognition and camera code

## First run on Raspberry Pi (64-bit OS)
```bash
sudo apt update
sudo apt install -y python3-venv
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python setup_liveness.py
python app.py
```
Open http://127.0.0.1:5000 on the host computer, or http://<PI-IP>:5000 on the same LAN.

## First run on Windows (64-bit Python 3.11 or 3.12 recommended)
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe setup_liveness.py
.\.venv\Scripts\python.exe app.py
```
Open http://127.0.0.1:5000. Using the venv Python directly avoids PowerShell activation-policy errors. If dependencies and liveness already work on this computer, you only need the final command. The webcam must be connected to, and accessible by, the computer running Flask. The same attendance and liveness logic is used on both platforms.

## Getting started
1. Log in as `admin` / `admin` **only for local testing**. Change this password before using with real student data.
2. Go to Admin → Courses. Register instructor accounts first, then create courses and assign them to the appropriate lecturer. The registered course list is grouped by lecturer.
3. Go to Admin → Students, register a student, capture 15–25 images, and train the face model.
4. Open the student's Manage page to enroll them in the relevant course(s).
5. Log out, then log in as the instructor. Start a session for an assigned course.
6. Lecturers can delete their own inactive test sessions in Attendance report by selecting the course and session, pressing Delete session and confirming. The session and its attendance events are permanently deleted. End an active session first.
7. The dashboards and reports read real enrollment and recorded attendance events. No demo students, attendance or sample charts are inserted. A Back button is available throughout the administrator and lecturer portal to return to the previous page (or the role dashboard when opened directly).

SQLite is created automatically at `data/kibot.db`. The first launch creates **only the admin account**; the old sample lecturers and courses are not inserted on a fresh database. If an existing database is present, it is preserved. Back up `data/kibot.db`, `student_faces/`, `models/` and `vendor/` before updating code.

## Conversational project assistant
The chatbot accepts free-text questions and follow-ups by retrieving code-aligned project knowledge. It works offline immediately and has no access to student records, passwords or attendance data. It is not a full language model in offline mode.

For generative answers to more varied KiBot+ questions, install Ollama on a compatible computer, start its local server, and download a model that fits its memory (for example, `ollama pull qwen2.5:3b`). See https://docs.ollama.com/quickstart. In the same terminal used to run KiBot+, configure the model name before starting Flask:
```powershell
$env:KIBOT_CHAT_MODEL="qwen2.5:3b"
.\.venv\Scripts\python.exe app.py
```
Linux / Raspberry Pi:
```bash
export KIBOT_CHAT_MODEL=qwen2.5:3b
source .venv/bin/activate && python app.py
```
Default Ollama URL is http://127.0.0.1:11434. For a Pi with limited RAM, you can configure `KIBOT_CHAT_URL` to point to a trusted model server on your private LAN instead (configure that server separately to accept private-LAN access; do not expose it publicly). If the optional AI is unavailable, the chatbot falls back to offline answers. AI responses can be imperfect and need review. Do not submit personal data through the assistant.

## Known limitations and safety
- The current face recognition uses experimental LBPH and MiniFASNetV2 passive liveness is experimental and requires camera-specific validation. Do not use it for consequential real attendance without testing and manual review.
- Facial expression classification uses a bundled FER-2013 CNN with LiteRT (or an installed compatible tflite_runtime). It reports expression categories, not internal emotional states. Unknown indicates unavailable prediction. Age estimation is not included.
- Admin warnings are stored in the database; they do not send emails. Bar/unbar is manual.
- No late/on-time classification, excuses, enrollment history snapshots, or student self-service are implemented.
- Timestamps are stored in UTC. Attendance counts are based on completed sessions; during an active session, the report may show provisional results.
- Camera handling is single-process. Run one Flask process for local testing. Do not expose this development server to the public Internet.
- Use a strong `KIBOT_SECRET_KEY` environment variable and change the admin password before deployment. Biometric images require informed consent, limited retention and secure storage.

## Subsequent runs
```bash
cd ~/KiBot_FYP_code
source .venv/bin/activate && python app.py
```
For an existing installation, preserve the virtual environment, database, face images, trained LBPH model and vendor directory. Install missing dependencies only. Do not rerun liveness setup if it already works.
