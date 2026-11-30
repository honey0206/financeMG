import os
from contextlib import contextmanager
from pathlib import Path

import mysql.connector
from mysql.connector import pooling
from dotenv import load_dotenv


load_dotenv(Path(__file__).with_name(".env"))

pool = None


def get_pool():
    global pool
    if pool is None:
        pool = pooling.MySQLConnectionPool(
            pool_name="pfm_pool",
            pool_size=5,
            host=os.getenv("DB_HOST", "localhost"),
            port=int(os.getenv("DB_PORT", "3306")),
            user=os.getenv("DB_USER", "root"),
            password=os.getenv("DB_PASSWORD", ""),
            database=os.getenv("DB_NAME", "personal_finance_db"),
        )
    return pool


@contextmanager
def get_db():
    connection = get_pool().get_connection()
    try:
        yield connection
    finally:
        connection.close()


@contextmanager
def cursor(dictionary=True):
    with get_db() as connection:
        cur = connection.cursor(dictionary=dictionary)
        try:
            yield cur, connection
        finally:
            cur.close()
