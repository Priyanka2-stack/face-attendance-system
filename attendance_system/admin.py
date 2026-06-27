from django.contrib import admin
from .models import Student, Faculty, Course, Department, Session, AttendanceRecord


@admin.register(Department)
class DepartmentAdmin(admin.ModelAdmin):
    list_display = ['name', 'code']
    search_fields = ['name', 'code']


@admin.register(Student)
class StudentAdmin(admin.ModelAdmin):
    list_display = ['name', 'enrollment_no', 'email', 'department', 'year', 'is_registered']
    list_filter = ['department', 'year', 'is_registered']
    search_fields = ['name', 'enrollment_no', 'email']
    readonly_fields = ['created_at']


@admin.register(Faculty)
class FacultyAdmin(admin.ModelAdmin):
    list_display = ['user', 'employee_id', 'department']
    search_fields = ['user__first_name', 'user__last_name', 'employee_id']


@admin.register(Course)
class CourseAdmin(admin.ModelAdmin):
    list_display = ['course_code', 'course_name', 'faculty', 'department', 'semester']
    list_filter = ['department', 'semester']
    search_fields = ['course_code', 'course_name']
    filter_horizontal = ['students']


@admin.register(Session)
class SessionAdmin(admin.ModelAdmin):
    list_display = ['course', 'session_date', 'start_time', 'status', 'room_no']
    list_filter = ['status', 'session_date', 'course__department']
    search_fields = ['course__course_name', 'course__course_code']


@admin.register(AttendanceRecord)
class AttendanceRecordAdmin(admin.ModelAdmin):
    list_display = ['student', 'session', 'status', 'confidence_score', 'marked_at']
    list_filter = ['status', 'marked_by_system', 'session__course']
    search_fields = ['student__name', 'student__enrollment_no']
    readonly_fields = ['marked_at']


admin.site.site_header = "AI Attendance System"
admin.site.site_title = "Face Recognition Attendance"
admin.site.index_title = "Administration Panel"
