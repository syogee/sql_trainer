from .models import Question

def create_q1():
    seed = """
    DROP TABLE IF EXISTS orders;
    DROP TABLE IF EXISTS customers;
    CREATE TABLE customers (
      customer_id INTEGER PRIMARY KEY,
      customer_name TEXT NOT NULL,
      city TEXT
    );
    CREATE TABLE orders (
      order_id INTEGER PRIMARY KEY,
      customer_id INTEGER NOT NULL,
      order_date TEXT NOT NULL,
      amount REAL NOT NULL,
      FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
    );
    INSERT INTO customers (customer_id, customer_name, city) VALUES
      (1, 'Anand', 'Chennai'),
      (2, 'Priya', 'Bengaluru'),
      (3, 'Vikram', 'Hyderabad'),
      (4, 'Kumar', 'Chennai');
    INSERT INTO orders (order_id, customer_id, order_date, amount) VALUES
      (101, 1, '2024-01-05', 1200.00),
      (102, 1, '2024-02-10', 500.00),
      (103, 2, '2024-01-12', 750.50),
      (104, 2, '2024-01-20', 199.49),
      (105, 3, '2023-12-28', 300.00),
      (106, 4, '2024-01-31', 1000.00),
      (107, 4, '2024-03-02', 250.00);
    """
    solution = """
    SELECT c.customer_name, SUM(o.amount) AS total_jan_amount
    FROM customers c
    JOIN orders o ON o.customer_id = c.customer_id
    WHERE o.order_date >= '2024-01-01' AND o.order_date <= '2024-01-31'
    GROUP BY c.customer_name
    ORDER BY c.customer_name;
    """
    return Question.objects.create(
        title="Customers who placed orders in January",
        prompt="Return each customer's name and their total ordered amount in January 2024. Columns: customer_name, total_jan_amount. Only customers with at least one January order. Order by customer_name.",
        hint="Join customers to orders on customer_id. Filter order_date between '2024-01-01' and '2024-01-31'. Use SUM(amount) and GROUP BY customer_name.",
        seed_sql=seed.strip(),
        solution_sql=solution.strip(),
        order_matters=True,
        max_rows=1000
    )

def create_q2():
    seed = """
    DROP TABLE IF EXISTS employees;
    DROP TABLE IF EXISTS departments;
    CREATE TABLE departments (
      dept_id INTEGER PRIMARY KEY,
      dept_name TEXT NOT NULL
    );
    CREATE TABLE employees (
      emp_id INTEGER PRIMARY KEY,
      emp_name TEXT NOT NULL,
      dept_id INTEGER NOT NULL,
      salary INTEGER NOT NULL,
      FOREIGN KEY (dept_id) REFERENCES departments(dept_id)
    );
    INSERT INTO departments (dept_id, dept_name) VALUES
      (10, 'Finance'),
      (20, 'IT'),
      (30, 'HR');
    INSERT INTO employees (emp_id, emp_name, dept_id, salary) VALUES
      (1, 'Anand', 20, 90000),
      (2, 'Priya', 10, 88000),
      (3, 'Vikram', 20, 120000),
      (4, 'Kumar', 30, 70000),
      (5, 'Neha', 10, 94000),
      (6, 'Sunil', 20, 91000);
    """
    solution = """
    SELECT d.dept_name, COUNT(*) AS high_earners
    FROM employees e
    JOIN departments d ON d.dept_id = e.dept_id
    WHERE e.salary >= 90000
    GROUP BY d.dept_name
    ORDER BY d.dept_name;
    """
    return Question.objects.create(
        title="Employees by department with salary >= 90000",
        prompt="Return dept_name and number of employees with salary >= 90,000. Only include departments with at least one such employee. Order by dept_name.",
        hint="Join employees to departments on dept_id. Filter salary >= 90000. GROUP BY dept_name and COUNT(*).",
        seed_sql=seed.strip(),
        solution_sql=solution.strip(),
        order_matters=True,
        max_rows=1000
    )