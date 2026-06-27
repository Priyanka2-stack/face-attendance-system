from django.db import models
from django.contrib.auth.models import User
import numpy as np
import pickle


class Department(models.Model):
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=20, unique=True)

    def __str__(self):
        return self.name


class Student(models.Model):
    YEAR_CHOICES = [(i, f'Year {i}') for i in range(1, 6)]

    enrollment_no = models.CharField(max_length=30, unique=True)
    name = models.CharField(max_length=100)
    email = models.EmailField(unique=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    year = models.IntegerField(choices=YEAR_CHOICES, default=1)
    photo = models.ImageField(upload_to='student_photos/', null=True, blank=True)
    face_encoding = models.BinaryField(null=True, blank=True)
    is_registered = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def set_face_encoding(self, encoding_array):
        """Store numpy array as binary blob"""
        self.face_encoding = pickle.dumps(encoding_array)

    def get_face_encoding(self):
        """Retrieve numpy array from binary blob"""
        if self.face_encoding:
            return pickle.loads(bytes(self.face_encoding))
        return None

    def __str__(self):
        return f"{self.name} ({self.enrollment_no})"

    class Meta:
        ordering = ['name']


class Faculty(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE)
    employee_id = models.CharField(max_length=20, unique=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    phone = models.CharField(max_length=15, blank=True)

    def __str__(self):
        return f"{self.user.get_full_name()} ({self.employee_id})"


class Course(models.Model):
    course_name = models.CharField(max_length=100)
    course_code = models.CharField(max_length=20, unique=True)
    faculty = models.ForeignKey(Faculty, on_delete=models.SET_NULL, null=True)
    department = models.ForeignKey(Department, on_delete=models.SET_NULL, null=True)
    semester = models.IntegerField(default=1)
    students = models.ManyToManyField(Student, blank=True, related_name='courses')

    def __str__(self):
        return f"{self.course_code} - {self.course_name}"


class Session(models.Model):
    STATUS_CHOICES = [
        ('active', 'Active'),
        ('completed', 'Completed'),
        ('cancelled', 'Cancelled'),
    ]

    course = models.ForeignKey(Course, on_delete=models.CASCADE)
    session_date = models.DateField()
    start_time = models.TimeField()
    end_time = models.TimeField(null=True, blank=True)
    room_no = models.CharField(max_length=20, blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='active')
    created_by = models.ForeignKey(User, on_delete=models.SET_NULL, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.course.course_code} - {self.session_date} {self.start_time}"

    class Meta:
        ordering = ['-session_date', '-start_time']


class AttendanceRecord(models.Model):
    STATUS_CHOICES = [
        ('present', 'Present'),
        ('absent', 'Absent'),
        ('late', 'Late'),
    ]

    student = models.ForeignKey(Student, on_delete=models.CASCADE)
    session = models.ForeignKey(Session, on_delete=models.CASCADE)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='present')
    marked_at = models.DateTimeField(auto_now_add=True)
    confidence_score = models.FloatField(default=0.0)
    marked_by_system = models.BooleanField(default=True)

    class Meta:
        unique_together = ('student', 'session')
        ordering = ['-marked_at']

    def __str__(self):
        return f"{self.student.name} - {self.session} - {self.status}"
