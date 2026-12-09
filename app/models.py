from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db, login_manager


class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    invite_code = db.Column(db.String(10), unique=True, nullable=False)
    start_week = db.Column(db.String(10), default="blue")  # НОВОЕ ПОЛЕ

    users = db.relationship("User", backref="group", cascade="all, delete-orphan")
    subjects = db.relationship("Subject", backref="group", cascade="all, delete-orphan")
    lessons = db.relationship("Lesson", backref="group", cascade="all, delete-orphan")


class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    full_name = db.Column(db.String(100), nullable=False)
    role = db.Column(db.String(20), default="student")
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)

    attendances = db.relationship("Attendance", backref="user", cascade="all, delete-orphan")

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


class Subject(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)

    works = db.relationship("Work", backref="subject", cascade="all, delete-orphan")


class Lesson(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    group_id = db.Column(db.Integer, db.ForeignKey("group.id"), nullable=False)
    day_of_week = db.Column(db.Integer, nullable=False)
    pair_number = db.Column(db.Integer, nullable=False)
    subject_name = db.Column(db.String(100), nullable=False)
    week_type = db.Column(db.String(10), nullable=False)


class Attendance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    lesson_id = db.Column(db.Integer, db.ForeignKey("lesson.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    date = db.Column(db.Date, nullable=False)
    is_present = db.Column(db.Boolean, default=False)

    lesson = db.relationship("Lesson", backref="attendances")


class Work(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    subject_id = db.Column(db.Integer, db.ForeignKey("subject.id"), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    deadline = db.Column(db.Date, nullable=True)
    grade_type = db.Column(db.String(20), default="pass")

    student_marks = db.relationship("WorkMark", backref="work", cascade="all, delete-orphan")


class WorkMark(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    work_id = db.Column(db.Integer, db.ForeignKey("work.id"), nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    is_done = db.Column(db.Boolean, default=False)
    score = db.Column(db.Float, nullable=True)

    user = db.relationship("User", backref="work_marks")