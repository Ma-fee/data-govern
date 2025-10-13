from dataclasses import dataclass

from fastapi import UploadFile

from util import use_pgvector, use_opanai
import json

from util.upload_util import UploadUtil, UPLOAD_PATH


# ----------------------------------------------------------------------
# 生成规则
# ----------------------------------------------------------------------

@dataclass
class CandidateRuleName:
    table_name: str = ''
    field_name_eng: str = ''
    field_name_zh: str = ''
    candidate_rule_name: str = ''

async def rag_generate_rule(query_table: str, query_field: str = '', desc: str=''):
    if not query_table:
        return "请输入查询表query_table"
    if query_field and not desc:
        return "有输入desc时，请必须明确表字段query_field"


    # ----------------------------------------------------------------------
    # 步骤 1: 查询表结构
    # ----------------------------------------------------------------------
    # 连接pgvector数据库
    pgvector_conn = use_pgvector.connect_to_db()
    records = []
    if query_field:
        # 搜索数据库表（精准匹配），得到该表的表结构，每一行代表一个字段
        records = use_pgvector.search_table_field_info(pgvector_conn, query_table=query_table, query_field=query_field)
    else:
        records = use_pgvector.search_table_info(pgvector_conn, query_table=query_table)

    # ----------------------------------------------------------------------
    # 步骤 2: 生成候选规则名称列表
    # ----------------------------------------------------------------------
    # 生成候选规则 candidate_rule_name_list
    rule_type = ["完整性:主要评估该字段是否允许为空。对于主键、不可或缺的标识等必须存在的字段，此属性至关重要。",
                 "准确性:主要评估该字段的值是否真实准确地反映了客观事实。适用于姓名、地址、金额、数量、名称、描述性文本等需要与现实世界校验的字段。",
                 "规范性:主要评估该字段的数据格式是否需要遵循特定标准或编码。适用于ID类、代码类、标志位、状态码、类型码等格式固定的字段。",
                 "及时性:主要评估该字段数据是否与特定时间点或时间范围强相关。适用于所有与时间、日期、时间戳相关的字段，如创建时间、更新日期、业务发生时间等。",
                 "一致性:主要评估该字段是否需要与其他字段或表的数据保持一致。常用于外键、关联ID、或在不同系统中重复出现但应保持一致的业务编码。"]
    candidate_rule_name_list = []
    for record in records:
        table_name_eng = record.get("table_name_eng", "")
        field_name_eng = record.get("field_name_eng", "")
        field_name_zh = record.get("field_name_zh", "")
        for type in rule_type:
            prompt = [
                {"role": "system", "content": f"""
                        你是一个数据治理专家，你需要根据用户输入的字段描述，判断该表字段是否需要设置{type.split(':')[0]}要求.
                        你只需要回答yes或no
                        
                        {type.split(':')[0]}的含义是：{type.split(':')[1]}
                      """},
                {"role": "user", "content": f"字段名称{field_name_eng}，字段描述{field_name_zh}"}
            ]
            ans = await use_opanai.ask_llm(prompt)
            if "yes" in ans:
                candidate_rule_name = CandidateRuleName(table_name=table_name_eng, field_name_eng=field_name_eng,
                                  field_name_zh=field_name_zh, candidate_rule_name=f"{table_name_eng}表的{field_name_eng}的{type.split(':')[0]}")
                candidate_rule_name_list.append(candidate_rule_name)

    # 遍历候选列表
    rule_list = []
    for candidate_rule_name in candidate_rule_name_list:
        # ----------------------------------------------------------------------
        # 步骤 3: 知识库案例检索
        # ----------------------------------------------------------------------
        candidate_rule_name_vector = await use_opanai.generation_vector(candidate_rule_name.candidate_rule_name)
        cases = use_pgvector.search_similar_case(pgvector_conn, candidate_rule_name_vector)
        cases.extend(
            use_pgvector.search_case(pgvector_conn, candidate_rule_name.table_name, candidate_rule_name.field_name_eng))
        # ----------------------------------------------------------------------
        # 步骤 4: 跨表er关系检索，为了快速项目，跨表er关系直接写到了表结构的字段中文名中了
        # ----------------------------------------------------------------------
        er_infos = use_pgvector.search_er_info(pgvector_conn, candidate_rule_name.table_name, candidate_rule_name.field_name_eng)
        er_str = ''
        for er in er_infos:
            if candidate_rule_name.table_name == er.get("table_name_eng"):
                er_str += candidate_rule_name.table_name + '.' + candidate_rule_name.field_name_eng + "->" + er.get("sub_table_name_eng") +  '.' + er.get("sub_field_name_eng")
            elif candidate_rule_name.table_name == er.get("sub_table_name_eng"):
                er_str += candidate_rule_name.table_name + '.' + candidate_rule_name.field_name_eng + "->" + er.get("table_name_eng") +  '.' + er.get("field_name_eng")
            er_str = er_str.rstrip(", ")


        # ----------------------------------------------------------------------
        # 步骤 5: 组合成prompt（案例、表结构、er），发给大模型生成sql
        # ----------------------------------------------------------------------
        prompt = [
            {"role": "system", "content": f"""
                    你是一名顶级的数字化数据治理专家。你的任务是根据提供的表结构信息，为表中的每一个字段评估其最核心的数据质量属性。

                    你需要根据案例、表结构、表结构生成满足用户问题的sql，且只需要回复对应sql。
                

                    这是需要你分析的表和字段信息：
                    表名: {candidate_rule_name.table_name}
                    字段名: {candidate_rule_name.field_name_eng}
                    字段描述: {candidate_rule_name.field_name_zh}
                    
                    er关系:
                    {er_str}
                    
                    参考案例:
                    {json.dumps(cases)}
                    """},
            {"role": "user", "content": f"""
                    {candidate_rule_name.candidate_rule_name}
                    
                    {desc if desc != '' else '请给出对应的sql'}
                    """}
        ]
        sql = await use_opanai.ask_llm(prompt)

        # ----------------------------------------------------------------------
        # 步骤 6: 组合成prompt，发给大模型根据规则sql输出简单描述
        # ----------------------------------------------------------------------
        prompt = [
            {"role": "system", "content": f"""
                            你是一名顶级的数字化数据治理专家。你的任务是根据提供的表结构信息，为表中的每一个字段评估其最核心的数据质量属性。
                            """},
            {"role": "user","content": f"""
                            你需要根据质量规则sql，用简洁的文字生成描述。
                            
                            规则SQL：
                            {sql}
                            """}
        ]
        des = await use_opanai.ask_llm(prompt)

        # ----------------------------------------------------------------------
        # 步骤 7: 整理规则名称和sql
        # ----------------------------------------------------------------------
        rule = {
            "rule_name": candidate_rule_name.candidate_rule_name,
            "sql": sql,
            "des": des
        }
        rule_list.append(rule)

    # 关闭数据库连接
    pgvector_conn.close()
    # ----------------------------------------------------------------------
    # 步骤 7: 输出所有规则
    # ----------------------------------------------------------------------
    return rule_list


# ----------------------------------------------------------------------
# 查找表关系
# ----------------------------------------------------------------------

import os
from PyPDF2 import PdfReader
from docx import Document
import markdown

async def read_document(file_path):
    ext = os.path.splitext(file_path)[1].lower()
    text = ""
    try:
        if ext == ".pdf":
            reader = PdfReader(file_path)
            for page in reader.pages:
                text += page.extract_text() or ""
        elif ext == ".docx":
            doc = Document(file_path)
            text = "\n".join([para.text for para in doc.paragraphs])
        elif ext == ".txt":
            with open(file_path, "r", encoding="utf-8") as f:
                text = f.read()
        elif ext == ".md":
            with open(file_path, "r", encoding="utf-8") as f:
                md_text = f.read()
                text = markdown.markdown(md_text)  # 可选：转 HTML，或直接用原文
                # 通常直接用 md_text 即可
                text = md_text
        else:
            raise ValueError(f"Unsupported file format: {ext}")
    except Exception as e:
        raise RuntimeError(f"Error reading {file_path}: {e}")
    return text


import tiktoken

async def chunk_text(text, max_tokens=2000, model="gpt-3.5-turbo"):
    """将文本切分为不超过 max_tokens 的块"""
    tokenizer = tiktoken.encoding_for_model(model)
    tokens = tokenizer.encode(text)
    chunks = []
    for i in range(0, len(tokens), max_tokens):
        chunk_tokens = tokens[i:i + max_tokens]
        chunk_text = tokenizer.decode(chunk_tokens)
        chunks.append(chunk_text)
    return chunks


async def summarize_document(file_path):
    text = await read_document(file_path)
    chunks = await chunk_text(text, max_tokens=2000)  # 留出空间给输出

    summaries = []
    for i, chunk in enumerate(chunks):
        print(f"Summarizing chunk {i + 1}/{len(chunks)}...")
        prompt = f"请用中文简要总结以下文档内容：\n\n{chunk}"
        summary = use_opanai.ask_llm(prompt, max_tokens=500)
        summaries.append(summary)

    # 最终汇总
    if len(summaries) == 1:
        return summaries[0]
    else:
        final_prompt = "以下是一份文档的多个部分摘要，请整合成一份完整、连贯的总体摘要：\n\n" + "\n\n".join(summaries)
        return use_opanai.ask_llm(final_prompt, max_tokens=1000)

async def find_table_relations(file: UploadFile):
    table_relations = "无发现关系"
    if not await UploadUtil.check_file_extension(file):
        raise Exception('文件类型不合法')
    else:
        file_name = file.filename
        await UploadUtil.upload_service(file)
        table_relations = await summarize_document(os.path.join(UPLOAD_PATH, file_name))

    return table_relations