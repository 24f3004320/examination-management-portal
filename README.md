
# Examination Management Portal (EMP)

## Project Description

The Examination Management Portal is a web-based application designed to simplify and manage university examination activities.

The system provides three types of users: Admin, Examiner, and Student. Each user has access to specific functionalities based on their role.

## User Roles

### 1. Admin
- Manage courses and examinations.
- Create and manage examination rubrics.
- Approve and manage examiner accounts.
- Manage examination slots and bookings.
- View student and examiner information.

### 2. Examiner
- Register and log in to the portal.
- Manage examiner profile.
- View assigned examinations.
- Create and manage examination slots.
- Evaluate students and submit marks and remarks.

### 3. Student
- Register and log in to the portal.
- Browse available examinations.
- Search and filter examinations.
- Book and cancel examination slots.
- View booking history and examination results.

## Technologies Used

- Python
- Flask
- SQLite
- HTML
- CSS
- Jinja2

## Project Structure

- `app.py` – Main Flask application.
- `database.py` – Database connection and initialization.
- `schema.sql` – Database schema.
- `templates/` – HTML templates.
- `static/` – CSS and static files.
- `instance/` – SQLite database storage.

## Running the Application

1. Create and activate a Python virtual environment.
2. Install the dependencies using `requirements.txt`.
3. Initialize the database using `database.py`.
4. Run the Flask application using `app.py`.

## Database

The application uses SQLite as its database. Database tables and relationships are created programmatically using Python.

## Project Information

Course: Modern Application Development I (MAD-I)

Project: Examination Management Portal
