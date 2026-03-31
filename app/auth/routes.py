from flask import render_template, redirect, url_for, flash, request
from flask_login import login_user, logout_user, login_required, current_user
from app.auth import bp
from app.models.user import User
from app.extensions import db


@bp.route('/login', methods=['GET', 'POST'])
def login():
    """用户登录"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')

        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            if not user.is_active:
                flash('该账号已被禁用，请联系管理员。', 'danger')
                return redirect(url_for('auth.login'))
            login_user(user, remember=request.form.get('remember', False))
            next_page = request.args.get('next')
            return redirect(next_page or url_for('dashboard.index'))

        flash('用户名或密码错误。', 'danger')

    return render_template('auth/login.html')


@bp.route('/register', methods=['GET', 'POST'])
def register():
    """用户注册"""
    if current_user.is_authenticated:
        return redirect(url_for('dashboard.index'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        email = request.form.get('email', '').strip()
        password = request.form.get('password', '')
        confirm_password = request.form.get('confirm_password', '')

        # 验证
        if not username or not email or not password:
            flash('请填写所有必填字段。', 'danger')
        elif len(username) < 3 or len(username) > 20:
            flash('用户名长度需在3-20个字符之间。', 'danger')
        elif User.query.filter_by(username=username).first():
            flash('该用户名已被注册。', 'danger')
        elif User.query.filter_by(email=email).first():
            flash('该邮箱已被注册。', 'danger')
        elif password != confirm_password:
            flash('两次输入的密码不一致。', 'danger')
        elif len(password) < 6:
            flash('密码长度不能少于6个字符。', 'danger')
        else:
            user = User(username=username, email=email, role='user')
            user.set_password(password)
            db.session.add(user)
            db.session.commit()
            flash('注册成功！请登录。', 'success')
            return redirect(url_for('auth.login'))

    return render_template('auth/register.html')


@bp.route('/logout')
@login_required
def logout():
    """退出登录"""
    logout_user()
    flash('已退出登录。', 'info')
    return redirect(url_for('dashboard.index'))
