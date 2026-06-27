"""
Database seeder - creates initial admin user, departments, courses, and sample students.
Run: python seed_data.py
"""
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'face_attendance.settings')
django.setup()

from django.contrib.auth.models import User
from attendance_system.models import Department, Faculty, Course, Student

print("🌱 Seeding database...")

# Admin user
if not User.objects.filter(username='admin').exists():
    admin = User.objects.create_superuser('admin', 'admin@university.edu', 'admin123')
    admin.first_name = 'System'
    admin.last_name = 'Administrator'
    admin.save()
    print("✓ Created admin user: admin / admin123")

# Faculty user
if not User.objects.filter(username='faculty1').exists():
    fac_user = User.objects.create_user('faculty1', 'faculty@university.edu', 'faculty123')
    fac_user.first_name = 'Anurag'
    fac_user.last_name = 'Goel'
    fac_user.save()
    print("✓ Created faculty user: faculty1 / faculty123")

# Departments
depts = [
    ('Computer Science & Engineering', 'CSE'),
    ('Information Technology', 'IT'),
    ('Electronics & Communication', 'ECE'),
    ('Master of Computer Applications', 'MCA'),
]
dept_objs = {}
for name, code in depts:
    dept, _ = Department.objects.get_or_create(code=code, defaults={'name': name})
    dept_objs[code] = dept
    print(f"✓ Department: {name}")

# Faculty profile
mca_dept = dept_objs['MCA']
fac_user = User.objects.get(username='faculty1')
faculty, _ = Faculty.objects.get_or_create(
    user=fac_user,
    defaults={'employee_id': 'FAC001', 'department': mca_dept}
)

# Courses
courses_data = [
    ('Machine Learning', 'MCA501', 5),
    ('Advanced Python Programming', 'MCA502', 5),
    ('Data Structures & Algorithms', 'MCA301', 3),
    ('Web Technologies', 'MCA401', 4),
    ('Database Management Systems', 'MCA302', 3),
]
course_objs = []
for name, code, sem in courses_data:
    course, _ = Course.objects.get_or_create(
        course_code=code,
        defaults={'course_name': name, 'faculty': faculty, 'department': mca_dept, 'semester': sem}
    )
    course_objs.append(course)
    print(f"✓ Course: {code} - {name}")

# Sample students
students_data = [
    ('Priyanka Manav Ghosh', 'O24MCA110865', 'priyanka@student.cu.ac.in', 2),
    ('Rahul Kumar Singh', 'O24MCA110866', 'rahul@student.cu.ac.in', 2),
    ('Ananya Sharma', 'O24MCA110867', 'ananya@student.cu.ac.in', 2),
    ('Mohammed Ali Khan', 'O24MCA110868', 'mali@student.cu.ac.in', 2),
    ('Sneha Patel', 'O24MCA110869', 'sneha@student.cu.ac.in', 2),
    ('Arjun Nair', 'O24MCA110870', 'arjun@student.cu.ac.in', 2),
    ('Deepika Reddy', 'O24MCA110871', 'deepika@student.cu.ac.in', 2),
    ('Suresh Babu', 'O24MCA110872', 'suresh@student.cu.ac.in', 2),
]

for name, enrollment, email, year in students_data:
    student, created = Student.objects.get_or_create(
        enrollment_no=enrollment,
        defaults={'name': name, 'email': email, 'department': mca_dept, 'year': year}
    )
    if created:
        student.courses.set(course_objs[:3])  # Enroll in first 3 courses
        print(f"✓ Student: {name}")

print("\n✅ Database seeded successfully!")
print("\nLogin credentials:")
print("  Admin:   admin / admin123")
print("  Faculty: faculty1 / faculty123")
print("\nRun the server with: python manage.py runserver")
print("Access at: http://localhost:8000/")
