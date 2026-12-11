# GearShare

## 技术栈与目录结构

GearShare 应用位于 `seances/seance-4-webapp/tp/`。
以下路径和命令均以该目录为基准。

- `backend/` 提供 FastAPI 接口，使用 Pydantic、SQLAlchemy 和 PostgreSQL。
- `backend/app/routers/` 定义 HTTP 路由并调用服务层。
- `backend/app/services/` 实现业务逻辑并检查资源归属。
- `backend/app/repositories/` 负责数据访问和 SQLAlchemy 查询。
- `backend/app/models/` 存放 ORM 模型，`backend/app/schemas/` 定义 API 契约。
- `backend/alembic/versions/` 存放 Alembic 迁移，`backend/tests/` 存放 API 的 pytest 测试。
- `frontend/` 是独立的 FastAPI 应用，Jinja2 模板位于 `app/templates/`，路由位于
  `app/routers/`，通过 `app/api_client.py` 调用后端 API。
- `docker-compose.yml` 编排 PostgreSQL、后端和前端服务。

## 常用命令

首次启动前，将 `.env.example` 复制为 `.env`，填写本地配置，并设置该环境专用的 JWT 密钥。

```bash
docker compose up -d --build
docker compose run --rm backend pytest
docker compose run --rm frontend pytest
docker compose run --rm backend alembic revision --autogenerate -m "description"
docker compose run --rm backend alembic upgrade head
```

前端地址为 `localhost:8080`，API 文档地址为 `localhost:8000/docs`。
后端启动时也会自动应用迁移。应用迁移前，审查生成的迁移文件并验证 `downgrade()`。

## 开发约定

- GearShare 借物网站使用英文。页面、表单、按钮和面向用户的反馈均使用英文。
- 通过 Pydantic 模型校验输入格式。在服务层实现业务规则，在 API 层将业务异常映射为 HTTP 响应。
- 读取或更新成功且有响应体时使用 `200`，创建成功使用 `201`，删除成功且无响应体时使用 `204`。
  缺少有效认证时使用 `401`，已认证用户无权执行操作时使用 `403`，资源不存在时使用 `404`，
  业务冲突时使用 `409`，输入无效时使用 `422`。
- 每条验收标准都要有一个按 `test_ac_<story>_<critère>_...` 命名的测试，包括预期被拒绝的情况。

## 禁止事项

- 禁止在代码中硬编码密钥或将密钥纳入版本控制。将密钥保存在本地环境中。
- 禁止修改已应用的迁移。需要修正时，创建新的迁移。
- 禁止从请求体读取当前操作者的身份。受保护的操作必须使用从已验证的 JWT 中获取的当前用户。
