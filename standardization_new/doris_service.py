import pymysql
from typing import List, Dict, Any, Optional

class DorisHandler:
    def __init__(self, host: str, port: int, user: str, password: str, database: str):
        self.conn = pymysql.connect(
            host=host,
            port=port,
            user=user,
            password=password,
            database=database,
            charset='utf8',
            autocommit=True  # 自动提交事务
        )
        self.cursor = self.conn.cursor(pymysql.cursors.DictCursor)

    # ---------------- 查询 ----------------
    def select(self, table: str, columns: List[str] = None, where: str = "", params: tuple = ()) -> List[Dict[str, Any]]:
        cols = ", ".join(columns) if columns else "*"
        sql = f"SELECT {cols} FROM {table} {where}"
        self.cursor.execute(sql, params)
        return self.cursor.fetchall()

    # ---------------- 插入 ----------------
    def insert(self, table: str, data: Dict[str, Any]):
        cols = ", ".join(data.keys())
        placeholders = ", ".join(["%s"] * len(data))
        sql = f"INSERT INTO {table} ({cols}) VALUES ({placeholders})"
        self.cursor.execute(sql, tuple(data.values()))
        print(f"已插入 {self.cursor.rowcount} 条数据到 {table}")

    # ---------------- 更新 ----------------
    def update(self, table: str, data: Dict[str, Any], where: str, params: tuple):
        set_clause = ", ".join([f"{k}=%s" for k in data.keys()])
        sql = f"UPDATE {table} SET {set_clause} {where}"
        self.cursor.execute(sql, tuple(data.values()) + params)
        print(f"已更新 {self.cursor.rowcount} 条数据在 {table}")

    # ---------------- 删除 ----------------
    def delete(self, table: str, where: str, params: tuple):
        sql = f"DELETE FROM {table} {where}"
        self.cursor.execute(sql, params)
        print(f"已删除 {self.cursor.rowcount} 条数据在 {table}")

    # ---------------- 关闭连接 ----------------
    def close(self):
        self.cursor.close()
        self.conn.close()


# ---------------- 使用示例 ----------------
if __name__ == "__main__":
    doris = DorisHandler(host="localhost", port=9030, user="root", password="", database="test_db")

    # 插入
    doris.insert("product", {"id": 1, "name": "iPhone 14", "brand": "Apple"})

    # 查询
    result = doris.select("product", columns=["id", "name"], where="WHERE brand=%s", params=("Apple",))
    print(result)

    # 更新
    doris.update("product", {"name": "iPhone 14 Pro"}, where="WHERE id=%s", params=(1,))

    # 删除
    doris.delete("product", where="WHERE id=%s", params=(1,))

    doris.close()