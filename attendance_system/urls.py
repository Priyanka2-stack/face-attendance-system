from django.urls import path
from . import views

urlpatterns = [
    # Auth
    path('', views.dashboard, name='dashboard'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),

    # Dashboard
    path('dashboard/', views.dashboard, name='dashboard'),

    # Students
    path('students/', views.student_list, name='student_list'),
    path('students/register/', views.student_register, name='student_register'),
    path('students/<int:student_id>/', views.student_detail, name='student_detail'),
    path('students/<int:student_id>/face-capture/', views.student_face_capture, name='student_face_capture'),

    # Sessions
    path('sessions/', views.session_list, name='session_list'),
    path('sessions/start/', views.session_start, name='session_start'),
    path('sessions/<int:session_id>/live/', views.attendance_live, name='attendance_live'),
    path('sessions/<int:session_id>/end/', views.session_end, name='session_end'),
    path('sessions/<int:session_id>/report/', views.session_report, name='session_report'),

    # Reports
    path('reports/', views.reports, name='reports'),

    # APIs
    path('api/register-face/<int:student_id>/', views.api_register_face, name='api_register_face'),
    path('api/recognize/<int:session_id>/', views.api_recognize, name='api_recognize'),
    path('api/mark-manual/<int:session_id>/', views.api_mark_manual, name='api_mark_manual'),
    path('api/attendance-status/<int:session_id>/', views.api_attendance_status, name='api_attendance_status'),
]
