import psycopg2
from psycopg2.extras import execute_values

from env import PgvectorDataBaseConfig
from util.log_util import logger

# 数据库连接配置
DB_CONFIG = {
    "host": PgvectorDataBaseConfig.db_host,
    "database": PgvectorDataBaseConfig.db_database,
    "user": PgvectorDataBaseConfig.db_username,
    "password": PgvectorDataBaseConfig.db_password,
    "port": PgvectorDataBaseConfig.db_port
}


def connect_to_db():
    """建立数据库连接"""
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        logger.info("成功连接到数据库")
        return conn
    except Exception as e:
        logger.error(f"连接数据库失败: {e}")
        return None


def init_database(conn):
    """设置pgvector扩展和向量表"""
    try:
        with conn.cursor() as cur:
            # 启用pgvector扩展
            cur.execute("CREATE EXTENSION IF NOT EXISTS vector")

            # 创建包含原数据的表
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS business_table_info(
                            id varchar(32) PRIMARY KEY,
                            table_name_eng varchar(256),
                            table_name_zh varchar(256),
                            field_name_eng varchar(256),
                            field_name_zh TEXT,
                            field_type varchar(256),
                            ext json
                        );
                        """)
            cur.execute("""
                        CREATE UNIQUE INDEX IF NOT EXISTS unique_table_field_name
                            ON business_table_info (table_name_eng, field_name_eng);
                        """)

            # 创建案例表
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS "business_table_er_info"(
                                id varchar(32) PRIMARY KEY,
                                table_name_eng varchar(256),
                                table_name_zh varchar(256),
                                field_name_eng varchar(256),
                                field_name_zh TEXT,
                                sub_table_name_eng varchar(256),
                                sub_table_name_zh varchar(256),
                                sub_field_name_eng varchar(256),
                                sub_field_name_zh TEXT,
                                ext json
                            );"""
                        )

            # 创建案例表
            cur.execute("""
                        CREATE TABLE IF NOT EXISTS "case"(
                            id varchar(32) PRIMARY KEY,
                            table_name varchar(256),
                            field_name varchar(256),
                            question TEXT,
                            answer TEXT,
                            embedding vector(1024) -- 支持最大1536维的向量
                        );
                        """)

            conn.commit()
            # print("成功设置向量扩展和表结构")
    except Exception as e:
        logger.error(f"设置数据库结构失败: {e}")
        conn.rollback()


def insert_vectors(conn, data):
    """插入向量数据"""
    try:
        with conn.cursor() as cur:
            # 数据格式: [(content, embedding), ...]
            execute_values(
                cur,
                "INSERT INTO documents (table_name_eng, description, embedding) VALUES %s",
                data
            )
            conn.commit()
            logger.info(f"成功插入 {len(data)} 条向量数据")
    except Exception as e:
        logger.error(f"插入数据失败: {e}")
        conn.rollback()


def search_table_info(conn, query_table, limit=10) -> list[dict]:
    """搜索表结构"""
    try:
        with conn.cursor() as cur:
            cur.execute("""
                        SELECT table_name_eng, table_name_zh, field_name_eng, field_name_zh, ext
                        FROM business_table_info
                        WHERE table_name_eng = %s
                        LIMIT %s
                        """, (query_table, limit))

            results = cur.fetchall()
            # 将结果转换为字典列表
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in results]
            return results
    except Exception as e:
        logger.error(f"查询业务表结构失败: {e}")
        return []

def search_table_field_info(conn, query_table, query_field, limit=50) -> list[dict]:
    """搜索表结构"""
    try:
        with conn.cursor() as cur:
            cur.execute("""
                        SELECT table_name_eng, table_name_zh, field_name_eng, field_name_zh, ext
                        FROM business_table_info
                        WHERE table_name_eng = %s
                            AND field_name_eng = %s
                        LIMIT %s
                        """, (query_table, query_field, limit))

            results = cur.fetchall()
            # 将结果转换为字典列表
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in results]
            return results
    except Exception as e:
        logger.error(f"查询业务表结构失败: {e}")
        return []


def search_er_info(conn, query_table, query_field, limit=10) -> list[dict]:
    """搜索表结构"""
    try:
        with conn.cursor() as cur:
            cur.execute("""
                        SELECT table_name_eng, table_name_zh, field_name_eng, field_name_zh, sub_table_name_eng, sub_table_name_zh, sub_field_name_eng, sub_field_name_zh, ext
                        FROM business_table_er_info
                        WHERE (table_name_eng = %s
                                AND field_name_eng = %s) 
                            OR (sub_table_name_eng = %s
                                AND sub_field_name_eng = %s) 
                        LIMIT %s
                        """, (query_table, query_field, query_table, query_field, limit))

            results = cur.fetchall()
            # 将结果转换为字典列表
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in results]
            return results
    except Exception as e:
        logger.error(f"查询关系表失败: {e}")
        return []


def search_similar_case(conn, query_vector, limit=5) -> list[dict]:
    """搜索相似向量"""
    try:
        with conn.cursor() as cur:
            cur.execute("""
                        SELECT table_name, field_name, question, answer, embedding <-> %s::vector AS distance
                        FROM "case"
                        ORDER BY distance
                        LIMIT %s
                        """, (query_vector, limit))

            results = cur.fetchall()
            # 将结果转换为字典列表
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in results]
            return results
    except Exception as e:
        logger.error(f"搜索相似向量失败: {e}")
        return []

def search_case(conn, table_name: str, field_name: str, limit=5) -> list[dict]:
    """搜索相似向量"""
    try:
        with conn.cursor() as cur:
            cur.execute("""
                        SELECT table_name, field_name, question, answer
                        FROM "case"
                        WHERE table_name = %s
                            AND field_name = %s
                        LIMIT %s
                        """, (table_name, field_name, limit))

            results = cur.fetchall()
            # 将结果转换为字典列表
            columns = [desc[0] for desc in cur.description]
            results = [dict(zip(columns, row)) for row in results]
            return results
    except Exception as e:
        logger.error(f"搜索案例失败: {e}")
        return []

def main():
    DB_CONFIG = {
        "host": "10.23.21.13",
        "database": "rule_gen",
        "user": "rule_gen",
        "password": "rule_gen",
        "port": 5432
    }
    """建立数据库连接"""
    # # 连接数据库
    # conn = connect_to_db()
    # if not conn:
    #     return

    conn = None
    try:
        conn = psycopg2.connect(**DB_CONFIG)
        logger.info("成功连接到数据库")
    except Exception as e:
        logger.error(f"连接数据库失败: {e}")
        return None

    # 设置向量扩展
    init_database(conn)

    # 生成示例数据
    # sample_data = [
    #     ("第一个文档内容", [1.0, 2.0, 3.0]),
    #     ("第二个文档内容", [4.0, 5.0, 6.0]),
    #     ("第三个文档内容", [7.0, 8.0, 9.0]),
    #     ("第四个文档内容", [2.0, 3.0, 4.0]),
    #     ("第五个文档内容", [5.0, 6.0, 7.0]),
    # ]

    # 插入数据
    # insert_vectors(conn, sample_data)

    # 搜索相似向量
    # query_vector = [1.0, 1.0, 1.0]
    # similar_docs = search_similar_table(conn, query_vector)
    #
    # logger.info("\n相似文档搜索结果:")
    # for content, distance in similar_docs:
    #     logger.info(f"内容: {content}, 距离: {distance}")

    # 关闭连接
    conn.close()

    return  None


if __name__ == "__main__":
    main()
