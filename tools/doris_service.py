import pymysql
from typing import List, Tuple, Dict, Any, Optional


class DorisDB:
    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        self.config = {
            "host": host,
            "port": port,
            "user": user,
            "password": password,
            "database": database,
            "charset": "utf8mb4",
            "cursorclass": pymysql.cursors.DictCursor
        }
        self.conn = None

    def connect(self):
        if self.conn is None or not self.conn.open:
            self.conn = pymysql.connect(**self.config)

    def close(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def execute(self, sql: str, params: Optional[Tuple[Any, ...]] = None) -> int:
        self.connect()
        with self.conn.cursor() as cursor:
            rowcount = cursor.execute(sql, params)
        self.conn.commit()
        return rowcount

    def query(self, sql: str, params: Optional[Tuple[Any, ...]] = None) -> List[Dict[str, Any]]:
        self.connect()
        with self.conn.cursor() as cursor:
            cursor.execute(sql, params)
            result = cursor.fetchall()
        return result

    def insert(self, table: str, data: Dict[str, Any]) -> int:
        keys = ", ".join(data.keys())
        values_placeholders = ", ".join(["%s"] * len(data))
        sql = f"INSERT INTO {table} ({keys}) VALUES ({values_placeholders})"
        return self.execute(sql, tuple(data.values()))

    def insert_many(self, table: str, data_list: List[Dict[str, Any]]) -> int:
        """
        批量插入多条记录
        :param table: 表名
        :param data_list: 数据列表，每个元素是 {col: value}
        :return: 插入的总行数
        """
        if not data_list:
            return 0

        keys = ", ".join(data_list[0].keys())
        placeholders = ", ".join(["%s"] * len(data_list[0]))
        sql = f"INSERT INTO {table} ({keys}) VALUES ({placeholders})"

        values = [tuple(d.values()) for d in data_list]

        self.connect()
        with self.conn.cursor() as cursor:
            rowcount = cursor.executemany(sql, values)
        self.conn.commit()
        return rowcount

    def update(self, table: str, data: Dict[str, Any], where: str, params: Tuple[Any, ...]) -> int:
        set_clause = ", ".join([f"{k}=%s" for k in data.keys()])
        sql = f"UPDATE {table} SET {set_clause} WHERE {where}"
        return self.execute(sql, tuple(data.values()) + params)

    def delete(self, table: str, where: str, params: Tuple[Any, ...]) -> int:
        sql = f"DELETE FROM {table} WHERE {where}"
        return self.execute(sql, params)

    def select(self, table: str, columns: List[str], where: Optional[str] = None,
               params: Optional[Tuple[Any, ...]] = None) -> List[Dict[str, Any]]:
        cols = ", ".join(columns)
        sql = f"SELECT {cols} FROM {table}"
        if where:
            sql += f" WHERE {where}"
        return self.query(sql, params)