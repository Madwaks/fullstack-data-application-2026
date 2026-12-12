# 实施计划 — 已完成借用的物主评价

**功能规格**　[已确认的物主评价规格](fiche.md)

**状态**　已确认

## 1. 实施范围

MVP 覆盖物主结束借用（US-01）、借用者留下评价（US-02）和访客查看物主信誉（US-03）。修改评价、给借用者评分、内容审核和评论列表均在本版范围外。

以下应用路径和命令以仓库的 `seances/seance-4-webapp/tp/` 为基准。按根目录 `AGENTS.md` 准备本地环境后，运行 `docker compose up -d --build`。每步完成后运行该步验证及后端全量回归 `docker compose run --rm backend pytest`。

## 2. 已定决策

- 物主确认实际归还后，才能把自己的活动预约从 `active` 改为 `terminee`。独立的结束入口保留现有 PATCH 仅用于取消的契约。
- 每次已完成的预约只允许该借用者评价一次。评分为 1 至 5 的整数，文字可选，提交后锁定。身份来自 `CurrentUser`，服务层判断权限和状态，数据库保证唯一性。
- 访客打开详情页时，按物主汇总所有物品的每条评价。每条评价权重相同。公开信息限于均分和条数，网站文案使用英文。

## 3. 实施步骤

### 步骤 1 — 物主结束借用

**文件**　`backend/app/services/reservation.py`、`backend/app/routers/reservations.py`、`backend/tests/test_reservations.py`。

新增 `POST /reservations/{reservation_id}/complete`。复用 `ReservationRepository.get(lock=True)` 锁定预约，通过物品核对物主身份。只有物主可结束活动预约。更新后刷新并返回 200 和现有 `ReservationRead`。与取消操作共用行锁，确保两个操作只有一个成功。

覆盖 AC-01.1 至 AC-01.5。用 Alice、Bob、Charlie 分别模拟物主、借用者和第三人。检查缺少登录 401、非物主 403、预约缺失 404、已取消或已结束 409。重新查询确认状态，保留 PATCH 提交 `terminee` 返回 422 的回归测试。

```bash
docker compose run --rm backend pytest tests/test_reservations.py tests/test_auth.py
```

### 步骤 2 — 建立评价表和数据约束

**文件**　新增 `backend/app/models/avis.py`、`backend/alembic/versions/<新修订号>_create_avis.py`、`backend/tests/test_avis_constraints.py`，在 `backend/app/models/__init__.py` 注册模型。

在 `08f63883bba8` 之后新增迁移。创建 `avis` 表，含主键 `id`、非空整数 `reservation_id`、非空整数 `note`、可空文本 `commentaire`。使用具名外键指向 `reservations.id`，沿用预约的级联删除，增加具名 `UNIQUE (reservation_id)` 和 `CHECK (note BETWEEN 1 AND 5)`。写出第 5 节的回滚操作。

支撑 AC-02.1、AC-02.5、AC-02.6、AC-02.7。直接插入数据验证边界 1 和 5、空评论、重复预约、孤立外键及越界评分。每次预期失败用独立事务或保存点，检查实际违反的约束。另执行第 5 节的迁移往返验证。

```bash
docker compose run --rm backend pytest tests/test_avis_constraints.py
```

### 步骤 3 — 实现评价业务规则

**文件**　新增 `backend/app/repositories/avis.py`、`backend/app/services/avis.py`、`backend/tests/test_avis_service.py`。

服务锁定预约，检查存在性、借用者身份、已结束状态和重复提交。仓储插入并刷新，识别预约唯一约束冲突，沿用现有事务边界回滚并返回业务冲突。仅提供创建操作。

支撑 AC-02.1、AC-02.3 至 AC-02.5、AC-02.7 和 AC-02.8。验证拒绝时原记录完整。用独立测试库中已提交的预约和两个独立会话同时提交，断言一次成功、一次冲突、只保留一条，测试后清理数据。

```bash
docker compose run --rm backend pytest tests/test_avis_service.py
```

### 步骤 4 — 开放评价接口并提供已评价标记

**文件**　新增 `backend/app/schemas/avis.py`、`backend/tests/test_avis.py`，扩展 `backend/app/schemas/reservation.py`、`backend/app/repositories/reservation.py`、`backend/app/routers/reservations.py`、`backend/tests/test_reservations.py`。

新增 `POST /reservations/{reservation_id}/avis`。Pydantic 严格校验整数评分、可选文字并拒绝额外字段。调用步骤 3 的服务，成功返回 201。为受保护的预约列表增加专用响应模型，使用 SQL EXISTS 一次查询每条预约的 `has_review`，保留原有访问过滤及分页。更新列表响应断言，验证评价前后标记变化。

覆盖 AC-02.1 至 AC-02.8。用步骤 1 准备结束状态，验证未登录 401、他人提交 403、预约缺失 404、状态或重复冲突 409、输入无效 422。传入 0、6、小数、布尔值和伪造身份字段均应失败。检查两次提交后只有首条记录，尝试 PUT 或 PATCH 后原文和评分仍一致。

```bash
docker compose run --rm backend pytest tests/test_avis.py tests/test_reservations.py
```

### 步骤 5 — 在物品详情读取物主信誉

**文件**　`backend/app/repositories/avis.py`、`backend/app/services/item.py`、`backend/app/schemas/item.py`、`backend/app/routers/items.py`、`backend/tests/test_items.py`。

为公开的 `GET /items/{item_id}` 定义详情响应，在原字段上增加 `rating_average` 和 `review_count`。复用物品查询取得物主 ID，通过评价、预约、物品联表一次计算 AVG 和 COUNT。无评价返回 null 和 0。保持创建、列表与更新响应契约。调整现有创建后重读的全量相等断言，逐一验证原字段及新字段的默认值。

覆盖 AC-03.1 至 AC-03.3。用同一物主两件物品、另一物主和匿名请求验证统计范围。加入数量不同的多组评分，检查按评价加权。写入新评价后重读另一件物品验证实时结果。

```bash
docker compose run --rm backend pytest tests/test_items.py tests/test_avis.py
```

### 步骤 6 — 接通英文详情页

**文件**　`frontend/app/api_client.py`、`frontend/app/routers/items.py`、`frontend/app/routers/reservations.py`、`frontend/app/templates/items/detail.html`、`frontend/app/templates/base.html`、`frontend/app/main.py`、`frontend/tests/test_auth.py`，新增 `frontend/tests/test_avis.py`。

- 详情页公开展示物主均分（保留一位小数）和条数，区分 review 与 reviews。无评价时显示 “No reviews yet”。使用现有 `me` 和当前用户可见的预约确定按钮。物主在活动预约旁看到 “Complete loan”，借用者在已结束且尚未评价的预约旁看到 “Leave a review”。保留取消功能。
- 通过前端 POST 表单调用后端，转发当前请求的令牌。评分控件只提供 1 至 5，转发为 JSON 整数。成功后以 303 返回详情页。重复提交显示 “You have already reviewed this loan.”，保留第一次评价。401 沿用登录跳转，对权限、资源、状态和校验错误提供英文反馈。
- 将涉及的详情页、公共导航、状态和提示文案切换为英文，同步已有导航测试。用 TestClient 和模拟 API 覆盖角色可见性、令牌转发、成功跳转、重复评价及匿名访问，对照第 4 节全部标准补充界面断言。

```bash
docker compose run --rm frontend python -m unittest discover -s tests -v
docker compose run --rm backend pytest
```

## 4. 验收标准与测试的对应关系

下表为计划编写的后端验收测试及对应步骤。步骤 6 另行验证页面行为。

| 验收标准 | 测试 | 步骤 |
|---|---|---|
| AC-01.1 | `test_ac_01_1_owner_completes_active_loan` | 1 |
| AC-01.2 | `test_ac_01_2_anonymous_completion_401` | 1 |
| AC-01.3 | `test_ac_01_3_non_owner_completion_403` | 1 |
| AC-01.4 | `test_ac_01_4_inactive_completion_409` | 1 |
| AC-01.5 | `test_ac_01_5_missing_reservation_404` | 1 |
| AC-02.1 | `test_ac_02_1_create_review_201` | 4 |
| AC-02.2 | `test_ac_02_2_anonymous_review_401` | 4 |
| AC-02.3 | `test_ac_02_3_non_borrower_review_403` | 4 |
| AC-02.4 | `test_ac_02_4_unfinished_review_409` | 4 |
| AC-02.5 | `test_ac_02_5_duplicate_review_409` | 4 |
| AC-02.6 | `test_ac_02_6_invalid_rating_422` | 4 |
| AC-02.7 | `test_ac_02_7_missing_reservation_404` | 4 |
| AC-02.8 | `test_ac_02_8_review_is_immutable` | 4 |
| AC-03.1 | `test_ac_03_1_public_lender_rating` | 5 |
| AC-03.2 | `test_ac_03_2_lender_without_reviews` | 5 |
| AC-03.3 | `test_ac_03_3_new_review_refreshes_rating` | 5 |

## 5. 迁移与回滚

`upgrade()` 只创建评价表及其约束，`downgrade()` 执行 `op.drop_table("avis")`。保留原有用户、物品和预约。pytest 通过 ORM 建表，需另外演练真实迁移。

在独立的本地演练库中准备历史预约，将该库连接地址设为当前终端的 `AVIS_DRILL_URL`。使用后端容器可访问的地址。以下命令覆盖数据库连接及自动升级入口，先确认演练库位于初始版本，再逐步检查升级、降级和重新升级结果。

```bash
avis_migrate() {
  docker compose run --rm --entrypoint alembic -e DATABASE_URL="${AVIS_DRILL_URL:?请配置独立演练库}" backend "$@"
}
avis_migrate current
avis_migrate upgrade head
avis_migrate downgrade 08f63883bba8
avis_migrate upgrade head
avis_migrate check
```

每次迁移后比对预约 ID 和状态，确认升级后约束齐全、降级后仅移除评价表。交付后若需撤回，先停止评价写入并备份评价数据。优先回退应用并保留新增表。确需降级时使用含新迁移的版本执行回滚，删除表会丢失其中的评价，恢复时需重新升级并导入备份。

## 6. 手动验收

1. 打开 `http://localhost:8080/items`。准备同一物主的相机和帐篷、另一位尚无评价的物主及其物品。准备借用者账号。
2. 借用者预约相机。确认其看不到结束按钮，借用结束前也不能评价。切换到物主，点击 “Complete loan”，检查状态为 “Completed”，结束按钮消失。
3. 借用者在两个标签页打开同一评价表单。先提交 4 分和文字，再从另一页重复提交。确认出现英文重复提示，刷新后表单消失，仍只有首次评价。
4. 再完成一次相机借用，提交 5 分并留空评论。退出登录，打开帐篷详情页，核对 “Lender rating: 4.5/5 · 2 reviews”。另一位物主的页面应显示 “No reviews yet”。
5. 给第三次已完成借用评 3 分，重新打开帐篷页面，核对 “Lender rating: 4.0/5 · 3 reviews”。
