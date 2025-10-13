import pandas as pd
import asyncio
import argparse
import random
import string
import psycopg2
from psycopg2.extras import execute_values

def generate_random_string(length=16):
    """
    生成指定长度的随机字符串，不包含短横线(-)

    参数:
        length: 字符串长度，默认16

    返回:
        随机字符串
    """
    # 定义可用字符集：字母(大小写) + 数字
    characters = string.ascii_letters + string.digits
    # 随机选择字符并拼接
    random_str = ''.join(random.choice(characters) for _ in range(length))
    return random_str

async def load_meta_data_to_pg(excel_file: str, pgvector_conn, type: str="元数据"):

    # 连接数据库
    # pgvector_conn = use_pgvector.connect_to_db()
    # 检查表是否存在，不存在则创建
    # use_pgvector.init_database(pgvector_conn)

    # 读取Excel文件的所有sheet
    excel_file_obj = pd.ExcelFile(excel_file)

    file_type = 0
    if type == "元数据":
        file_type = 1
    elif type == "表结构":
        file_type = 2
    else:
        return {
            'message': "文件类型错误",
            'success_count': 0,
            'fail_details': 0
        }

    success_count = 0
    fail_details = []

    # 遍历每个sheet
    for sheet_name in excel_file_obj.sheet_names:
        # 读取sheet数据
        df = pd.read_excel(excel_file, sheet_name=sheet_name)

        # 遍历每一行
        for index, row in df.iterrows():
            try:
                # 将行数据转换为字典
                row_data : dict = row.to_dict()

                sql = (f"INSERT INTO business_table_info (id, table_name_eng, table_name_zh, field_name_eng, field_name_zh, field_type, ext) VALUES %s"
                       f"ON CONFLICT (table_name_eng, field_name_eng) DO UPDATE SET "
                       f"table_name_zh = EXCLUDED.table_name_zh, "
                       f"field_name_zh = EXCLUDED.field_name_zh, "
                       f"field_type = EXCLUDED.field_type, "
                       f"ext = EXCLUDED.ext")

                if file_type == 2:
                    params = [(generate_random_string(32), row_data['表英文名'], row_data['表中文名'], row_data['字段'], row_data['字段中文名'], row_data['字段类型'], '{}')]
                else:
                    params = [(generate_random_string(32), row_data['表名'], row_data['表中文名'], row_data['字段代码'], row_data['字段名称'], row_data['字段类型'], '{}')]

                # 执行插入操作
                with pgvector_conn.cursor() as cur:
                    execute_values(cur, sql, params)
                    pgvector_conn.commit()

                success_count += 1

            except Exception as e:
                fail_details.append({
                    'sheet': sheet_name,
                    'row': index + 1,
                    'error': str(e)
                })
                print(f"处理sheet '{sheet_name}' 第 {index + 1} 行时出错: {e}")

                pgvector_conn.rollback()

    result_msg = f"成功处理 {success_count} 行数据"
    if fail_details:
        result_msg += f"，失败 {len(fail_details)} 行"

    return {
        'message': result_msg,
        'success_count': success_count,
        'fail_details': fail_details
    }

# 使用示例
async def main():
    # 创建参数解析器
    parser = argparse.ArgumentParser(description='处理Excel文件并导入数据库')
    parser.add_argument("excel", help="Excel文件路径（必填）")
    parser.add_argument('type', help='文件格式: 元数据 或 表结构')

    # 解析命令行参数
    args = parser.parse_args()

    # 数据库配置
    DB_CONFIG = {
        "host": "10.23.21.13",
        "database": "rule_gen",
        "user": "rule_gen",
        "password": "rule_gen",
        "port": 5432
    }
    """建立数据库连接"""
    pgvector_conn = None
    try:
        pgvector_conn = psycopg2.connect(**DB_CONFIG)
    except Exception as e:
        return None

    # Excel文件路径
    # excel_file = "表结构.xlsx"
    excel_file = args.excel
    file_type = args.type

    # 读取Excel数据并插入数据库
    result = await load_meta_data_to_pg(excel_file, pgvector_conn, type=file_type)
    print(result['message'])

    # if result['fail_details']:
    #     print("失败详情:")
    #     for fail in result['fail_details']:
    #         print(f"  Sheet: {fail['sheet']}, 行: {fail['row']}, 错误: {fail['error']}")

# 如果需要直接运行
if __name__ == "__main__":
    asyncio.run(main())
    pass
