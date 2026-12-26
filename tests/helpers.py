def scalar(conn, sql, params=()):
    cursor = conn.cursor()
    cursor.execute(sql, params)
    value = cursor.fetchone()[0]
    cursor.close()
    return value


def count(conn, table):
    return scalar(conn, f"SELECT COUNT(*) FROM {table}")
