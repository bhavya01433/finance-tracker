from flask import Flask, render_template, request, redirect, url_for, flash, jsonify
from flask_login import LoginManager, login_user, logout_user, login_required, current_user
from flask_bcrypt import Bcrypt
from models import db, User, Category, Transaction
from config import Config
from datetime import datetime
from sqlalchemy import func

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)
bcrypt = Bcrypt(app)
login_manager = LoginManager(app)
login_manager.login_view = 'login'

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))

# Home route
@app.route('/')
def index():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))

# Registration
@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        username = request.form.get('username')
        email = request.form.get('email')
        password = request.form.get('password')
        
        # Check if user exists
        user = User.query.filter_by(email=email).first()
        if user:
            flash('Email already exists', 'danger')
            return redirect(url_for('register'))
        
        # Create new user
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        new_user = User(username=username, email=email, password=hashed_password)
        db.session.add(new_user)
        db.session.commit()
        
        flash('Account created successfully! Please login.', 'success')
        return redirect(url_for('login'))
    
    return render_template('register.html')

# Login
@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('dashboard'))
    
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        
        user = User.query.filter_by(email=email).first()
        
        if user and bcrypt.check_password_hash(user.password, password):
            login_user(user)
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password', 'danger')
    
    return render_template('login.html')

# Logout
@app.route('/logout')
@login_required
def logout():
    logout_user()
    return redirect(url_for('login'))

# Dashboard
@app.route('/dashboard')
@login_required
def dashboard():
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).limit(5).all()
    
    # Calculate balance
    income = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'income'
    ).scalar() or 0
    
    expenses = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'expense'
    ).scalar() or 0
    
    balance = income - expenses
    
    # Category-wise expenses for chart - FIX HERE
    category_results = db.session.query(
        Category.name,
        func.sum(Transaction.amount)
    ).join(Transaction).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'expense'
    ).group_by(Category.name).all()
    
    # Convert to list of lists for JSON serialization
    category_data = [[name, float(amount)] for name, amount in category_results]
    
    return render_template('dashboard.html', 
                         transactions=transactions, 
                         balance=balance,
                         income=income,
                         expenses=expenses,
                         category_data=category_data)
    transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).limit(5).all()
    
    # Calculate balance
    income = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'income'
    ).scalar() or 0
    
    expenses = db.session.query(func.sum(Transaction.amount)).join(Category).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'expense'
    ).scalar() or 0
    
    balance = income - expenses
    
    # Category-wise expenses for chart
    category_data = db.session.query(
        Category.name,
        func.sum(Transaction.amount)
    ).join(Transaction).filter(
        Transaction.user_id == current_user.id,
        Category.type == 'expense'
    ).group_by(Category.name).all()
    
    return render_template('dashboard.html', 
                         transactions=transactions, 
                         balance=balance,
                         income=income,
                         expenses=expenses,
                         category_data=category_data)

# Transactions page
@app.route('/transactions')
@login_required
def transactions():
    all_transactions = Transaction.query.filter_by(user_id=current_user.id).order_by(Transaction.date.desc()).all()
    categories = Category.query.all()
    return render_template('transactions.html', transactions=all_transactions, categories=categories)

# Add transaction
@app.route('/add_transaction', methods=['POST'])
@login_required
def add_transaction():
    amount = float(request.form.get('amount'))
    description = request.form.get('description')
    category_id = int(request.form.get('category_id'))
    date_str = request.form.get('date')
    
    date = datetime.strptime(date_str, '%Y-%m-%d') if date_str else datetime.utcnow()
    
    new_transaction = Transaction(
        amount=amount,
        description=description,
        category_id=category_id,
        user_id=current_user.id,
        date=date
    )
    
    db.session.add(new_transaction)
    db.session.commit()
    
    flash('Transaction added successfully!', 'success')
    return redirect(url_for('transactions'))

# Delete transaction
@app.route('/delete_transaction/<int:id>')
@login_required
def delete_transaction(id):
    transaction = Transaction.query.get_or_404(id)
    
    if transaction.user_id != current_user.id:
        flash('Unauthorized access', 'danger')
        return redirect(url_for('transactions'))
    
    db.session.delete(transaction)
    db.session.commit()
    
    flash('Transaction deleted successfully!', 'success')
    return redirect(url_for('transactions'))

# Initialize database and seed categories
def init_db():
    with app.app_context():
        db.create_all()
        
        # Seed categories if they don't exist
        if Category.query.count() == 0:
            categories = [
                Category(name='Salary', type='income'),
                Category(name='Freelance', type='income'),
                Category(name='Investment', type='income'),
                Category(name='Food', type='expense'),
                Category(name='Transport', type='expense'),
                Category(name='Entertainment', type='expense'),
                Category(name='Shopping', type='expense'),
                Category(name='Bills', type='expense'),
                Category(name='Health', type='expense'),
                Category(name='Other', type='expense'),
            ]
            db.session.bulk_save_objects(categories)
            db.session.commit()
            print("Database initialized with categories!")

if __name__ == '__main__':
    init_db()
    app.run(debug=True)