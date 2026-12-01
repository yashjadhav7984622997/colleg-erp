"""
Management command: python manage.py seed_demo_data
Creates fictional demo data. Idempotent — safe to run multiple times.

Demo credentials:
  Admin:    admin / Admin@123
  Faculty:  faculty1 / Faculty@123, faculty2 / Faculty@123
  Students: student1..student10 / Student@123
"""
import datetime
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.db import transaction
from apps.accounts.models import User
from apps.students.models import Student
from apps.faculty.models import Faculty
from apps.academics.models import Course, Subject
from apps.attendance.models import Attendance
from apps.assignments.models import Assignment, AssignmentSubmission
from apps.examinations.models import Examination, Result
from apps.fees.models import Fee, FeePayment


class Command(BaseCommand):
    help = 'Seed database with fictional demo data.'

    def handle(self, *args, **options):
        with transaction.atomic():
            self.stdout.write('Seeding demo data...')
            admin = self._create_admin()
            faculty1, fac1 = self._create_faculty(1)
            faculty2, fac2 = self._create_faculty(2)
            course1 = self._create_course('MCA', 'Master of Computer Applications', 3, 6)
            course2 = self._create_course('BCA', 'Bachelor of Computer Applications', 3, 6)
            sub1 = self._create_subject('MCA101', 'Data Structures', course1, 1, fac1)
            sub2 = self._create_subject('MCA102', 'Database Management', course1, 1, fac2)
            sub3 = self._create_subject('BCA101', 'Programming Fundamentals', course2, 1, fac1)
            students = []
            for i in range(1, 11):
                course = course1 if i <= 7 else course2
                s, st = self._create_student(i, course)
                students.append((s, st))
            # Attendance
            today = datetime.date.today()
            for s, st in students[:7]:
                for d_offset in range(5):
                    d = today - datetime.timedelta(days=d_offset)
                    status = 'PRESENT' if d_offset % 3 != 2 else 'ABSENT'
                    Attendance.objects.get_or_create(
                        student=st, subject=sub1, attendance_date=d,
                        defaults={'status': status, 'marked_by': fac1}
                    )
            # Assignment
            a1, _ = Assignment.objects.get_or_create(
                title='Data Structures Assignment 1',
                defaults={
                    'description': 'Implement a binary search tree with insert, delete and search operations.',
                    'subject': sub1, 'assigned_by': fac1,
                    'assigned_date': today - datetime.timedelta(days=10),
                    'due_date': today + datetime.timedelta(days=5),
                    'max_marks': 20,
                }
            )
            # Submissions
            for s, st in students[:3]:
                AssignmentSubmission.objects.get_or_create(
                    assignment=a1, student=st,
                    defaults={'submission_text': 'Here is my solution.', 'status': 'SUBMITTED'}
                )
            # Examination
            exam1, _ = Examination.objects.get_or_create(
                exam_name='Internal Test 1',
                defaults={
                    'exam_type': 'INTERNAL', 'subject': sub1,
                    'exam_date': today - datetime.timedelta(days=15),
                    'maximum_marks': 25, 'academic_year': '2024-25', 'is_published': True,
                }
            )
            marks = [22, 18, 20, 15, 23, 10, 24]
            for (s, st), m in zip(students[:7], marks):
                r, _ = Result.objects.get_or_create(
                    examination=exam1, student=st,
                    defaults={'obtained_marks': Decimal(str(m)), 'entered_by': fac1}
                )
                if not r.grade:
                    r.grade = r.calculate_grade()
                    r.save()
            # Fees
            for s, st in students:
                fee, _ = Fee.objects.get_or_create(
                    student=st, academic_year='2024-25',
                    defaults={'total_fee': Decimal('75000.00'), 'due_date': datetime.date(2025, 6, 30)}
                )
                if fee.payments.count() == 0:
                    FeePayment.objects.create(
                        fee=fee, amount=Decimal('40000.00'),
                        payment_date=today - datetime.timedelta(days=20),
                        payment_method='ONLINE', transaction_reference=f'TXN{st.enrollment_number}01',
                        recorded_by=admin,
                    )
            self.stdout.write(self.style.SUCCESS('Demo data seeded successfully!'))
            self.stdout.write('\nDemo credentials:')
            self.stdout.write('  Admin:    admin / Admin@123')
            self.stdout.write('  Faculty:  faculty1 / Faculty@123')
            self.stdout.write('  Students: student1..student10 / Student@123')

    def _create_admin(self):
        user, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@college.edu',
                'first_name': 'System',
                'last_name': 'Admin',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            }
        )
        user.set_password('Admin@123')
        user.save()
        self.stdout.write(f'  Admin: {user.username}')
        return user

    def _create_faculty(self, num):
        user, _ = User.objects.get_or_create(
            username=f'faculty{num}',
            defaults={
                'email': f'faculty{num}@college.edu',
                'first_name': f'Faculty{num}',
                'last_name': 'Member',
                'role': User.Role.FACULTY,
            }
        )
        user.set_password('Faculty@123')
        user.save()
        fac, _ = Faculty.objects.get_or_create(
            employee_id=f'EMP{num:03d}',
            defaults={
                'user': user,
                'full_name': f'Dr. Faculty{num} Member',
                'email': f'faculty{num}@college.edu',
                'phone_number': f'9{num:09d}',
                'department': 'Computer Science' if num == 1 else 'Information Technology',
                'designation': 'Assistant Professor',
                'joining_date': datetime.date(2020, 6, 1),
                'qualification': 'Ph.D. Computer Science',
            }
        )
        self.stdout.write(f'  Faculty: {user.username}')
        return user, fac

    def _create_course(self, code, name, duration, semesters):
        course, _ = Course.objects.get_or_create(
            course_code=code,
            defaults={
                'course_name': name,
                'duration': duration,
                'total_semesters': semesters,
                'is_active': True,
            }
        )
        return course

    def _create_subject(self, code, name, course, semester, faculty):
        sub, _ = Subject.objects.get_or_create(
            subject_code=code,
            defaults={
                'subject_name': name,
                'course': course,
                'semester': semester,
                'assigned_faculty': faculty,
                'credits': 4,
            }
        )
        return sub

    def _create_student(self, num, course):
        username = f'student{num}'
        enrollment = f'EN2024{num:04d}'
        user, _ = User.objects.get_or_create(
            username=username,
            defaults={
                'email': f'student{num}@college.edu',
                'first_name': f'Student{num}',
                'last_name': 'Demo',
                'role': User.Role.STUDENT,
            }
        )
        user.set_password('Student@123')
        user.save()
        st, _ = Student.objects.get_or_create(
            enrollment_number=enrollment,
            defaults={
                'user': user,
                'full_name': f'Student{num} Demo',
                'date_of_birth': datetime.date(2000 + num, 1, 15),
                'gender': 'M' if num % 2 == 0 else 'F',
                'email': f'student{num}@college.edu',
                'phone_number': f'8{num:09d}',
                'address': f'{num} Demo Street, Demo City, India',
                'course': course,
                'semester': 1,
                'admission_date': datetime.date(2024, 7, 1),
            }
        )
        self.stdout.write(f'  Student: {username}')
        return user, st
