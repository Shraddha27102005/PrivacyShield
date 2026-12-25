CREATE DATABASE IF NOT EXISTS privacyshield
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE privacyshield;

CREATE TABLE IF NOT EXISTS scans (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename VARCHAR(255) NOT NULL,
    file_type VARCHAR(10) NOT NULL,
    risk_score INT NOT NULL DEFAULT 0,
    findings_json JSON NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
