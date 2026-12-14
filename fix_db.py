# fix_db.py
import os, sys
from app import create_app, db
from sqlalchemy import text

app = create_app()
with app.app_context():
    # --- 1. 检查并添加 project_code 列 ---
    try:
        db.session.execute(text('ALTER TABLE project ADD COLUMN project_code VARCHAR(50)'))
        print("✅ 'project_code' 列添加成功。")
    except Exception as e:
        if "duplicate column name" in str(e):
            print("ℹ️ 'project_code' 列已存在，跳过添加。")
        else:
            print(f"⚠️ 添加列时出现其他问题: {e}")

    # --- 2. 为所有现有项目生成唯一编号 ---
    try:
        projects = db.session.execute(text('SELECT id FROM project ORDER BY id')).fetchall()
        for proj in projects:
            # 使用项目自身的 id 来生成编号，确保唯一性
            code = f"JjMaker{db.session.execute(text("SELECT DATE('now')")).scalar().replace('-', '')}{proj.id:04d}"
            db.session.execute(text(f"UPDATE project SET project_code = '{code}' WHERE id = {proj.id}"))
        db.session.commit()
        print("✅ 已为所有现有项目生成唯一编号。")
    except Exception as e:
        print(f"⚠️ 生成编号时出错: {e}")

    # --- 3. 添加唯一约束和非空约束 (如果尚未添加)---
    try:
        # 为非空列设置默认值，防止已经存在却可能为空的数据阻塞操作
        db.session.execute(text("UPDATE project SET project_code = 'missing' WHERE project_code IS NULL"))
        db.session.execute(text("CREATE UNIQUE INDEX IF NOT EXISTS ix_project_project_code ON project (project_code)"))
        db.session.commit()
        print("✅ 唯一约束和索引创建/检查完成。")
    except Exception as e:
        print(f"⚠️ 添加约束时出错（如果列已存在约束可忽略）: {e}")