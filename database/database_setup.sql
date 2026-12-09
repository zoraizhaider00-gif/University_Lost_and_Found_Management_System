-- =============================================================================
--  University Lost and Found Management System
--  database_setup.sql  -  creates the MySQL database and its application user
-- =============================================================================
--
--  Run it ONCE, as the MySQL root user (or another user that may create
--  databases and users):
--
--      mysql -u root -p < database_setup.sql
--
--  or open it in MySQL Workbench and press the lightning button.
--
--  BEFORE RUNNING: replace  CHANGE_ME_TO_A_STRONG_PASSWORD  (it appears twice)
--  with your own strong password, and put the same password in backend/.env:
--
--      DB_NAME=university_lost_and_found
--      DB_USER=lostfound_user
--      DB_PASSWORD=<the same password>
--
--  This file creates the empty database only. The tables are then created by
--  Django from the code:   python manage.py migrate
--  (database_schema.sql shows the result, see documentation/DATABASE_DOCUMENTATION.md.)
--
--  It is safe to run again: nothing that already exists is removed.
-- =============================================================================

-- 1. The database. utf8mb4 stores every character, including emoji and Urdu.
CREATE DATABASE IF NOT EXISTS university_lost_and_found
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

-- 2. A user for the Django application, allowed to connect only from this computer.
--    Using it instead of "root" means the website can never touch other databases.
CREATE USER IF NOT EXISTS 'lostfound_user'@'localhost'
    IDENTIFIED BY 'CHANGE_ME_TO_A_STRONG_PASSWORD';
CREATE USER IF NOT EXISTS 'lostfound_user'@'127.0.0.1'
    IDENTIFIED BY 'CHANGE_ME_TO_A_STRONG_PASSWORD';

-- 3. Rights on this one database only (Django needs to create and change the
--    tables when you run "migrate").
GRANT ALL PRIVILEGES ON university_lost_and_found.* TO 'lostfound_user'@'localhost';
GRANT ALL PRIVILEGES ON university_lost_and_found.* TO 'lostfound_user'@'127.0.0.1';

-- 4. Optional: lets "python manage.py test" create and delete its temporary
--    test database (test_university_lost_and_found). Remove on a real server.
GRANT ALL PRIVILEGES ON test_university_lost_and_found.* TO 'lostfound_user'@'localhost';
GRANT ALL PRIVILEGES ON test_university_lost_and_found.* TO 'lostfound_user'@'127.0.0.1';

FLUSH PRIVILEGES;

-- 5. Check: the database exists with the right character set.
SELECT schema_name, default_character_set_name, default_collation_name
FROM information_schema.schemata
WHERE schema_name = 'university_lost_and_found';
