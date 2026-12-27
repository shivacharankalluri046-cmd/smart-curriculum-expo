-- Smart Curriculum database schema (MySQL 8+)
-- Safe for an existing database: CREATE TABLE IF NOT EXISTS does not replace data.
CREATE DATABASE IF NOT EXISTS smart_curriculum CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE smart_curriculum;

CREATE TABLE IF NOT EXISTS users (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  name VARCHAR(100) NOT NULL,
  email VARCHAR(100) NOT NULL UNIQUE,
  password VARCHAR(255) NOT NULL,
  role VARCHAR(20) NOT NULL DEFAULT 'Student'
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS subjects (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  subject_name VARCHAR(100) NOT NULL
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS assignments (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  title VARCHAR(200) NOT NULL,
  description TEXT,
  subject_id INT NULL,
  status VARCHAR(20) NOT NULL DEFAULT 'Pending',
  due_date DATE NULL,
  CONSTRAINT fk_assignments_user FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
  CONSTRAINT fk_assignments_subject FOREIGN KEY (subject_id) REFERENCES subjects(id)
) ENGINE=InnoDB;

CREATE TABLE IF NOT EXISTS results (
  id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
  user_id INT NULL,
  assignment_id INT NULL,
  marks INT NULL,
  CONSTRAINT fk_results_user FOREIGN KEY (user_id) REFERENCES users(id),
  CONSTRAINT fk_results_assignment FOREIGN KEY (assignment_id) REFERENCES assignments(id)
) ENGINE=InnoDB;
