# GearShare 审阅与修正记录（`feature/avis`）

**审阅分支**：`feature/avis`（对比 `main...HEAD`）  
**参考文档**：`AGENTS.md`、`docs/features/avis/fiche.md`、`docs/features/avis/plan.md`、`.codex/agents/relecteur.toml`、`PRESENTATION.md`  
**更新日期**：2026-12-19

---

## 1. 审阅背景与轮次

本记录汇总了在 GearShare「已完成借用的物主评价（`avis`）」功能开发后进行的独立审查、复审与验收过程中发现的问题、修正方案及验证结果：

1. **第一轮审查（TP6 步骤 6，提交 `4034aa6`）**：对照规格、计划与审查清单逐层核查 API 输入校验、前端错误映射以及前后端测试断言有效性。
2. **第二轮复审与验收（TP6 步骤 7，提交 `289a325` 及本次 PostgreSQL 17 升级）**：复核 `git diff main...HEAD` 变更范围、核对 16 项 `test_ac_*` 验收测试追踪表、在独立演练库执行 Alembic 升级/降级往返演练、在真实 Chrome 浏览器完成端到端 5 步验收，并对照 `PRESENTATION.md` 共同技术栈对齐数据库大版本。

---

## 2. 审阅发现的问题与修正方案

| 编号 | 类别 | 涉及文件 | 发现的问题 | 修正方案与状态 |
|---|---|---|---|---|
| R-01 | API 输入校验 / 数据库健壮性 | `seances/seance-4-webapp/tp/backend/app/schemas/avis.py` | `AvisCreate.commentaire` 未拦截空字节 `\x00`（`U+0000`），而 PostgreSQL `TEXT` 列不允许存储该字符，提交含 `\x00` 的评论会绕过 Schema 校验并在数据库层抛出未预期错误。 | **已修正（`4034aa6`）**：在 `AvisCreate.commentaire` 上增加 `Field(default=None, pattern=r"^[^\x00]*$")`，由 Pydantic 直接返回 `422`；新增 `test_invalid_comment_rejected_before_insert` 验证 `\x00` 被拒绝且不写入数据库，同时确认多行与 Unicode 文本（`"Très bien\n谢谢"`）可正常返回 `201`。 |
| R-02 | 前端错误反馈与测试断言强度 | `seances/seance-4-webapp/tp/frontend/app/api_client.py`<br>`seances/seance-4-webapp/tp/frontend/app/routers/reservations.py`<br>`seances/seance-4-webapp/tp/frontend/tests/test_avis.py`<br>`seances/seance-4-webapp/tp/backend/tests/test_avis.py` | ① 前端处理 `422` 响应时未精细区分评分字段 `note` 与评论字段 `commentaire` 的校验错误；<br>② 前端测试原先直接硬编码 POST 路径与参数，未验证模板真实渲染出的表单结构；<br>③ 后端需明确验证多条已完成预约各自的 `has_review` 标记互不串扰。 | **已修正（`4034aa6`）**：<br>① 在 `ApiError.messages()` 中按字段与错误类型精准映射英文提示：`note` → `"Select a whole number from 1 to 5."`，`commentaire`（`string_pattern_mismatch`）→ `"Remove the null character from your comment."`；<br>② 在 `frontend/tests/test_avis.py` 引入 `HTMLParser`（`LoanForms`）解析真实渲染的 `<form>`、`<select>`、`<textarea>`、`<option>` 并补充 `test_bad_comment_does_not_report_a_rating_error`；<br>③ 在 `backend/tests/test_avis.py` 补充 `test_review_flag_is_specific_to_each_loan`。 |
| R-03 | 变更范围控制（Scope） | `.vscode/settings.json`<br>`.gitignore` | 审查 `git diff main...HEAD --stat` 时发现提交 `9e5a5d0` 将本地 VS Code 配置 `.vscode/settings.json`（`"python.terminal.useEnvFile": true`）纳入了版本控制，不属于 `plan.md` 和 TP6 交付物范围。 | **已修正（`289a325`）**：在根目录 `.gitignore` 添加 `.vscode/`，执行 `git rm --cached -r .vscode` 将其移出 Git 追踪（保留本地工作区文件），`main...HEAD` 差异中已完全清除计划外 IDE 配置。 |
| R-04 | 共同技术栈一致性 | `seances/seance-4-webapp/tp/docker-compose.yml` | 对照 `PRESENTATION.md` 第 4 节共同技术栈表格（要求 **PostgreSQL 17**），`docker-compose.yml` 中 `db` 服务仍使用 `image: postgres:16`。 | **已修正（本次更新）**：将 `db` 服务切换为 `image: postgres:17`，执行 `docker compose down -v` 清理与 PostgreSQL 17 不兼容的 16 版本旧数据卷后重建启动（实测版本 `PostgreSQL 17.12`），并在新版本上重新跑通迁移校验与前后端全量测试。 |

---

## 3. 审查中核实但合理保留的连带修改

以下文件虽未逐一出现在 `docs/features/avis/plan.md` 各步骤的“文件”标题行中，但经复审确认为满足规格或 `AGENTS.md` 约定的必要连带改动，予以保留并在 PR 描述中说明：

- `seances/seance-4-webapp/tp/backend/tests/test_auth.py`：`GET /reservations` 新增 `has_review` 字段后，同步更新既有授权矩阵测试的响应断言（对应计划步骤 4“更新列表响应断言”）。
- `seances/seance-4-webapp/tp/frontend/app/routers/auth.py` 及共享模板（`connexion.html`、`inscription.html`、`erreur.html`、`form.html`、`list.html`）：将全站用户可见的认证、列表、表单与错误文案统一切换为英文，满足 `AGENTS.md`「GearShare 借物网站页面、表单、按钮和面向用户的反馈均使用英文」的约定。
- `.gitignore`：新增 `!/AGENTS.md`（允许跟踪根目录 `AGENTS.md`）以及 `.vscode/`（防止本地编辑器配置被再次误提交）。

---

## 4. 审查清单最终核验结果

| 检查维度 | 结论 | 核验要点 |
|---|---|---|
| API 与输入校验 | OK | `AvisCreate` 使用 `extra="forbid"`、`Field(strict=True, ge=1, le=5)` 与 `pattern=r"^[^\x00]*$"`；路由层无手写参数 `if` 校验，状态码（`200`/`201`/`401`/`403`/`404`/`409`/`422`）符合计划。 |
| 数据库与约束 | OK | `avis` 表定义具名外键 `fk_avis_reservation`（`ON DELETE CASCADE`）、唯一约束 `uq_avis_reservation` 与评分范围检查 `ck_avis_note`，并在 `test_avis_constraints.py` 中逐一验证约束名触发。 |
| 分层架构与迁移 | OK | 业务规则位于 `ReservationService`、`AvisService`、`ItemService`；并发路径采用 `FOR UPDATE` 行锁与 `ON CONFLICT ON CONSTRAINT uq_avis_reservation DO NOTHING`；未修改历史迁移 `08f63883bba8`，新迁移 `41ec7fbba9d2_create_avis.py` 可逆且不破坏既有数据。 |
| 安全与权限 | OK | 所有写操作路由受 `CurrentUser`（已验证 JWT）保护，禁止从请求体读取身份；非物主结束借用、非借用者评价均返回 `403`；仓库未提交任何密钥（`.env` 未被追踪）。 |
| 测试覆盖与强度 | OK | 16 条验收标准（`AC-01.1`～`AC-03.3`）全部对应 `test_ac_*` 测试，且同时断言响应状态与数据库持久化状态，另含双线程并发重复评价测试（`test_avis_service.py`）。 |
| 界面语言 | OK | 前端导航、详情页、借用状态、按钮、成功与错误提示均为英文；单复数 `1 review` / `N reviews` 与无评价 `No reviews yet` 与规格一致。 |
| 技术栈与运行环境 | OK | 三容器架构（PostgreSQL 17.12 + FastAPI 后端 + 独立 FastAPI/Jinja2 前端）通过 `docker compose up -d --build` 一键健康启动。 |

---

## 5. 实际执行的验收与测试证据

1. **验收测试追踪表核对**
   - 命令：`grep -rn "test_ac_" backend/tests`（基准目录 `seances/seance-4-webapp/tp/`）
   - 结果：共命中 16 项验收测试，覆盖 `AC-01.1`～`AC-01.5`、`AC-02.1`～`AC-02.8`、`AC-03.1`～`AC-03.3`，与 `docs/features/avis/plan.md` 第 4 节逐行一致。
2. **数据库版本与迁移校验（PostgreSQL 17）**
   - `docker compose exec -T db postgres --version`：`postgres (PostgreSQL) 17.12 (Debian 17.12-1.pgdg13+1)`。
   - `docker compose run --rm backend alembic check`：`No new upgrade operations detected.`。
   - 独立演练库往返迁移（`upgrade 08f63883bba8` → 插入 `active`/`annulee`/`terminee` 历史预约 → `upgrade head` → `downgrade 08f63883bba8` → `upgrade head` → `alembic check`）：全部通过，具名约束齐全且历史预约 ID 与状态无损。
3. **前后端自动化测试全量回归（PostgreSQL 17）**
   - `docker compose run --rm backend pytest`：**226 passed**（0 failed）。
   - `docker compose run --rm frontend python -m unittest discover -s tests -v`：**17 passed**（0 failed）。
4. **浏览器端到端手动验收（`http://localhost:8080/items`）**
   - 按 `docs/features/avis/plan.md` 第 6 节在 Chrome 完整跑通全部 5 步：全英文界面、角色按钮隔离（借用者不可见 `Complete loan`、物主不可见 `Leave a review`）、双标签页并发重复提交返回 `409` 并提示 `You have already reviewed this loan.`、空评论提交、匿名访客跨物品查看 `Lender rating: 4.5/5 · 2 reviews` / `No reviews yet`，以及第 3 条评价后实时更新为 `Lender rating: 4.0/5 · 3 reviews`。

---

## 6. 智能体协作复盘（Retour d'expérience）

- **单靠生成阶段容易遗漏边界细节**：智能体在初版实现中容易忽略底层数据库的特定限制（例如 PostgreSQL `TEXT` 列拒绝 `\x00`）以及前端校验错误提示按字段细分的体验问题。通过启用**无先前上下文的独立审查代理**并结合针对性回归测试，能够有效暴露这类隐蔽缺陷。
- **差异审查与技术栈核对不可省略**：全量 `git diff main...HEAD --stat` 检查直接拦截了误入提交的 `.vscode/settings.json`，而对照 `PRESENTATION.md` 核对发现 `docker-compose.yml` 仍停留在 `postgres:16`。将“独立审查 + 真实数据库迁移演练 + 真实浏览器操作”作为合并前门禁，可以确保最终交付既符合规格，又满足“一次启动成功”的工程质量要求。
