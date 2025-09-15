# (您的主文件)

# 导入必要的模块
from util import use_pgvector, use_opanai, use_mysql, use_postgresql
from util.log_util import logger
import json

# 假设 search_desc_by_table_names 仍然从某个数据库获取CREATE TABLE语句
from util.use_mysql import search_desc_by_table_names


async def rag_generate_rule(query: str):
    if not query:
        return "请输入问题"

    # ----------------------------------------------------------------------
    # 步骤 1: 提取表名并进行向量匹配 (逻辑不变)
    # ----------------------------------------------------------------------
    prompt = [
        {"role": "system", "content": f"""
        需要从用户问题中抽取表名，请返回一个Python列表格式的字符串，例如：["表名1", "表名2"]。
        例如：用户问题："请查询表A和表B的交集"，则返回：["A", "B"]。
        请根据用户问题，抽取表名，请勿返回其他内容。
      """},
        {"role": "user", "content": query}
    ]
    tables_in_query_str = await use_opanai.generation_rule(prompt)
    try:
        tables_in_query = json.loads(tables_in_query_str)
    except json.JSONDecodeError:
        tables_in_query = []

    query_emb = await use_opanai.generation_vector(query)
    pgvector_conn = use_pgvector.connect_to_db()
    similar_docs = use_pgvector.search_similar_table(pgvector_conn, query_emb, limit=4)
    rerank_docs = await use_opanai.rerank_documents(query, similar_docs, top_n=2)
    table_name_list = [similar_docs[int(index.strip()) - 1][0] for index in rerank_docs.strip('[]').split(',')]
    final_table_list = list(dict.fromkeys(table_name_list + tables_in_query))
    logger.info(f"【final_table_list】:  {final_table_list}")

    # ----------------------------------------------------------------------
    # 步骤 2: 从数据库获取字段详细信息 (逻辑不变)
    # ----------------------------------------------------------------------
    pg_pool = await use_postgresql.get_db_pool()
    all_column_details = await use_postgresql.get_column_details_from_db(final_table_list, pg_pool)

    db_client = await use_mysql.get_db()
    schema_create_statements = await search_desc_by_table_names(final_table_list, db_client)
    logger.info(f"【schema_create_statements】:  {schema_create_statements}")

    # ----------------------------------------------------------------------
    # 步骤 3: 遍历表并推断数据质量属性 (核心修改)
    # ----------------------------------------------------------------------
    column_relationships = []
    for table_name, details in all_column_details.items():
        if not details:
            logger.warning(f"在数据库中未找到表 {table_name} 的字段信息，跳过属性分析。")
            continue

        schema_context_lines = ["字段名 | 字段中文名 (注释) | 字段类型", "---|---|---"]
        for col in details:
            schema_context_lines.append(f"{col['字段']} | {col['字段中文名']} | {col['字段类型']}")
        schema_context_str = "\n".join(schema_context_lines)

        # --- 核心修改：更新 relation_prompt 中的输出格式指令 ---
        relation_prompt = [
            {"role": "system", "content": f"""
            你是一名顶级的数字化数据治理专家。你的任务是根据提供的表结构信息，为表中的每一个字段评估其最核心的数据质量属性。

            你必须从以下五个属性中选择一个，且只能选择一个最合适的：
            1.  **完整性 (Completeness)**: 主要评估该字段是否允许为空。对于主键、不可或缺的标识等必须存在的字段，此属性至关重要。
            2.  **规范性 (Normalization)**: 主要评估该字段的数据格式是否需要遵循特定标准或编码。适用于ID类、代码类、标志位、状态码、类型码等格式固定的字段。
            3.  **一致性 (Consistency)**: 主要评估该字段是否需要与其他字段或表的数据保持一致。常用于外键、关联ID、或在不同系统中重复出现但应保持一致的业务编码。
            4.  **及时性 (Timeliness)**: 主要评估该字段数据是否与特定时间点或时间范围强相关。适用于所有与时间、日期、时间戳相关的字段，如创建时间、更新日期、业务发生时间等。
            5.  **准确性 (Accuracy)**: 主要评估该字段的值是否真实准确地反映了客观事实。适用于姓名、地址、金额、数量、名称、描述性文本等需要与现实世界校验的字段。

            你的分析应该基于字段的名称、中文注释和数据类型。

            严格按照以下Python列表格式返回结果，列表中每个元素都是一个字符串:
            ["{table_name}的<字段名>是<你选择的属性>", ...]

            这是需要你分析的表结构信息：
            表名: {table_name}
            字段详细信息 (Markdown格式):
            {schema_context_str}
            """},
            {"role": "user",
             "content": f"请为表 {table_name} 的所有字段评估其最核心的数据质量属性，并从[完整性, 规范性, 一致性, 及时性, 准确性]中选择一个。"}
        ]

        relations_str = await use_opanai.generation_rule(relation_prompt)
        logger.info(f"【LLM for table {table_name} relations】: {relations_str}")

        try:
            relations_list = json.loads(relations_str)
            if isinstance(relations_list, list):
                column_relationships.extend(relations_list)
        except (json.JSONDecodeError, TypeError):
            logger.warning(f"无法解析表 {table_name} 的字段关系: {relations_str}")

    logger.info(f"【column_relationships】:  {column_relationships}")

    # ----------------------------------------------------------------------
    # 步骤 4: 生成最终SQL (逻辑不变)
    # ----------------------------------------------------------------------
    similar_case = use_pgvector.search_similar_case(pgvector_conn, query_emb, limit=3)
    logger.info(f"【similar_case】:  {similar_case}")

    prompt = [
        {"role": "system", "content": f"""
        你是精通postgresql的专家...
        库表Schema (CREATE TABLE 语句): 
        {schema_create_statements}

        已知的数据质量属性 (数据治理分析): 
        {column_relationships if column_relationships else "无"}

        可供参考的案例: 
        {similar_case}
      """},
        {"role": "user", "content": query}
    ]

    sql_ans = await use_opanai.generation_rule(prompt)

    return {
        "sql": sql_ans,
        "column_relationships": column_relationships
    }