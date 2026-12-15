# 工作室业务管理系统

面向小型外包 / 设计工作室的业务管理系统，覆盖「客户 → 项目 → 工时 → 缺陷」全流程，内置基于角色与参与关系的权限控制。

## 演示

![界面演示](docs/demo.gif)

完整录屏（约 10 秒，1440×900）：[docs/demo.mp4](docs/demo.mp4)。画面依次为控制台、项目列表（状态徽标与进度条）、项目详情（含 Bug 跟踪）、工时记录（复核状态）。

## 功能

- **五类实体建模**：用户、客户、项目、工时、缺陷；客户与项目各自的参与人通过多对多关联表维护。
- **流程闭环**：项目立项申请 → 审批 → 执行 → 结项，配套缺陷登记与指派、工时填报与复核，状态流转在数据层校验，杜绝非法跳转。
- **权限控制**：超级管理员、技术一至三级、行政五类角色，叠加组长层级；审批、复核、缺陷指派各自校验操作人，按角色与参与关系判定可见 / 可编辑。
- **附件与留痕**：项目文档上传（pdf / png / jpg / doc / docx），关键节点记录操作人与时间。

## 技术栈

- Python 3、Flask、Flask-SQLAlchemy、Flask-Login、Flask-Migrate
- 模板：Jinja2（`templates/`），样式与静态资源在 `static/`
- 数据库：SQLite（`studio.db`，首次启动自动建表并初始化管理员）

## 目录结构

```
app.py            # create_app()：配置、扩展初始化、蓝图注册
main.py           # 主业务蓝图（首页、看板）
auth.py           # 登录 / 登出 / 初始管理员
models.py         # User / Customer / Project / TimeEntry / Bug + 参与人关联表
project.py        # 立项、审批、结项、缺陷、工时复核路由
customer.py       # 客户档案
time_tracking.py  # 工时填报与统计
admin_staff.py    # 行政侧功能
user_manager.py   # 用户与角色管理
extensions.py     # db / login_manager 实例
templates/        # Jinja2 模板
static/           # 样式、脚本、上传目录
```

## 快速开始

```bash
python -m venv venv
venv\Scripts\activate            # Windows
pip install flask flask-sqlalchemy flask-login flask-migrate
python app.py
```

默认地址 `http://127.0.0.1:5000`，首次启动会创建数据库与初始管理员账号，登录后按角色进入对应工作台。

## 说明

- `studio.db` 为本地运行数据，不纳入版本管理；删除后重启会重新初始化。
- `app.config['SECRET_KEY']` 为占位值，实际部署请改为环境变量注入。
