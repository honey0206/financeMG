CREATE DATABASE personal_finance_db;
USE personal_finance_db;

SELECT DATABASE();


CREATE TABLE users (
    user_id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
SHOW TABLES;

DESCRIBE users;

INSERT INTO users (name, email)
VALUES ('Anuj', 'anujrajverma6261@gmail.com');

SELECT * FROM users;

CREATE TABLE accounts (
    account_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    account_name VARCHAR(100) NOT NULL,
    account_type ENUM('Cash', 'Bank', 'Savings', 'Other') NOT NULL,
    opening_balance DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (user_id, account_name),

    CONSTRAINT fk_accounts_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

SHOW TABLES;
DESCRIBE accounts;

SHOW CREATE TABLE accounts;

SELECT
    u.user_id,
    u.name,
    a.account_id,
    a.account_name,
    a.account_type,
    a.opening_balance
FROM users u
INNER JOIN accounts a
    ON u.user_id = a.user_id;
    

INSERT INTO accounts
(user_id, account_name, account_type, opening_balance)
VALUES
(1, 'Cash', 'Cash', 2500.00),
(1, 'Savings Account', 'Savings', 10000.00),
(1, 'Bank Account', 'Bank', 5000.00);

SELECT * FROM accounts;

SELECT
    account_id,
    account_name,
    account_type,
    opening_balance
FROM accounts
ORDER BY opening_balance DESC;

SELECT
    u.name,
    a.account_name,
    a.account_type,
    a.opening_balance
FROM users u
INNER JOIN accounts a
    ON u.user_id = a.user_id;
    

CREATE TABLE categories (
    category_id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NOT NULL,
    category_name VARCHAR(100) NOT NULL,
    category_type ENUM('Income', 'Expense') NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    UNIQUE (user_id, category_name, category_type),

    CONSTRAINT fk_categories_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);
SHOW TABLES;
DESCRIBE categories;
SHOW CREATE TABLE categories;

INSERT INTO categories
(user_id, category_name, category_type)
VALUES
(1, 'Salary', 'Income'),
(1, 'Freelance', 'Income'),
(1, 'Business', 'Income'),
(1, 'Other Income', 'Income');

INSERT INTO categories
(user_id, category_name, category_type)
VALUES
(1, 'Food', 'Expense'),
(1, 'Transportation', 'Expense'),
(1, 'Education', 'Expense'),
(1, 'Shopping', 'Expense'),
(1, 'Entertainment', 'Expense'),
(1, 'Healthcare', 'Expense'),
(1, 'Rent', 'Expense'),
(1, 'Utilities', 'Expense'),
(1, 'Other Expenses', 'Expense');

SELECT * FROM categories
ORDER BY category_type, category_name;

SELECT *
FROM categories
WHERE category_type = 'Expense';

SELECT *
FROM categories
WHERE category_type = 'Income';

CREATE TABLE transactions (
    transaction_id INT AUTO_INCREMENT PRIMARY KEY,

    user_id INT NOT NULL,
    account_id INT NOT NULL,
    category_id INT NOT NULL,

    amount DECIMAL(12,2) NOT NULL,
    transaction_date DATE NOT NULL,
    description VARCHAR(255),

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_transactions_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT fk_transactions_accounts
        FOREIGN KEY (account_id)
        REFERENCES accounts(account_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT fk_transactions_categories
        FOREIGN KEY (category_id)
        REFERENCES categories(category_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE
);

SHOW TABLES;

DESCRIBE transactions;

SHOW CREATE TABLE transactions;

INSERT INTO transactions
(user_id, account_id, category_id, amount, transaction_date, description)
VALUES
(1, 1, 1, 25000.00, '2026-11-01', 'Monthly Salary'),
(1, 1, 5, 150.00, '2026-11-02', 'Groceries'),
(1, 2, 6, 500.00, '2026-11-03', 'Transportation'),
(1, 3, 2, 5000.00, '2026-11-05', 'Freelance Payment'),
(1, 1, 7, 1200.00, '2026-11-06', 'Course Materials'),
(1, 1, 9, 350.00, '2026-11-07', 'Entertainment');

SELECT * FROM transactions;

SELECT
    t.transaction_id,
    t.transaction_date,
    t.description,
    t.amount,
    a.account_name,
    c.category_name,
    c.category_type
FROM transactions t
INNER JOIN accounts a
    ON t.account_id = a.account_id
INNER JOIN categories c
    ON t.category_id = c.category_id
ORDER BY t.transaction_date;


SELECT
    t.transaction_id,
    t.transaction_date,
    t.description,
    t.amount,
    c.category_name
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Income';


SELECT
    t.transaction_id,
    t.transaction_date,
    t.description,
    t.amount,
    c.category_name
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Expense';

SELECT SUM(t.amount) AS total_income
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Income';

SELECT SUM(t.amount) AS total_expenses
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Expense';

SELECT
    SUM(CASE
        WHEN c.category_type = 'Income' THEN t.amount
        ELSE 0
    END) -
    SUM(CASE
        WHEN c.category_type = 'Expense' THEN t.amount
        ELSE 0
    END) AS balance
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id;
    
SELECT COUNT(*) AS total_transactions
FROM transactions;


SELECT
    MAX(amount) AS highest_transaction,
    MIN(amount) AS lowest_transaction
FROM transactions;


SELECT AVG(amount) AS average_transaction
FROM transactions;


SELECT
    c.category_name,
    SUM(t.amount) AS total_expenses
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Expense'
GROUP BY c.category_name;


SELECT
    c.category_name,
    SUM(t.amount) AS total_income
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Income'
GROUP BY c.category_name;

SELECT
    c.category_name,
    COUNT(t.transaction_id) AS total_transactions
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
GROUP BY c.category_name;

SELECT
    c.category_name,
    SUM(t.amount) AS total_expenses
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Expense'
GROUP BY c.category_name
HAVING SUM(t.amount) > 300;

SELECT
    c.category_name,
    SUM(t.amount) AS total_expenses
FROM transactions t
INNER JOIN categories c
    ON t.category_id = c.category_id
WHERE c.category_type = 'Expense'
GROUP BY c.category_name
ORDER BY total_expenses DESC;


CREATE TABLE budgets (
    budget_id INT AUTO_INCREMENT PRIMARY KEY,

    user_id INT NOT NULL,
    category_id INT NULL,

    budget_month DATE NOT NULL,
    budget_amount DECIMAL(12,2) NOT NULL,

    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,

    CONSTRAINT fk_budgets_users
        FOREIGN KEY (user_id)
        REFERENCES users(user_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT fk_budgets_categories
        FOREIGN KEY (category_id)
        REFERENCES categories(category_id)
        ON DELETE RESTRICT
        ON UPDATE CASCADE,

    CONSTRAINT chk_budget_amount
        CHECK (budget_amount > 0)
);

SHOW TABLES;
DESCRIBE budgets;
SHOW CREATE TABLE budgets;

INSERT INTO budgets
(user_id, category_id, budget_month, budget_amount)
VALUES

(1, NULL, '2026-11-01', 15000.00),

(1, 5, '2026-11-01', 3000.00),

(1, 6, '2026-11-01', 2000.00),

(1, 7, '2026-11-01', 5000.00),

(1, 9, '2026-11-01', 1500.00);

SELECT * FROM budgets;

SELECT
    b.budget_id,
    b.budget_month,
    c.category_name,
    b.budget_amount
FROM budgets b
LEFT JOIN categories c
    ON b.category_id = c.category_id;
    

SELECT
    b.budget_month,
    b.budget_amount AS total_budget,

    COALESCE(
        SUM(
            CASE
                WHEN c.category_type = 'Expense'
                THEN t.amount
                ELSE 0
            END
        ), 0
    ) AS total_expenses,

    b.budget_amount - COALESCE(
        SUM(
            CASE
                WHEN c.category_type = 'Expense'
                THEN t.amount
                ELSE 0
            END
        ), 0
    ) AS remaining_budget,

    ROUND(
        (
            COALESCE(
                SUM(
                    CASE
                        WHEN c.category_type = 'Expense'
                        THEN t.amount
                        ELSE 0
                    END
                ), 0
            ) / b.budget_amount
        ) * 100,
        2
    ) AS budget_used_percentage,

    CASE
        WHEN COALESCE(
            SUM(
                CASE
                    WHEN c.category_type = 'Expense'
                    THEN t.amount
                    ELSE 0
                END
            ), 0
        ) > b.budget_amount
        THEN 'Budget Exceeded'
        ELSE 'Within Budget'
    END AS budget_status

FROM budgets b

LEFT JOIN transactions t
    ON b.user_id = t.user_id
    AND t.transaction_date >= b.budget_month
    AND t.transaction_date < DATE_ADD(
        b.budget_month, INTERVAL 1 MONTH
    )

LEFT JOIN categories c
    ON t.category_id = c.category_id

WHERE b.category_id IS NULL
    AND b.budget_month = '2026-11-01'

GROUP BY
    b.budget_id,
    b.budget_month,
    b.budget_amount;
    
    
SELECT
    b.budget_month,
    c.category_name,

    b.budget_amount AS allocated_budget,

    COALESCE(SUM(t.amount), 0) AS actual_expenses,

    b.budget_amount - COALESCE(SUM(t.amount), 0)
        AS remaining_budget,

    ROUND(
        (COALESCE(SUM(t.amount), 0) / b.budget_amount) * 100,
        2
    ) AS budget_used_percentage,

    CASE
        WHEN COALESCE(SUM(t.amount), 0) > b.budget_amount
            THEN 'Budget Exceeded'
        ELSE 'Within Budget'
    END AS budget_status

FROM budgets b

INNER JOIN categories c
    ON b.category_id = c.category_id

LEFT JOIN transactions t
    ON b.user_id = t.user_id
    AND b.category_id = t.category_id
    AND t.transaction_date >= b.budget_month
    AND t.transaction_date < DATE_ADD(
        b.budget_month, INTERVAL 1 MONTH
    )

WHERE b.category_id IS NOT NULL
    AND c.category_type = 'Expense'
    AND b.budget_month = '2026-11-01'

GROUP BY
    b.budget_id,
    b.budget_month,
    c.category_name,
    b.budget_amount

ORDER BY
    actual_expenses DESC;
    

SELECT
    c.category_name,
    b.budget_amount AS allocated_budget,
    COALESCE(SUM(t.amount), 0) AS actual_expenses,

    COALESCE(SUM(t.amount), 0) - b.budget_amount
        AS exceeded_amount

FROM budgets b

INNER JOIN categories c
    ON b.category_id = c.category_id

LEFT JOIN transactions t
    ON b.user_id = t.user_id
    AND b.category_id = t.category_id
    AND t.transaction_date >= b.budget_month
    AND t.transaction_date < DATE_ADD(
        b.budget_month, INTERVAL 1 MONTH
    )

WHERE b.category_id IS NOT NULL
    AND c.category_type = 'Expense'
    AND b.budget_month = '2026-11-01'

GROUP BY
    b.budget_id,
    c.category_name,
    b.budget_amount

HAVING SUM(
    CASE
        WHEN t.transaction_id IS NOT NULL THEN t.amount
        ELSE 0
    END
) > b.budget_amount;


UPDATE budgets
SET budget_amount = 100.00
WHERE budget_id = 2;

SELECT * FROM budgets
WHERE budget_id = 2;

UPDATE budgets
SET budget_amount = 3000.00
WHERE budget_id = 2;

SELECT * FROM budgets
WHERE budget_id = 2;

UPDATE transactions
SET description = 'Movie and Entertainment'
WHERE transaction_id = 6;

SELECT *
FROM transactions
WHERE transaction_id = 6;


UPDATE transactions
SET amount = 400.00
WHERE transaction_id = 6;

SELECT *
FROM transactions
WHERE transaction_id = 6;

DELETE FROM transactions
WHERE transaction_id = 6;

SELECT *
FROM transactions;

INSERT INTO transactions
(user_id, account_id, category_id, amount, transaction_date, description)
VALUES
(1, 1, 9, 350.00, '2026-11-07', 'Entertainment');

SELECT *
FROM transactions
WHERE amount > (
    SELECT AVG(amount)
    FROM transactions
);

CREATE OR REPLACE VIEW transaction_details AS
SELECT
    t.transaction_id,
    u.name AS user_name,
    a.account_name,
    c.category_name,
    c.category_type,
    t.amount,
    t.transaction_date,
    t.description
FROM transactions t
JOIN users u ON t.user_id = u.user_id
JOIN accounts a ON t.account_id = a.account_id
JOIN categories c ON t.category_id = c.category_id;

SELECT * FROM transaction_details;
