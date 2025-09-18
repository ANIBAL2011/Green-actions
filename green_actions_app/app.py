import os
from datetime import datetime, date, timedelta
from flask import Flask, render_template, request, redirect, url_for, flash, session, jsonify
from flask_sqlalchemy import SQLAlchemy
from flask_login import LoginManager, UserMixin, login_user, login_required, current_user, logout_user
from werkzeug.security import generate_password_hash, check_password_hash

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///green_actions.db")
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-change")

app = Flask(__name__)
app.config["SQLALCHEMY_DATABASE_URI"] = DATABASE_URL
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["SECRET_KEY"] = SECRET_KEY

db = SQLAlchemy(app)
login_manager = LoginManager(app)
login_manager.login_view = "login"



class User(db.Model, UserMixin):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    actions = db.relationship("UserAction", backref="user", lazy=True)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    @property
    def points(self):
        return sum([ua.points_earned for ua in self.actions])

    def streak(self):
        
        days = set([ua.date.date() for ua in self.actions])
        if not days:
            return 0
        current = date.today()
        streak = 0
        while current in days:
            streak += 1
            current = current - timedelta(days=1)
        return streak


class Action(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), unique=True, nullable=False)
    description = db.Column(db.String(255), nullable=True)
    points = db.Column(db.Integer, default=10)


class UserAction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    action_id = db.Column(db.Integer, db.ForeignKey("action.id"), nullable=False)
    date = db.Column(db.DateTime, default=datetime.utcnow)
    quantity = db.Column(db.Integer, default=1)

    action = db.relationship("Action")

    @property
    def points_earned(self):
        return self.quantity * (self.action.points if self.action else 0)


class Tip(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    text = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)




@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))




def ensure_seed_data():
    
    if Action.query.count() == 0:
        defaults = [
            ("Reciclar plástico", "Separa botellas y envases", 10),
            ("Usar la bici", "Ir al trabajo o escuela en bicicleta", 20),
            ("Reutilizar bolsa", "Usar bolsa reutilizable al comprar", 5),
            ("Apagar luces", "Apagar luces al salir de una habitación", 5),
            ("Llevar termo", "Evitar botellas desechables", 10),
            ("Ducha corta", "Ducha de 5 minutos", 15),
            ("Transporte público", "Usar bus/metro en vez de auto", 15),
        ]
        for n, d, p in defaults:
            db.session.add(Action(name=n, description=d, points=p))
        db.session.commit()
    if Tip.query.count() == 0:
        tips = [
            "Lava la ropa con agua fría para ahorrar energía.",
            "Desenchufa cargadores cuando no los uses.",
            "Compra frutas y verduras locales y de temporada.",
            "Repara antes de reemplazar.",
            "Planta una hierba aromática en casa.",
        ]
        for t in tips:
            db.session.add(Tip(text=t))
        db.session.commit()


def get_daily_tip():
    
    tips = Tip.query.order_by(Tip.id).all()
    if not tips:
        return "Haz hoy una pequeña acción verde; todas suman."
    idx = (date.today().toordinal()) % len(tips)
    return tips[idx].text


def achievements_for(user: User):
    pts = user.points
    streak = user.streak()
    badges = []
    if pts >= 50: badges.append(("Semilla", "50 puntos acumulados"))
    if pts >= 200: badges.append(("Brote", "200 puntos acumulados"))
    if pts >= 500: badges.append(("Árbol", "500 puntos acumulados"))
    if streak >= 3: badges.append(("Constancia x3", "3 días seguidos registrando"))
    if streak >= 7: badges.append(("Semana Verde", "7 días seguidos registrando"))
    return badges


#funciones

@app.route("/")
def index():
    ensure_seed_data()
    if current_user.is_authenticated:
        return redirect(url_for("dashboard"))
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        if not username or not email or not password:
            flash("Completa todos los campos", "warning")
            return redirect(url_for("register"))
        if User.query.filter((User.username==username)|(User.email==email)).first():
            flash("Usuario o email ya en uso", "danger")
            return redirect(url_for("register"))
        user = User(username=username, email=email)
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        login_user(user)
        flash("Cuenta creada. ¡Bienvenido!", "success")
        return redirect(url_for("dashboard"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password):
            login_user(user)
            flash("Sesión iniciada", "success")
            return redirect(url_for("dashboard"))
        flash("Credenciales incorrectas", "danger")
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    flash("Sesión cerrada", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    ensure_seed_data()
    actions = Action.query.order_by(Action.points.desc()).all()
    recent = UserAction.query.filter_by(user_id=current_user.id).order_by(UserAction.date.desc()).limit(10).all()
    tip = get_daily_tip()
    badges = achievements_for(current_user)
    weekly_points = sum([ua.points_earned for ua in current_user.actions if ua.date.date() >= (date.today()-timedelta(days=6))])
    return render_template("dashboard.html", actions=actions, recent=recent, tip=tip, badges=badges, weekly_points=weekly_points)


@app.route("/add", methods=["GET", "POST"])
@login_required
def add_action():
    if request.method == "POST":
        action_id = int(request.form["action_id"])
        quantity = int(request.form.get("quantity", 1))
        ua = UserAction(user_id=current_user.id, action_id=action_id, quantity=quantity)
        db.session.add(ua)
        db.session.commit()
        flash("¡Acción registrada!", "success")
        return redirect(url_for("dashboard"))
    actions = Action.query.order_by(Action.name).all()
    return render_template("add_action.html", actions=actions)


@app.route("/leaderboard")
@login_required
def leaderboard():
    users = User.query.all()
    ranked = sorted(users, key=lambda u: u.points, reverse=True)
    return render_template("leaderboard.html", ranked=ranked)


@app.route("/api/progress")
@login_required
def api_progress():
    # 14 DIAS PROGRESO
    days = [date.today() - timedelta(days=i) for i in range(13, -1, -1)]
    series = []
    for d in days:
        total = sum([ua.points_earned for ua in current_user.actions if ua.date.date()==d])
        series.append({"date": d.isoformat(), "points": total})
    return jsonify(series)


# iniciar databa
@app.cli.command("init-db")
def init_db():
    db.create_all()
    ensure_seed_data()
    print("DB initialized and seeded.")


if __name__ == "__main__":
    with app.app_context():
        db.create_all()
        ensure_seed_data()
    app.run(debug=True)
