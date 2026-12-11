
import os
import json

from flask import (
    Flask, request, render_template, redirect,
    url_for, session, abort
)
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)

# Security settings
app.config['SECRET_KEY'] = os.environ.get(
    'SECRET_KEY',
    'local-development-only-key'
)

app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

# Database settings
database_url = os.environ.get(
    'DATABASE_URL',
    'sqlite:///dineease.db'
)

# Render PostgreSQL URL compatibility
if database_url.startswith('postgres://'):
    database_url = database_url.replace(
        'postgres://', 'postgresql://', 1
    )

app.config['SQLALCHEMY_DATABASE_URI'] = database_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)


# ---------------- USER MODEL ----------------

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


# ---------------- FOOD MODEL ----------------

class Food(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.String(200))
    price = db.Column(db.Integer, nullable=False)
    image = db.Column(db.String(500))


# ---------------- ORDER MODEL ----------------

class Order(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, nullable=False)
    items = db.Column(db.Text, nullable=False)
    total = db.Column(db.Integer, nullable=False)
    order_date = db.Column(
        db.DateTime,
        default=db.func.current_timestamp()
    )


# ---------------- RESERVATION MODEL ----------------

class Reservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    customer_name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120), nullable=False)
    date = db.Column(db.String(20), nullable=False)
    time = db.Column(db.String(20), nullable=False)
    guests = db.Column(db.Integer, nullable=False)
    requests = db.Column(db.String(500))


# ---------------- HOME PAGE ----------------

@app.route('/')
def home():
    return render_template('index.html')


# ---------------- FOOD MENU ----------------

@app.route('/menu')
def menu():
    return render_template('menu.html', foods=Food.query.all())


# ---------------- ADD TO CART ----------------

@app.route('/add-to-cart/<int:food_id>', methods=['POST'])
def add_to_cart(food_id):
    food = db.session.get(Food, food_id)

    if food:
        cart = session.get('cart', {})
        key = str(food_id)
        cart[key] = cart.get(key, 0) + 1
        session['cart'] = cart

    return redirect(url_for('menu'))


# ---------------- VIEW CART ----------------

@app.route('/cart')
def view_cart():
    cart = session.get('cart', {})
    items = []
    total = 0

    for food_id, quantity in cart.items():
        food = db.session.get(Food, int(food_id))

        if food:
            item_total = food.price * quantity
            total += item_total

            items.append({
                'id': food.id,
                'name': food.name,
                'price': food.price,
                'quantity': quantity
            })

    return render_template(
        'cart.html',
        cart=items,
        total=total
    )


# ---------------- REMOVE FROM CART ----------------

@app.route('/remove/<int:food_id>')
def remove(food_id):
    cart = session.get('cart', {})
    cart.pop(str(food_id), None)
    session['cart'] = cart

    return redirect(url_for('view_cart'))


# ---------------- CHECKOUT ----------------

@app.route('/checkout')
def checkout():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    cart = session.get('cart', {})

    if not cart:
        return redirect(url_for('view_cart'))

    items = []
    total = 0

    for food_id, quantity in cart.items():
        food = db.session.get(Food, int(food_id))

        if food:
            items.append({
                'name': food.name,
                'price': food.price,
                'quantity': quantity
            })

            total += food.price * quantity

    if not items:
        return redirect(url_for('view_cart'))

    order = Order(
        user_id=session['user_id'],
        items=json.dumps(items),
        total=total
    )

    db.session.add(order)
    db.session.commit()

    session.pop('cart', None)

    return render_template('success.html')


# ---------------- LOGIN ----------------

@app.route('/login', methods=['GET', 'POST'])
def login():
    message = ""

    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        user = User.query.filter_by(email=email).first()

        if user and check_password_hash(user.password, password):
            session['user_id'] = user.id
            session['user_name'] = user.name

            return redirect(url_for('home'))

        message = "Invalid email or password."

    return render_template('login.html', message=message)


# ---------------- REGISTER ----------------

@app.route('/register', methods=['GET', 'POST'])
def register():
    message = ""

    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not name or not email:
            message = "Please enter your name and email."

        elif len(password) < 6:
            message = "Password must contain at least 6 characters."

        elif User.query.filter_by(email=email).first():
            message = "This email is already registered."

        else:
            user = User(
                name=name,
                email=email,
                password=generate_password_hash(password)
            )

            db.session.add(user)
            db.session.commit()

            return redirect(url_for('login'))

    return render_template('register.html', message=message)


# ---------------- TABLE RESERVATION ----------------

@app.route('/reserve', methods=['GET', 'POST'])
def reserve_table():
    if request.method == 'POST':
        try:
            guests = int(request.form.get('guests', 1))
            if guests < 1:
                raise ValueError()
        except (ValueError, TypeError):
            return render_template('reserve.html')

        booking = Reservation(
            customer_name=request.form.get('name', '').strip(),
            email=request.form.get('email', '').strip().lower(),
            date=request.form.get('date', ''),
            time=request.form.get('time', ''),
            guests=guests,
            requests=request.form.get('requests', '').strip()
        )

        db.session.add(booking)
        db.session.commit()

        return render_template(
            'reservation_success.html',
            booking=booking
        )

    return render_template('reserve.html')


# ---------------- ADMIN RESERVATIONS ----------------

@app.route('/admin/reservations')
def admin_reservations():
    # Keep customer reservation details private.
    if not session.get('is_admin'):
        abort(403)

    bookings = Reservation.query.order_by(
        Reservation.id.desc()
    ).all()

    return render_template(
        'admin_reservations.html',
        bookings=bookings
    )


# ---------------- MY ORDERS ----------------

@app.route('/my-orders')
def my_orders():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    orders = Order.query.filter_by(
        user_id=session['user_id']
    ).order_by(Order.id.desc()).all()

    for order in orders:
        order.items_list = json.loads(order.items)

    return render_template(
        'my_orders.html',
        orders=orders
    )


# ---------------- LOGOUT ----------------

@app.route('/logout')
def logout():
    session.pop('user_id', None)
    session.pop('user_name', None)

    return redirect(url_for('home'))


# ---------------- PROFILE ----------------

@app.route('/profile')
def profile():
    if 'user_id' not in session:
        return redirect(url_for('login'))

    user = db.session.get(User, session['user_id'])

    if not user:
        session.clear()
        return redirect(url_for('login'))

    return render_template('profile.html', user=user)


# ---------------- CONTACT ----------------

@app.route('/contact')
def contact():
    return render_template('contact.html')


# ---------------- ABOUT ----------------

@app.route('/about')
def about():
    return render_template('about.html')


# ---------------- CREATE DATABASE ----------------

with app.app_context():
    db.create_all()

    if not Food.query.first():
        foods = [
            Food(
                name='Butter Chicken',
                description='Creamy Indian curry',
                price=280,
                image='https://images.unsplash.com/photo-1565557623262-b51c2513a641?w=600'
            ),
            Food(
                name='Italian Pizza',
                description='Fresh cheesy pizza',
                price=320,
                image='https://images.unsplash.com/photo-1565299624946-b28f40a0ae38?w=600'
            ),
            Food(
                name='Fresh Sushi',
                description='Japanese-style sushi',
                price=350,
                image='https://images.unsplash.com/photo-1579584425555-c3ce17fd4351?w=600'
            ),
            Food(
                name='Veg Biryani',
                description='Traditional aromatic rice',
                price=220,
                image='https://images.unsplash.com/photo-1563379091339-03246963d96c?w=600'
            )
        ]

        db.session.add_all(foods)
        db.session.commit()


# ---------------- RUN APPLICATION ----------------

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))

    app.run(
        host='0.0.0.0',
        port=port,
        debug=False
    )
