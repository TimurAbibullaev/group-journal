from flask import Blueprint, render_template, request, redirect, url_for, flash
from flask_login import login_user, logout_user, login_required
from ..extensions import db
from ..models import User, Group

bp = Blueprint("auth", __name__)


@bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        user = User.query.filter_by(email=email).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Вы успешно вошли", "success")
            return redirect(url_for("main.dashboard"))
        flash("Неверный email или пароль", "danger")
    return render_template("login.html")


@bp.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        full_name = request.form["full_name"].strip()
        invite_code = request.form["invite_code"].strip()

        if User.query.filter_by(email=email).first():
            flash("Пользователь с таким email уже существует", "danger")
            return redirect(url_for("auth.register"))

        group = Group.query.filter_by(invite_code=invite_code).first()
        if not group:
            flash("Неверный код приглашения", "danger")
            return redirect(url_for("auth.register"))

        user = User(email=email, full_name=full_name, role="student", group_id=group.id)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        flash("Регистрация успешна, теперь войдите", "success")
        return redirect(url_for("auth.login"))

    return render_template("register.html")


@bp.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("auth.login"))


@bp.route("/setup", methods=["GET", "POST"])
def setup():
    #if User.query.filter_by(role="starosta").first():
        #flash("Староста уже создан", "warning")
        #return redirect(url_for("auth.login"))

    if request.method == "POST":
        group_name = request.form["group_name"].strip()
        invite_code = request.form["invite_code"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        full_name = request.form["full_name"].strip()

        group = Group(name=group_name, invite_code=invite_code)
        db.session.add(group)
        db.session.flush()

        starosta = User(email=email, full_name=full_name, role="starosta", group_id=group.id)
        starosta.set_password(password)
        db.session.add(starosta)
        db.session.commit()

        flash("Группа и староста созданы. Войдите в систему.", "success")
        return redirect(url_for("auth.login"))
    return render_template("setup.html")