"""
Views for AI Face Recognition Attendance System
"""
import json
import base64
import logging
import csv
from io import BytesIO
from datetime import date, datetime, timedelta

import numpy as np
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout, authenticate
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, HttpResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from django.db.models import Count, Q
from django.utils import timezone

from .models import Student, Course, Session, AttendanceRecord, Faculty, Department
from recognizer.engine import get_engine, reload_engine, FACE_RECOGNITION_AVAILABLE

logger = logging.getLogger(__name__)


# ─── Authentication ─────────────────────────────────────────────────────────

def login_view(request):
    if request.user.is_authenticated:
        return redirect('dashboard')

    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, 'Invalid username or password.')

    return render(request, 'attendance_system/login.html')


@login_required
def logout_view(request):
    logout(request)
    return redirect('login')


# ─── Dashboard ───────────────────────────────────────────────────────────────

@login_required
def dashboard(request):
    today = date.today()

    # Stats for dashboard cards
    total_students = Student.objects.count()
    registered_students = Student.objects.filter(is_registered=True).count()
    total_courses = Course.objects.count()
    today_sessions = Session.objects.filter(session_date=today).count()
    active_sessions = Session.objects.filter(session_date=today, status='active').count()

    # Recent attendance (last 7 days)
    week_ago = today - timedelta(days=7)
    recent_records = AttendanceRecord.objects.filter(
        marked_at__date__gte=week_ago
    ).select_related('student', 'session__course').order_by('-marked_at')[:10]

    # Today's sessions
    sessions_today = Session.objects.filter(
        session_date=today
    ).select_related('course', 'created_by').order_by('-start_time')

    context = {
        'total_students': total_students,
        'registered_students': registered_students,
        'total_courses': total_courses,
        'today_sessions': today_sessions,
        'active_sessions': active_sessions,
        'recent_records': recent_records,
        'sessions_today': sessions_today,
        'face_recognition_available': FACE_RECOGNITION_AVAILABLE,
    }
    return render(request, 'attendance_system/dashboard.html', context)


# ─── Student Management ──────────────────────────────────────────────────────

@login_required
def student_list(request):
    query = request.GET.get('q', '')
    dept_filter = request.GET.get('dept', '')

    students = Student.objects.select_related('department').all()

    if query:
        students = students.filter(
            Q(name__icontains=query) |
            Q(enrollment_no__icontains=query) |
            Q(email__icontains=query)
        )
    if dept_filter:
        students = students.filter(department_id=dept_filter)

    departments = Department.objects.all()

    context = {
        'students': students,
        'departments': departments,
        'query': query,
        'dept_filter': dept_filter,
    }
    return render(request, 'attendance_system/student_list.html', context)


@login_required
def student_register(request):
    """Register a new student (form + face capture)."""
    departments = Department.objects.all()
    courses = Course.objects.all()

    if request.method == 'POST':
        enrollment_no = request.POST.get('enrollment_no', '').strip()
        name = request.POST.get('name', '').strip()
        email = request.POST.get('email', '').strip()
        dept_id = request.POST.get('department')
        year = request.POST.get('year', 1)
        course_ids = request.POST.getlist('courses')

        # Basic validation
        if not all([enrollment_no, name, email]):
            messages.error(request, 'Please fill in all required fields.')
            return render(request, 'attendance_system/student_register.html',
                          {'departments': departments, 'courses': courses})

        if Student.objects.filter(enrollment_no=enrollment_no).exists():
            messages.error(request, f'Enrollment number {enrollment_no} already exists.')
            return render(request, 'attendance_system/student_register.html',
                          {'departments': departments, 'courses': courses})

        try:
            dept = Department.objects.get(id=dept_id) if dept_id else None
            student = Student.objects.create(
                enrollment_no=enrollment_no,
                name=name,
                email=email,
                department=dept,
                year=year,
            )
            if course_ids:
                student.courses.set(Course.objects.filter(id__in=course_ids))

            messages.success(request, f'Student {name} registered successfully! Now capture their face.')
            return redirect('student_face_capture', student_id=student.id)

        except Exception as e:
            messages.error(request, f'Error registering student: {str(e)}')

    return render(request, 'attendance_system/student_register.html',
                  {'departments': departments, 'courses': courses})


@login_required
def student_face_capture(request, student_id):
    """Face capture page for a student."""
    student = get_object_or_404(Student, id=student_id)
    return render(request, 'attendance_system/face_capture.html', {'student': student})


@login_required
def student_detail(request, student_id):
    """View student details and attendance history."""
    student = get_object_or_404(Student, id=student_id)
    attendance_records = AttendanceRecord.objects.filter(
        student=student
    ).select_related('session__course').order_by('-marked_at')

    # Calculate attendance stats per course
    course_stats = []
    for course in student.courses.all():
        total_sessions = Session.objects.filter(course=course, status='completed').count()
        attended = AttendanceRecord.objects.filter(
            student=student, session__course=course, status='present'
        ).count()
        percentage = (attended / total_sessions * 100) if total_sessions > 0 else 0
        course_stats.append({
            'course': course,
            'total': total_sessions,
            'attended': attended,
            'percentage': round(percentage, 1),
        })

    context = {
        'student': student,
        'attendance_records': attendance_records,
        'course_stats': course_stats,
    }
    return render(request, 'attendance_system/student_detail.html', context)


# ─── API: Face Registration ───────────────────────────────────────────────────

@login_required
@require_http_methods(['POST'])
def api_register_face(request, student_id):
    """
    API endpoint: Register face encodings for a student.
    Expects JSON: { "frames": ["base64_image", ...] }
    """
    student = get_object_or_404(Student, id=student_id)

    try:
        data = json.loads(request.body)
        frames_b64 = data.get('frames', [])

        if not frames_b64:
            return JsonResponse({'success': False, 'error': 'No frames provided'}, status=400)

        # Decode base64 frames
        image_data_list = []
        for frame_b64 in frames_b64:
            # Strip data URL prefix if present
            if ',' in frame_b64:
                frame_b64 = frame_b64.split(',')[1]
            image_data_list.append(base64.b64decode(frame_b64))

        # Generate face encoding
        engine = get_engine()
        encoding = engine.encode_faces_from_multiple_images(image_data_list)

        if encoding is None:
            return JsonResponse({
                'success': False,
                'error': 'No face detected in the provided images. Please ensure the face is clearly visible.'
            }, status=400)

        # Save encoding to database
        student.set_face_encoding(encoding)
        student.is_registered = True
        student.save()

        # Reload engine with new encoding
        reload_engine()

        logger.info(f"Face registered for student: {student.name} ({student.enrollment_no})")
        return JsonResponse({
            'success': True,
            'message': f'Face registered successfully for {student.name}',
            'student_id': student.id,
        })

    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Face registration error: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


# ─── Session Management ───────────────────────────────────────────────────────

@login_required
def session_list(request):
    sessions = Session.objects.select_related(
        'course', 'created_by'
    ).order_by('-session_date', '-start_time')

    # Filter by date
    date_filter = request.GET.get('date', '')
    if date_filter:
        sessions = sessions.filter(session_date=date_filter)

    context = {'sessions': sessions, 'date_filter': date_filter}
    return render(request, 'attendance_system/session_list.html', context)


@login_required
def session_start(request):
    """Start a new attendance session."""
    courses = Course.objects.select_related('faculty').all()

    if request.method == 'POST':
        course_id = request.POST.get('course')
        room_no = request.POST.get('room_no', '')

        try:
            course = Course.objects.get(id=course_id)
            session = Session.objects.create(
                course=course,
                session_date=date.today(),
                start_time=datetime.now().time(),
                room_no=room_no,
                status='active',
                created_by=request.user,
            )
            messages.success(request, f'Session started for {course.course_name}')
            return redirect('attendance_live', session_id=session.id)

        except Course.DoesNotExist:
            messages.error(request, 'Invalid course selected.')
        except Exception as e:
            messages.error(request, f'Error starting session: {str(e)}')

    return render(request, 'attendance_system/session_start.html', {'courses': courses})


@login_required
def attendance_live(request, session_id):
    """Live attendance marking page with face recognition."""
    session = get_object_or_404(Session, id=session_id)
    enrolled_students = session.course.students.all()
    attendance_records = AttendanceRecord.objects.filter(
        session=session
    ).select_related('student')

    marked_student_ids = set(attendance_records.values_list('student_id', flat=True))
    not_marked = enrolled_students.exclude(id__in=marked_student_ids)

    context = {
        'session': session,
        'enrolled_students': enrolled_students,
        'attendance_records': attendance_records,
        'not_marked': not_marked,
        'face_recognition_available': FACE_RECOGNITION_AVAILABLE,
    }
    return render(request, 'attendance_system/attendance_live.html', context)


@login_required
def session_end(request, session_id):
    """End an active session."""
    session = get_object_or_404(Session, id=session_id)
    if request.method == 'POST':
        session.status = 'completed'
        session.end_time = datetime.now().time()
        session.save()
        messages.success(request, 'Session ended successfully.')
        return redirect('session_report', session_id=session_id)
    return redirect('attendance_live', session_id=session_id)


# ─── API: Face Recognition During Session ────────────────────────────────────

@login_required
@require_http_methods(['POST'])
def api_recognize(request, session_id):
    """
    API endpoint: Recognize faces in a frame and mark attendance.
    Expects JSON: { "frame": "base64_image" }
    """
    session = get_object_or_404(Session, id=session_id)

    if session.status != 'active':
        return JsonResponse({'success': False, 'error': 'Session is not active'}, status=400)

    try:
        data = json.loads(request.body)
        frame_b64 = data.get('frame', '')

        if not frame_b64:
            return JsonResponse({'success': False, 'error': 'No frame provided'}, status=400)

        if ',' in frame_b64:
            frame_b64 = frame_b64.split(',')[1]

        import cv2
        image_bytes = base64.b64decode(frame_b64)
        nparr = np.frombuffer(image_bytes, np.uint8)
        frame = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        if frame is None:
            return JsonResponse({'success': False, 'error': 'Invalid image'}, status=400)

        # Run recognition
        engine = get_engine()
        results = engine.recognize_faces_in_frame(frame)

        # Mark attendance for recognized students
        newly_marked = []
        for result in results:
            if result['matched'] and result['student_id']:
                student_id = result['student_id']
                # Check if already marked in this session
                record, created = AttendanceRecord.objects.get_or_create(
                    student_id=student_id,
                    session=session,
                    defaults={
                        'status': 'present',
                        'confidence_score': result['confidence'],
                        'marked_by_system': True,
                    }
                )
                if created:
                    newly_marked.append({
                        'student_id': student_id,
                        'name': result['name'],
                        'confidence': result['confidence'],
                    })

        return JsonResponse({
            'success': True,
            'results': results,
            'newly_marked': newly_marked,
            'face_count': len(results),
        })

    except json.JSONDecodeError:
        return JsonResponse({'success': False, 'error': 'Invalid JSON'}, status=400)
    except Exception as e:
        logger.error(f"Recognition error: {str(e)}")
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


@login_required
@require_http_methods(['POST'])
def api_mark_manual(request, session_id):
    """Manually mark attendance for a student."""
    session = get_object_or_404(Session, id=session_id)

    try:
        data = json.loads(request.body)
        student_id = data.get('student_id')
        status = data.get('status', 'present')

        student = get_object_or_404(Student, id=student_id)
        record, created = AttendanceRecord.objects.get_or_create(
            student=student,
            session=session,
            defaults={'status': status, 'marked_by_system': False}
        )

        if not created:
            record.status = status
            record.marked_by_system = False
            record.save()

        return JsonResponse({
            'success': True,
            'created': created,
            'student_name': student.name,
            'status': status,
        })

    except Exception as e:
        return JsonResponse({'success': False, 'error': str(e)}, status=500)


# ─── Reports ─────────────────────────────────────────────────────────────────

@login_required
def session_report(request, session_id):
    """Detailed report for a single session."""
    session = get_object_or_404(Session, id=session_id)
    enrolled_students = session.course.students.all()
    records = AttendanceRecord.objects.filter(session=session).select_related('student')

    marked_ids = {r.student_id: r for r in records}
    student_data = []
    for s in enrolled_students:
        record = marked_ids.get(s.id)
        student_data.append({
            'student': s,
            'record': record,
            'status': record.status if record else 'absent',
        })

    present_count = sum(1 for d in student_data if d['status'] == 'present')
    absent_count = len(student_data) - present_count

    context = {
        'session': session,
        'student_data': student_data,
        'present_count': present_count,
        'absent_count': absent_count,
        'total': len(student_data),
    }
    return render(request, 'attendance_system/session_report.html', context)


@login_required
def reports(request):
    """Attendance reports with filters."""
    courses = Course.objects.all()
    students = Student.objects.all()

    # Filter parameters
    course_id = request.GET.get('course', '')
    student_id = request.GET.get('student', '')
    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')

    records = AttendanceRecord.objects.select_related(
        'student', 'session__course'
    ).order_by('-marked_at')

    if course_id:
        records = records.filter(session__course_id=course_id)
    if student_id:
        records = records.filter(student_id=student_id)
    if from_date:
        records = records.filter(session__session_date__gte=from_date)
    if to_date:
        records = records.filter(session__session_date__lte=to_date)

    # Export CSV
    if request.GET.get('export') == 'csv':
        return export_attendance_csv(records)

    context = {
        'records': records[:100],
        'courses': courses,
        'students': students,
        'course_id': course_id,
        'student_id': student_id,
        'from_date': from_date,
        'to_date': to_date,
        'total_records': records.count(),
    }
    return render(request, 'attendance_system/reports.html', context)


def export_attendance_csv(records):
    """Export attendance records as CSV."""
    response = HttpResponse(content_type='text/csv')
    response['Content-Disposition'] = 'attachment; filename="attendance_report.csv"'

    writer = csv.writer(response)
    writer.writerow(['Student Name', 'Enrollment No', 'Course', 'Date', 'Status', 'Confidence', 'Marked At'])

    for record in records:
        writer.writerow([
            record.student.name,
            record.student.enrollment_no,
            record.session.course.course_name,
            record.session.session_date,
            record.status,
            f"{record.confidence_score:.2f}",
            record.marked_at.strftime('%Y-%m-%d %H:%M:%S'),
        ])

    return response


@login_required
def api_attendance_status(request, session_id):
    """Get current attendance status for a session."""
    session = get_object_or_404(Session, id=session_id)
    records = AttendanceRecord.objects.filter(session=session).select_related('student')

    data = [{
        'student_id': r.student.id,
        'name': r.student.name,
        'enrollment_no': r.student.enrollment_no,
        'status': r.status,
        'confidence': r.confidence_score,
        'marked_at': r.marked_at.strftime('%H:%M:%S'),
    } for r in records]

    return JsonResponse({'records': data, 'count': len(data)})
