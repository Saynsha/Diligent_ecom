# Quick Start Guide:
1. git clone https://github.com/Saynsha/Diligent_ecom.git

# 2. Then move into the project:
cd Diligent_ecom

# 3. Verify Project Structure
After cloning, you should see:

diligent/
│
├── data_raw/                 # auto-generated synthetic data
├── data_processed/           # optional processed data
├── sql/
│   ├── schema.sql            # database schema
│   ├── analytics.sql         # analytical SQL queries
│
├── src/
│   ├── generate_data.py      # creates CSVs
│   ├── load_sqlite.py        # loads CSVs → SQLite
│   ├── run_queries.py        # runs analytics.sql using Python
│
├── ecom.db                   # auto-generated SQLite DB
├── run.sh                    # (optional) helper shell script
├── README.md
└── .gitignore

# 4. Install Requirements (Python 3):
This project uses only lightweight Python modules.
Install dependencies:
pip install faker pandas


# 5. Generate Synthetic E-Commerce Data: 
This script will create 20+ CSV files representing realistic e-commerce data like " customers, orders, order_items, shipments, payments, refunds, reviews)
Run: python src/generate_data.py

After execution (example): This will appear :
data_raw/
  customers.csv
  products.csv
  orders.csv
  order_items.csv
  payments.csv
  refunds.csv
  ...

# 7. Load All Data Into SQLite:
Run: python src/load_sqlite.py

Expected output:
[INFO] Creating fresh ecom.db
[INFO] Loading customers.csv (10000 rows)
[INFO] Loading orders.csv (50000 rows)
[INFO] Loading order_items.csv (200000 rows)
...
[INFO] All tables loaded successfully.

# 8. A new file will appear: ecom.db  

# 9. Run Analytics Queries (Using the sqlite3 CLI):
sqlite3 --version
sqlite3 ecom.db < sql/analytics.sql

# 10. Try out the complex quesries to fetch insights aboit the ecommerce platform:

10.1  Top 20 customers by total revenue from successful payments
"SELECT
    c.customer_id,
    c.first_name || ' ' || c.last_name AS customer_name,
    c.email,
    SUM(p.amount) AS total_revenue,
    COUNT(DISTINCT p.payment_id) AS successful_payments
FROM customers AS c
JOIN orders AS o ON o.customer_id = c.customer_id
JOIN payments AS p ON p.order_id = o.order_id
WHERE p.payment_status IN ('captured', 'paid', 'authorized')
GROUP BY c.customer_id
ORDER BY total_revenue DESC
LIMIT 20;"

****Other complex queries involving joins are in this directory path: diligent\sql\analytics.sql *****


# 11. Have fun exploring your Ecommerce world: 
Try Queries Manually:
11.1 Start SQLite shell: sqlite3 ecom.db
11.2 List all tables: .tables
11.3 View structure of a table: .schema orders
11.4 Run a demo query: SELECT * FROM customers LIMIT 5;
11.5 Count rows: SELECT COUNT(*) FROM orders;
11.6 Exit SQLite: .exit







