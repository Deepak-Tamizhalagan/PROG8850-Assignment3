PROG8850 Assignment 3 – NYC 311 Service Requests

## Overview
This project develops a Flask web application connected to a MySQL database. 

It automates the ETL (Extract, Transform, Load) process to import NYC 311 Service Request data, applies indexing for optimized queries, and provides a simple web interface for searching and viewing aggregated complaint data. 

Automated Selenium tests are used to verify core functionality.

---

## 1. How to Run the Application
Start all services using Docker:

docker compose up -d --build

This starts:

    MySQL container (prog8850-assignment3-db-1)
    Flask application containe(prog8850-assignment3-app-1)

Once running, open the app in your browser:
    http://localhost:5000

## 2. Load the Data (ETL)
Run the ETL script to import the CSV file into MySQL:

    docker exec -it prog8850-assignment3-app-1 python /etl/etl.py

What this does:

    Reads /data/311_2023_01.csv
    Cleans missing values and invalid fields
    Loads data into nyc311.service_requests
    Records ingestion stats in nyc311.etl_runs

Verify successful data load:

    docker exec -it prog8850-assignment3-db-1 \
        mysql -uappuser -papppass -e "SELECT COUNT(*) FROM nyc311.service_requests;"

## 3. Web Application Routes
    /	Home page
    /search	Filter complaints by date range, borough, and complaint type
    /aggregate	Displays total complaints per borough
    /dbcheck	Confirms database connection status

Example URLs:

http://localhost:5000/search

http://localhost:5000/aggregate

## 4. Database Schema and Indexes
Database: nyc311

Main Table: service_requests

Schema defined in: db/schema.sql

Indexes created to improve query performance:

    CREATE INDEX idx_borough ON service_requests(borough);
    CREATE INDEX idx_complaint_type ON service_requests(complaint_type);
    CREATE INDEX idx_created_date ON service_requests(created_date);

Test index usage:

docker exec -it prog8850-assignment3-db-1 \
  mysql -uappuser -papppass -e "EXPLAIN SELECT id FROM nyc311.service_requests WHERE borough='QUEENS' AND complaint_type='Noise - Residential';"

## 5. Automated Testing
Test Framework: Pytest + Selenium

Run all tests:

    $env:BROWSER="edge"
    pytest -q
	
Tests included:

Positive test – search returns results

Negative test – invalid filters return 0 results

Aggregate test – “Complaints per Borough” page loads correctly

Expected output:

**3 passed in 5.04s**

## 6. Requirements
Dependencies (in requirements.txt):

Flask

pymysql

SQLAlchemy

pandas

webdriver-manager

pytest

selenium>=4.10

If running locally (outside Docker):

pip install -r requirements.txt

## 7. Project Details
Language: Python 3.13

Framework: Flask

Database: MySQL 8.0

ETL: Python + Pandas + PyMySQL

Testing: Selenium + Pytest

Deployment: Docker Compose

## 8. Commands Summary
    Build and start containers	docker compose up -d --build
    Run ETL script	docker exec -it prog8850-assignment3-app-1 python /etl/etl.py
    Check loaded rows	docker exec -it prog8850-assignment3-db-1 mysql -uappuser -papppass -e "SELECT COUNT(*) FROM nyc311.service_requests;"
    Run Selenium tests	$env:BROWSER="edge"; pytest -q
    Stop containers	docker compose down
