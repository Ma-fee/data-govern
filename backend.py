# backend.py
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, APIRouter, UploadFile, File
from pydantic import BaseModel

from middlewares.handle import handle_middleware
from rag import rag_generate_rule, find_table_relations
from util import use_pgvector
from util.log_util import logger


@asynccontextmanager
async def lifespan(app : FastAPI):
    # 初始化表格
    conn = use_pgvector.connect_to_db()
    use_pgvector.init_database(conn)
    # 关闭连接
    conn.close()

    logger.info(f'开始启动')
    yield
    logger.info(f'关闭成功')

app = FastAPI(title="RAG SQL Generator API", description="调用RAG生成SQL语句的后端服务", lifespan=lifespan)

rule_router = APIRouter(prefix="/rule")

# 添加CORS中间件 - 允许所有来源（开发环境）
# app.add_middleware(
#     CORSMiddleware,
#     allow_origins=["*"],  # 在生产环境中应该指定具体的域名
#     allow_credentials=True,
#     allow_methods=["*"],
#     allow_headers=["*"],
# )

# 加载中间件
handle_middleware(app)


class QueryRequest(BaseModel):
    query_table: str
    query_field: str = ''

class QueryResponse(BaseModel):
    rule_list: list[dict[str, str]]

@rule_router.post("/generate_sql", response_model=QueryResponse)
async def generate_sql(request: QueryRequest):
    """
    接收用户问题并调用RAG生成SQL语句

    - **query**: 用户的自然语言问题
    - 返回生成的SQL语句
    """
    try:
        # 调用rag_generate_rule方法生成SQL
        result = await rag_generate_rule(request.query_table, request.query_field)
        return QueryResponse(rule_list=result)
    except Exception as e:
        # print(e)
        # print(e.__context__)
        logger.info(e)
        logger.info(e.__context__)
        raise HTTPException(status_code=500, detail=f"生成SQL时出错: {str(e)}")

# @app.post("/findTableRelationsFromFile")
# async def find_table_relations_from_file(file: UploadFile = File(...)):
#     table_relations = await find_table_relations(file)
#     logger.info('table_relations')

@rule_router.get("/health")
async def health_check():
    """
    健康检查端点
    """
    return {"status": "healthy"}


# 注册带前缀的路由器
app.include_router(rule_router)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
