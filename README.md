# Examination Management Portal (EMP)

## 1. Project Overview

The Examination Management Portal is a web-based application developed using Python and Flask. It provides a centralized platform for managing examinations, scheduling examination slots, booking slots, evaluating students and maintaining examination records.

The application supports three user roles:

- **Admin:** Manages courses, examinations, examiners, rubrics, timelines and booking records.
- **Examiner:** Manages assigned examination slots, views booked students and evaluates examinations.
- **Student:** Views available slots, books examinations, manages bookings and views examination results and feedback.

## 2. Technologies Used

- Python
- Flask
- SQLite
- HTML5
- Jinja2
- Git and GitHub

## 3. Project Structure

```text
Examination-Management-Portal/
│
├── app.py
├── database.py
├── schema.sql
├── requirements.txt
├── README.md
│
├── templates/
│   ├── HTML templates for admin functionality
│   ├── HTML templates for examiner functionality
│   └── HTML templates for student functionality
│
├── instance/
│   └── examination.db (created automatically)
│
└── .gitignore
```

## 4. Installation and Setup

### Prerequisites

- Python 3.x
- pip
- Git (optional, for cloning the repository)

### Step 1: Clone the repository

```bash
git clone https://github.com/24f3004320/examination-management-portal.git
cd examination-management-portal
```

### Step 2: Create a virtual environment

```bash
py -m venv .venv
```

### Step 3: Activate the virtual environment

For Windows PowerShell:

```powershell
.venv\Scripts\Activate.ps1
```

### Step 4: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 5: Run the application

```bash
py app.py
```

The application will start locally. Open the URL displayed in the terminal (usually `http://127.0.0.1:5000/`) in a web browser.

The SQLite database is stored in the `instance/` directory and is initialized by the application's database setup code.

## 5. Default Administrator Account

The application initializes a predefined administrator account.

- **Email:** admin@emp.com
- **Password:** Admin@123

These are development/demo credentials. They should be changed before any real-world deployment.

## 6. Main Functionalities

### Administrator
- Administrator authentication.
- Course and examination management.
- Examination rubric management.
- Examiner approval and management.
- Examination timeline configuration.
- Booking and examination record management.

### Examiner
- Examiner registration and login.
- Profile management.
- Examination slot creation and management.
- Viewing booked students.
- Student evaluation using examination rubrics.
- Submission of marks and remarks.

### Student
- Student registration and login.
- Viewing and filtering available examination slots.
- Booking and cancelling examination slots.
- Viewing upcoming examinations.
- Viewing booking history, results and examiner feedback.

## 7. Database

The application uses SQLite for persistent data storage. The database schema is defined in `schema.sql` and initialized through `database.py`.

The database contains tables for users, examiner profiles, courses, examinations, examination rubrics, examination slots, bookings, evaluation scores and examination timelines.

## 8. Version Control

The project is maintained using Git and hosted in a private GitHub repository.

Git was used to track development progress through milestone-specific commits and pushes.