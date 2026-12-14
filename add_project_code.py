# add_project_code.py
# 该脚本用于自动为 project 表添加 project_code 列
from app import create_app, db
from sqlalchemy import text

app = create_app()
with app.app_context():
    try:
        # 尝试添加新列
        db.session.execute(text('ALTER TABLE project ADD COLUMN project_code VARCHAR(50)'))
        db.session.commit()
        print("✅ 项目修复成功！已为 project 表添加 project_code 列。")
    except Exception as e:
        # 如果列已存在，打印友好提示
        if "duplicate column name" in str(e):
            print("✅ 项目 column 已存在，无需修复。")
        else:
            print(f"❌ 修复过程中出现错误: {e}")

    try:
        # 为现有的所有项目生成唯一的 project_code
        projects = db.session.execute(text('SELECT id FROM project')).fetchall()
        for proj in projects:
            code = f"JjMaker{db.session.execute(text("SELECT DATE('now')")).scalar().replace('-', '')}{proj.id:04d}"
            db.session.execute(text(f"UPDATE project SET project_code = '{code}' WHERE id = {proj.id}"))
        db.session.commit()
        print("✅ 已为所有现有项目生成唯一编号。")
    except Exception as e:
        print(f"⚠️ 生成项目编号时出错（如无现有项目可忽略）: {e}")

    print("🎉 数据库修复完成。")