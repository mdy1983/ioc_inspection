-- MySQL 8 初始化（也可由应用启动时自动建库建表）
CREATE DATABASE IF NOT EXISTS patrol_reports
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'patrol'@'%' IDENTIFIED BY 'your_password';
GRANT ALL PRIVILEGES ON patrol_reports.* TO 'patrol'@'%';
FLUSH PRIVILEGES;

USE patrol_reports;

-- 表结构由 report-receiver 启动时 db_store.init_database() 自动创建
