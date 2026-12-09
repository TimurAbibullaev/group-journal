from flask import Blueprint, render_template, request, redirect, url_for, flash, jsonify
from flask_login import login_required, current_user
from datetime import datetime, date, timedelta
from ..extensions import db
from ..models import Subject, Work, User, Lesson, Attendance, WorkMark

bp = Blueprint("main", __name__)


@bp.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("main.dashboard"))
    return render_template("login.html")


@bp.route("/dashboard")
@login_required
def dashboard():
    return render_template("dashboard.html")


# --- ЖУРНАЛ ПОСЕЩАЕМОСТИ ---
@bp.route("/schedule")
@login_required
def schedule():
    offset = request.args.get('offset', 0, type=int)
    today = date.today()
    start_of_week = today - timedelta(days=today.weekday()) + timedelta(weeks=offset)

    # Логика с использованием стартовой недели из настроек
    group_start_week = current_user.group.start_week or 'blue'
    week_number = start_of_week.isocalendar()[1]
    is_even_week = (week_number % 2 == 0)

    if group_start_week == 'blue':
        week_type = 'blue' if is_even_week else 'red'
    else:
        week_type = 'red' if is_even_week else 'blue'

    days_list = []
    day_names = ['Пн', 'Вт', 'Ср', 'Чт', 'Пт', 'Сб']

    for i in range(6):
        current_date = start_of_week + timedelta(days=i)
        day_lessons = Lesson.query.filter_by(
            group_id=current_user.group_id,
            day_of_week=i,
            week_type=week_type
        ).order_by(Lesson.pair_number).all()

        saved_attendances = {}
        if day_lessons:
            records = Attendance.query.filter(
                Attendance.date == current_date,
                Attendance.lesson_id.in_([l.id for l in day_lessons])
            ).all()
            for r in records:
                saved_attendances[(r.user_id, r.lesson_id)] = r.is_present

        days_list.append({
            'name': day_names[i],
            'date': current_date,
            'lessons': day_lessons,
            'attendances': saved_attendances
        })

    if current_user.role == "starosta":
        students = User.query.filter_by(group_id=current_user.group_id, role="student").all()
    else:
        students = [current_user]

    return render_template("schedule.html",
                           days=days_list,
                           students=students,
                           week_type=week_type,
                           offset=offset)


# --- СОХРАНЕНИЕ ГАЛОЧЕК ---
@bp.route("/api/attendance", methods=["POST"])
@login_required
def save_attendance():
    if current_user.role != "starosta":
        return jsonify({"error": "Доступ запрещен"}), 403

    data = request.get_json()
    student_id = data.get("student_id")
    date_str = data.get("date")
    lesson_id = data.get("lesson_id")
    is_present = data.get("is_present")

    if not all([student_id, date_str, lesson_id]):
        return jsonify({"error": "Не все данные переданы"}), 400

    try:
        attendance_date = datetime.strptime(date_str, "%Y-%m-%d").date()
    except ValueError:
        return jsonify({"error": "Неверный формат даты"}), 400

    record = Attendance.query.filter_by(
        user_id=student_id,
        date=attendance_date,
        lesson_id=lesson_id
    ).first()

    if record:
        record.is_present = is_present
    else:
        record = Attendance(
            user_id=student_id,
            date=attendance_date,
            lesson_id=lesson_id,
            is_present=is_present
        )
        db.session.add(record)

    db.session.commit()
    return jsonify({"success": True})


# --- НАСТРОЙКА РАСПИСАНИЯ ---
@bp.route("/schedule/setup", methods=["GET", "POST"])
@login_required
def schedule_setup():
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    if request.method == "POST":
        Lesson.query.filter_by(group_id=current_user.group_id).delete()

        for week_type in ['blue', 'red']:
            for day in range(6):
                for pair_number in range(1, 8):
                    key = f"{week_type}_{day}_{pair_number}"
                    subject_name = request.form.get(key, "").strip()

                    if subject_name:
                        lesson = Lesson(
                            group_id=current_user.group_id,
                            day_of_week=day,
                            pair_number=pair_number,
                            subject_name=subject_name,
                            week_type=week_type
                        )
                        db.session.add(lesson)
        db.session.commit()
        flash("Расписание успешно сохранено", "success")
        return redirect(url_for("main.schedule_setup"))

    lessons = Lesson.query.filter_by(group_id=current_user.group_id).all()
    return render_template("schedule_setup.html", lessons=lessons)


# --- НАСТРОЙКИ ГРУППЫ ---
@bp.route("/settings", methods=["GET", "POST"])
@login_required
def settings():
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    if request.method == "POST":
        new_name = request.form.get("group_name", "").strip()
        new_week = request.form.get("start_week")

        if new_name:
            current_user.group.name = new_name
        if new_week in ['blue', 'red']:
            current_user.group.start_week = new_week

        db.session.commit()
        flash("Настройки сохранены", "success")
        return redirect(url_for("main.settings"))

    return render_template("settings.html")


# --- ПРЕДМЕТЫ И РАБОТЫ ---
@bp.route("/subjects", methods=["GET", "POST"])
@login_required
def subjects():
    if request.method == "POST" and current_user.role == "starosta":
        name = request.form.get("name", "").strip()
        if name:
            new_subject = Subject(name=name, group_id=current_user.group_id)
            db.session.add(new_subject)
            db.session.commit()
            flash("Предмет успешно добавлен", "success")
        return redirect(url_for("main.subjects"))

    subjects_list = Subject.query.filter_by(group_id=current_user.group_id).all()

    students = []
    if current_user.role == "starosta":
        students = User.query.filter_by(group_id=current_user.group_id, role="student").all()

    return render_template("subjects.html", subjects=subjects_list, students=students)


@bp.route("/subject/<int:subject_id>/add_work", methods=["POST"])
@login_required
def add_work(subject_id):
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    subject = Subject.query.get_or_404(subject_id)
    if subject.group_id != current_user.group_id:
        return "Доступ запрещен", 403

    title = request.form.get("title", "").strip()
    deadline_str = request.form.get("deadline")
    grade_type = request.form.get("grade_type")

    deadline = None
    if deadline_str:
        try:
            deadline = datetime.strptime(deadline_str, "%Y-%m-%d").date()
        except ValueError:
            pass

    if title:
        work = Work(subject_id=subject.id, title=title, deadline=deadline, grade_type=grade_type)
        db.session.add(work)
        db.session.commit()
        flash("Работа успешно добавлена", "success")

    return redirect(url_for("main.subjects"))


@bp.route("/subject/<int:subject_id>/delete", methods=["POST"])
@login_required
def delete_subject(subject_id):
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    subject = Subject.query.get_or_404(subject_id)
    if subject.group_id != current_user.group_id:
        return "Доступ запрещен", 403

    db.session.delete(subject)
    db.session.commit()
    flash("Предмет удален", "success")
    return redirect(url_for("main.subjects"))


@bp.route("/work/<int:work_id>/mark", methods=["POST"])
@login_required
def mark_work(work_id):
    if current_user.role != "student":
        return "Доступ запрещен", 403

    work = Work.query.get_or_404(work_id)

    if work.subject.group_id != current_user.group_id:
        return "Доступ запрещен", 403

    mark = WorkMark.query.filter_by(work_id=work.id, user_id=current_user.id).first()
    if not mark:
        mark = WorkMark(work_id=work.id, user_id=current_user.id)
        db.session.add(mark)

    if work.grade_type == "pass":
        mark.is_done = not mark.is_done
        mark.score = None
    else:
        score_str = request.form.get("score")
        if score_str:
            try:
                mark.score = float(score_str)
                mark.is_done = True
            except ValueError:
                flash("Неверный формат баллов", "danger")
                return redirect(url_for("main.subjects"))
        else:
            mark.is_done = False
            mark.score = None

    db.session.commit()
    flash("Отметка обновлена", "success")
    return redirect(url_for("main.subjects"))


# --- УПРАВЛЕНИЕ СТУДЕНТАМИ ---
@bp.route("/students", methods=["GET", "POST"])
@login_required
def students():
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        if User.query.filter_by(email=email).first():
            flash("Пользователь с таким email уже существует", "danger")
        else:
            new_student = User(
                email=email,
                full_name=full_name,
                role="student",
                group_id=current_user.group_id
            )
            new_student.set_password(password)
            db.session.add(new_student)
            db.session.commit()
            flash("Студент успешно добавлен", "success")

        return redirect(url_for("main.students"))

    students_list = User.query.filter_by(group_id=current_user.group_id, role="student").all()
    return render_template("students.html", students=students_list)


@bp.route("/student/<int:user_id>/delete", methods=["POST"])
@login_required
def delete_student(user_id):
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    student = User.query.get_or_404(user_id)
    if student.group_id != current_user.group_id:
        return "Доступ запрещен", 403

    db.session.delete(student)
    db.session.commit()
    flash("Студент удален", "success")
    return redirect(url_for("main.students"))


# --- УСПЕВАЕМОСТЬ ---
@bp.route("/grades")
@login_required
def grades():
    if current_user.role != "starosta":
        return "Доступ запрещен", 403

    students = User.query.filter_by(group_id=current_user.group_id, role="student").all()
    subjects = Subject.query.filter_by(group_id=current_user.group_id).all()

    return render_template("grades.html", students=students, subjects=subjects)