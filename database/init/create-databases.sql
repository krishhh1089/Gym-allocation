\getenv password IDENTITY_PASSWORD
CREATE ROLE gym_identity LOGIN PASSWORD :'password';
CREATE DATABASE gym_identity OWNER gym_identity;
REVOKE ALL ON DATABASE gym_identity FROM PUBLIC;
\getenv password STUDENT_PASSWORD
CREATE ROLE gym_student LOGIN PASSWORD :'password';
CREATE DATABASE gym_student OWNER gym_student;
REVOKE ALL ON DATABASE gym_student FROM PUBLIC;
\getenv password SLOT_PASSWORD
CREATE ROLE gym_slot LOGIN PASSWORD :'password';
CREATE DATABASE gym_slot OWNER gym_slot;
REVOKE ALL ON DATABASE gym_slot FROM PUBLIC;
\getenv password ALLOCATION_PASSWORD
CREATE ROLE gym_allocation LOGIN PASSWORD :'password';
CREATE DATABASE gym_allocation OWNER gym_allocation;
REVOKE ALL ON DATABASE gym_allocation FROM PUBLIC;
\getenv password ATTENDANCE_PASSWORD
CREATE ROLE gym_attendance LOGIN PASSWORD :'password';
CREATE DATABASE gym_attendance OWNER gym_attendance;
REVOKE ALL ON DATABASE gym_attendance FROM PUBLIC;
\getenv password NOTIFICATION_PASSWORD
CREATE ROLE gym_notification LOGIN PASSWORD :'password';
CREATE DATABASE gym_notification OWNER gym_notification;
REVOKE ALL ON DATABASE gym_notification FROM PUBLIC;
\getenv password COMPLAINT_PASSWORD
CREATE ROLE gym_complaint LOGIN PASSWORD :'password';
CREATE DATABASE gym_complaint OWNER gym_complaint;
REVOKE ALL ON DATABASE gym_complaint FROM PUBLIC;
\getenv password REPORT_PASSWORD
CREATE ROLE gym_report LOGIN PASSWORD :'password';
CREATE DATABASE gym_report OWNER gym_report;
REVOKE ALL ON DATABASE gym_report FROM PUBLIC;
