import os
from flask import Flask, render_template, request, redirect, url_for, flash, session
from flask_sqlalchemy import SQLAlchemy
from datetime import datetime

app = Flask(__name__)
app.secret_key = os.environ.get('SECRET_KEY', 'dev-secret-key-change-in-production')
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///mentors.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# Models
class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password = db.Column(db.String(200), nullable=False)
    bio = db.Column(db.Text, default='')
    is_mentor = db.Column(db.Boolean, default=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    listings = db.relationship('MentorListing', backref='mentor', lazy=True)
    bookings = db.relationship('Booking', backref='student', lazy=True)

class MentorListing(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    mentor_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    specialty = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text, nullable=False)
    availability = db.Column(db.String(200), default='Flexible')
    price_tokens = db.Column(db.Integer, default=0)
    is_available = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    bookings_made = db.relationship('Booking', backref='listing', lazy=True)

class Booking(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    listing_id = db.Column(db.Integer, db.ForeignKey('mentor_listing.id'), nullable=False)
    session_date = db.Column(db.String(50), nullable=False)
    session_time = db.Column(db.String(20), nullable=False)
    notes = db.Column(db.Text, default='')
    status = db.Column(db.String(20), default='pending')  # pending, confirmed, completed
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    rating = db.Column(db.Integer, default=0)
    review = db.Column(db.Text, default='')

with app.app_context():
    db.create_all()
    # Seed some mentors if empty
    if User.query.count() == 0:
        m1 = User(username='DrSarah', password='pass123', bio='Licensed counselor, 5 years experience', is_mentor=True)
        m2 = User(username='PeerAlex', password='pass123', bio='Trained peer mentor, specializing in anxiety', is_mentor=True)
        m3 = User(username='MiaWellness', password='pass123', bio='Mindfulness coach, yoga instructor', is_mentor=True)
        student = User(username='StudentJane', password='pass123', bio='', is_mentor=False)
        db.session.add_all([m1, m2, m3, student])
        db.session.commit()

        # Seed listings
        l1 = MentorListing(mentor_id=m1.id, title='Stress Management 1-on-1', specialty='General Wellness', description='Personalized strategies for handling academic stress.', availability='Mon-Wed 2-5pm', price_tokens=5)
        l2 = MentorListing(mentor_id=m2.id, title='Anxiety Coping Session', specialty='Anxiety', description='Evidence-based techniques to manage test anxiety and social anxiety.', availability='Tue/Thu 3-6pm', price_tokens=3)
        l3 = MentorListing(mentor_id=m3.id, title='Mindfulness Meditation', specialty='Mindfulness', description='Guided meditation and breathing exercises for mental clarity.', availability='Fri 10am-2pm', price_tokens=4)
        db.session.add_all([l1, l2, l3])
        db.session.commit()

@app.route('/')
def index():
    specialty_filter = request.args.get('specialty')
    query = MentorListing.query.filter_by(is_available=True)
    if specialty_filter and specialty_filter != 'all':
        query = query.filter_by(specialty=specialty_filter)
    listings = query.order_by(MentorListing.created_at.desc()).all()
    specialties = ['General Wellness', 'Anxiety', 'Mindfulness', 'Depression', 'Academic Pressure', 'Relationships']
    return render_template('index.html', listings=listings, specialties=specialties, current_filter=specialty_filter or 'all')

@app.route('/listings/<int:id>')
def listing_detail(id):
    listing = MentorListing.query.get_or_404(id)
    bookings = Booking.query.filter_by(listing_id=id, status='completed').order_by(Booking.created_at.desc()).limit(5).all()
    return render_template('detail.html', listing=listing, bookings=bookings)

@app.route('/post', methods=['GET', 'POST'])
def post_listing():
    if 'username' not in session:
        flash('Please log in to post a listing.')
        return redirect(url_for('login'))
    if request.method == 'POST':
        title = request.form['title']
        specialty = request.form['specialty']
        description = request.form['description']
        availability = request.form['availability']
        price = int(request.form.get('price_tokens', 0))
        if not title or not description:
            flash('Title and description are required.')
            return render_template('post.html')
        user = User.query.filter_by(username=session['username']).first()
        if not user.is_mentor:
            flash('Only mentors can post listings.')
            return redirect(url_for('dashboard'))
        listing = MentorListing(
            mentor_id=user.id,
            title=title,
            specialty=specialty,
            description=description,
            availability=availability,
            price_tokens=price
        )
        db.session.add(listing)
        db.session.commit()
        flash('Listing posted!')
        return redirect(url_for('index'))
    return render_template('post.html')

@app.route('/book/<int:listing_id>', methods=['POST'])
def book_session(listing_id):
    if 'username' not in session:
        flash('Please log in to book.')
        return redirect(url_for('login'))
    user = User.query.filter_by(username=session['username']).first()
    listing = MentorListing.query.get_or_404(listing_id)
    if user.is_mentor:
        flash('Mentors cannot book their own sessions.')
        return redirect(url_for('listing_detail', id=listing_id))
    session_date = request.form.get('session_date')
    session_time = request.form.get('session_time')
    notes = request.form.get('notes', '')
    if not session_date or not session_time:
        flash('Date and time are required.')
        return redirect(url_for('listing_detail', id=listing_id))
    booking = Booking(
        student_id=user.id,
        listing_id=listing.id,
        session_date=session_date,
        session_time=session_time,
        notes=notes
    )
    db.session.add(booking)
    listing.is_available = False
    db.session.commit()
    flash('Session booked! You can view it in your dashboard.')
    return redirect(url_for('dashboard'))

@app.route('/review/<int:booking_id>', methods=['POST'])
def submit_review(booking_id):
    if 'username' not in session:
        return redirect(url_for('login'))
    booking = Booking.query.get_or_404(booking_id)
    if booking.student.username != session['username']:
        flash('Not authorized.')
        return redirect(url_for('index'))
    rating = int(request.form.get('rating', 0))
    review = request.form.get('review', '')
    if 1 <= rating <= 5:
        booking.rating = rating
        booking.review = review
        booking.status = 'completed'
        db.session.commit()
        flash('Review submitted. Thank you!')
    else:
        flash('Rating must be 1-5.')
    return redirect(url_for('dashboard'))

@app.route('/dashboard')
def dashboard():
    if 'username' not in session:
        return redirect(url_for('login'))
    user = User.query.filter_by(username=session['username']).first()
    if user.is_mentor:
        my_listings = MentorListing.query.filter_by(mentor_id=user.id).all()
        bookings_received = Booking.query.join(MentorListing).filter(MentorListing.mentor_id == user.id).all()
        return render_template('dashboard_mentor.html', listings=my_listings, bookings=bookings_received)
    else:
        my_bookings = Booking.query.filter_by(student_id=user.id).all()
        return render_template('dashboard_student.html', bookings=my_bookings)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        role = request.form.get('role', 'student')
        if User.query.filter_by(username=username).first():
            flash('Username already exists.')
            return render_template('register.html')
        user = User(username=username, password=password, is_mentor=(role == 'mentor'))
        db.session.add(user)
        db.session.commit()
        session['username'] = username
        flash('Registered successfully!')
        return redirect(url_for('index'))
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        user = User.query.filter_by(username=username, password=password).first()
        if user:
            session['username'] = username
            flash('Logged in.')
            return redirect(url_for('index'))
        flash('Invalid username or password.')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.pop('username', None)
    flash('Logged out.')
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True)
# idk
# tweak
# recheck this
