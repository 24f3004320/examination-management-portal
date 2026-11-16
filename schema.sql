
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL CHECK (role IN ('admin', 'examiner', 'student')),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS examiner_profiles (
    profile_id INTEGER PRIMARY KEY AUTOINCREMENT,
    examiner_id INTEGER NOT NULL UNIQUE,
    contact_details TEXT,
    department TEXT,
    status TEXT DEFAULT 'Pending',
    FOREIGN KEY (examiner_id) REFERENCES users(user_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS courses (
    course_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_code TEXT NOT NULL UNIQUE,
    course_name TEXT NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'Active'
);

CREATE TABLE IF NOT EXISTS examinations (
    exam_id INTEGER PRIMARY KEY AUTOINCREMENT,
    course_id INTEGER NOT NULL,
    exam_name TEXT NOT NULL,
    exam_type TEXT NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'Active',
    FOREIGN KEY (course_id) REFERENCES courses(course_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exam_rubrics (
    rubric_id INTEGER PRIMARY KEY AUTOINCREMENT,
    examination_id INTEGER NOT NULL,
    criterion_name TEXT NOT NULL,
    maximum_marks REAL NOT NULL,
    weightage REAL NOT NULL,
    description TEXT,
    FOREIGN KEY (examination_id) REFERENCES examinations(exam_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS exam_slots (
    slot_id INTEGER PRIMARY KEY AUTOINCREMENT,
    examination_id INTEGER NOT NULL,
    examiner_id INTEGER NOT NULL,
    slot_date DATE NOT NULL,
    start_time TIME NOT NULL,
    end_time TIME NOT NULL,
    maximum_student_capacity INTEGER NOT NULL,
    available_seats INTEGER NOT NULL,
    slot_creation_start_date DATE,
    slot_creation_end_date DATE,
    slot_booking_start_date DATE,
    slot_booking_end_date DATE,
    status TEXT DEFAULT 'Available',
    FOREIGN KEY (examination_id) REFERENCES examinations(exam_id)
        ON DELETE CASCADE,
    FOREIGN KEY (examiner_id) REFERENCES users(user_id)
        ON DELETE CASCADE,
    CHECK (maximum_student_capacity > 0),
    CHECK (available_seats >= 0),
    CHECK (available_seats <= maximum_student_capacity)
);

CREATE TABLE IF NOT EXISTS bookings (
    booking_id INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id INTEGER NOT NULL,
    slot_id INTEGER NOT NULL,
    booking_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    status TEXT DEFAULT 'Booked',
    FOREIGN KEY (student_id) REFERENCES users(user_id)
        ON DELETE CASCADE,
    FOREIGN KEY (slot_id) REFERENCES exam_slots(slot_id)
        ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS evaluation_scores (
    score_id INTEGER PRIMARY KEY AUTOINCREMENT,
    booking_id INTEGER NOT NULL,
    rubric_id INTEGER NOT NULL,
    marks_obtained REAL NOT NULL,
    remarks TEXT,
    evaluated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (booking_id) REFERENCES bookings(booking_id)
        ON DELETE CASCADE,
    FOREIGN KEY (rubric_id) REFERENCES exam_rubrics(rubric_id)
        ON DELETE CASCADE,
    UNIQUE (booking_id, rubric_id),
    CHECK (marks_obtained >= 0)
);

-- ==========================================
-- EXAMINATION TIMELINE MANAGEMENT
-- ==========================================

CREATE TABLE IF NOT EXISTS examination_timelines (
    timeline_id INTEGER PRIMARY KEY AUTOINCREMENT,

    examination_id INTEGER NOT NULL UNIQUE,

    slot_creation_start_date DATE,
    slot_creation_end_date DATE,

    booking_start_date DATE,
    booking_end_date DATE,

    slot_creation_open INTEGER NOT NULL DEFAULT 0
        CHECK (slot_creation_open IN (0, 1)),

    booking_open INTEGER NOT NULL DEFAULT 0
        CHECK (booking_open IN (0, 1)),

    FOREIGN KEY (examination_id)
        REFERENCES examinations(exam_id)
        ON DELETE CASCADE
);
