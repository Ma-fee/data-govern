import psycopg2
from psycopg2.extras import execute_values
import numpy as np

from env import PgvectorDataBaseConfig
from util.log_util import logger
import asyncpg  # 使用 asyncpg 库来支持异步操作


async def get_db_pool():
    # 这里应该包含您数据库的实际连接信息
    # 建议使用连接池以提高性能
    # 在实际应用中，请从配置文件或环境变量中读取这些信息
    return await asyncpg.create_pool(
        user='PgvectorDataBaseConfig.db_username',
        password='PgvectorDataBaseConfig.db_password',
        database='PgvectorDataBaseConfig.db_database',
        host='PgvectorDataBaseConfig.db_host',
        port='PgvectorDataBaseConfig.db_port'
    )


async def get_column_details_from_db(table_names: list, db_pool):
    """
    根据表名列表，从PostgreSQL数据库查询字段详细信息。
    """
    if not table_names:
        return {}

    # SQL查询，用于从系统表中获取字段名、数据类型和字段注释
    query = """
    SELECT
        t.relname AS table_name,
        a.attname AS column_name,
        d.description AS column_comment,
        pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type
    FROM
        pg_catalog.pg_class t
    JOIN
        pg_catalog.pg_attribute a ON a.attrelid = t.oid
    LEFT JOIN
        pg_catalog.pg_description d ON d.objoid = a.attrelid AND d.objsubid = a.attnum
    WHERE
        t.relkind = 'r'  -- 'r' 表示普通表
        AND a.attnum > 0 -- 排除系统字段
        AND NOT a.attisdropped
        AND t.relname = ANY($1)
    ORDER BY
        t.relname, a.attnum;
    """

    column_details = {}
    async with db_pool.acquire() as connection:
        records = await connection.fetch(query, table_names)
        for record in records:
            table = record['table_name']
            if table not in column_details:
                column_details[table] = []
            column_details[table].append({
                "字段": record['column_name'],
                "字段中文名": record['column_comment'] or '',  # 如果注释为空，则使用空字符串
                "字段类型": record['data_type']
            })

    return column_details