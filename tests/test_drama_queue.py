"""测试 drama queue API"""
from database import get_drama_task_manager

manager = get_drama_task_manager()
tasks = manager.get_all_tasks()
print(f'All tasks from db_manager: {len(tasks)}')
for task in tasks:
    print(f"  ID: {task['id']}, Name: {task['name']}, Status: {task['status']}")
    print(f"    drama_id: {task.get('drama_id')}")
    print(f"    created_at: {task.get('created_at')}")
    print(f"    links: {task.get('links')}")
    print(f"    materials: {task.get('materials')}")
