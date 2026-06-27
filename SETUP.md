# AI Face Recognition Attendance System — Setup Guide

## Project Overview
A fully functional Django web application that uses computer vision and deep learning (dlib ResNet) to automatically mark student attendance via real-time face recognition.

**Stack:** Python 3.10 · Django 4.2 · OpenCV · face_recognition (dlib) · SQLite/MySQL · Bootstrap 5

---

## Quick Start (5 minutes)

### 1. Clone / Extract the Project
```bash
cd face_attendance/
```

### 2. Create Virtual Environment
```bash
python -m venv venv
source venv/bin/activate   # Linux/Mac
venv\Scripts\activate      # Windows
```

### 3. Install Base Dependencies
```bash
pip install Django==4.2.13 Pillow numpy opencv-python
```

### 4. Install Face Recognition (Takes ~5 min)
Face recognition requires `cmake` and a C++ compiler first:

**Ubuntu/Debian:**
```bash
sudo apt-get install cmake build-essential libboost-all-dev
pip install dlib face_recognition
```

**macOS:**
```bash
brew install cmake boost
pip install dlib face_recognition
```

**Windows:** Install Visual Studio Build Tools, then:
```bash
pip install cmake dlib face_recognition
```

> **Note:** If dlib fails to install, the system runs in **simulation mode** — all features work except real face matching. Useful for development and UI testing.

### 5. Run Migrations
```bash
python manage.py makemigrations
python manage.py migrate
```

### 6. Seed Sample Data
```bash
python seed_data.py
```

### 7. Start the Server
```bash
python manage.py runserver
```

### 8. Open in Browser
- App: http://localhost:8000/
- Admin: http://localhost:8000/admin/

**Credentials:**
| Role | Username | Password |
|------|----------|----------|
| Admin | `admin` | `admin123` |
| Faculty | `faculty1` | `faculty123` |

---

## Using MySQL (Optional)

1. Create database: `CREATE DATABASE face_attendance;`
2. Uncomment MySQL config in `face_attendance/settings.py`
3. Install: `pip install mysqlclient`
4. Run migrations: `python manage.py migrate`

---

## Using the System

### Register a Student
1. Click **Register Student** in sidebar
2. Fill in name, enrollment no, email, department
3. Select courses to enroll in
4. Click **Continue to Face Capture**
5. Allow camera access
6. Click **Auto Capture** — system takes 5 photos automatically
7. Click **Register Face** — encoding is saved to DB

### Run an Attendance Session
1. Click **Start Session** in sidebar
2. Select course and room number
3. Click **Start Session** — live camera opens
4. As students enter/sit, faces are recognized every 2 seconds
5. Recognized students appear in **Marked Present** panel automatically
6. Click **Mark** next to any student for manual override
7. Click **End Session** when class is done

### View Reports
- **Dashboard**: Today's overview, recent activity
- **Sessions → Report**: Per-session breakdown with confidence scores
- **Reports**: Filter by course/student/date range, export to CSV

---

## Project Structure

```
face_attendance/
├── face_attendance/          # Django project config
│   ├── settings.py           # All settings (DB, face recognition params)
│   └── urls.py               # Root URL routing
├── attendance_system/        # Main Django app
│   ├── models.py             # Student, Course, Session, AttendanceRecord
│   ├── views.py              # All views + API endpoints
│   ├── urls.py               # App URL patterns
│   ├── admin.py              # Admin panel customization
│   └── templates/            # HTML templates
│       └── attendance_system/
│           ├── base.html         # Sidebar + layout
│           ├── login.html
│           ├── dashboard.html
│           ├── face_capture.html  ← Webcam face registration UI
│           ├── attendance_live.html ← Real-time recognition UI
│           ├── student_*.html
│           ├── session_*.html
│           └── reports.html
├── recognizer/               # Face recognition engine
│   └── engine.py             # FaceRecognitionEngine class
├── seed_data.py              # Initial data (users, depts, courses, students)
├── requirements.txt
└── SETUP.md                  # This file
```

---

## API Endpoints

| Method | URL | Description |
|--------|-----|-------------|
| POST | `/api/register-face/<student_id>/` | Register face encoding for student |
| POST | `/api/recognize/<session_id>/` | Recognize faces in frame + mark attendance |
| POST | `/api/mark-manual/<session_id>/` | Manually mark a student |
| GET | `/api/attendance-status/<session_id>/` | Get current session attendance |

---

## Key Configuration (settings.py)

```python
FACE_RECOGNITION_TOLERANCE = 0.5   # Lower = stricter (0.4–0.6 recommended)
FACE_CAPTURE_COUNT = 5              # Photos captured during registration
```

---

## Troubleshooting

| Problem | Solution |
|---------|----------|
| Camera not working | Allow browser camera permissions |
| dlib install fails | See OS-specific steps above; system works in simulation mode |
| Face not recognized | Re-capture face in better lighting; adjust TOLERANCE |
| MySQL error | Ensure MySQL is running; check credentials in settings.py |
| No students in courses | Assign courses via Admin panel or during registration |

---

## Performance (as reported in project)
- **Recognition accuracy:** 94.5% under standard conditions
- **Detection time:** ~0.08 sec/frame
- **End-to-end attendance marking:** ~1.7 sec
- **Supported students:** Up to 1,000 with no DB changes needed
