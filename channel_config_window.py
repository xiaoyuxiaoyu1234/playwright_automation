import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
import csv

# 配置文件路径
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, 'config', 'channels.json')


class ChannelConfigWindow:
    """渠道配置窗口"""

    def __init__(self, parent, on_close_callback=None):
        self.parent = parent
        self.on_close_callback = on_close_callback
        self.channels = []

        # 创建窗口
        self.window = tk.Toplevel(parent)
        self.window.title("渠道配置管理")
        self.window.geometry("800x600")
        # 移除窗口置顶，避免影响操作

        # 窗口关闭时的回调
        self.window.protocol("WM_DELETE_WINDOW", self.on_close)

        # 创建界面
        self.create_widgets()

        # 加载渠道配置
        self.load_channels()

    def create_widgets(self):
        """创建界面组件"""
        # ========== 顶部按钮区 ==========
        button_frame = ttk.Frame(self.window, padding="10")
        button_frame.pack(fill=tk.X)

        # 添加渠道按钮
        add_btn = ttk.Button(button_frame, text="➕ 添加渠道", command=self.add_channel)
        add_btn.pack(side=tk.LEFT, padx=5)

        # 删除渠道按钮
        delete_btn = ttk.Button(button_frame, text="🗑 删除渠道", command=self.delete_channel)
        delete_btn.pack(side=tk.LEFT, padx=5)

        # 分隔线
        ttk.Separator(button_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=10)

        # 导入配置按钮
        import_btn = ttk.Button(button_frame, text="📥 导入配置", command=self.import_config)
        import_btn.pack(side=tk.LEFT, padx=5)

        # 刷新按钮
        refresh_btn = ttk.Button(button_frame, text="🔄 刷新", command=self.refresh_channels)
        refresh_btn.pack(side=tk.LEFT, padx=5)

        # ========== 渠道列表区 ==========
        list_frame = ttk.LabelFrame(self.window, text="渠道列表", padding="10")
        list_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)

        # 创建Treeview
        columns = ('name', 'id', 'description')
        self.tree = ttk.Treeview(list_frame, columns=columns, show='headings', height=15)

        # 设置列
        self.tree.heading('name', text='渠道名称', anchor=tk.W)
        self.tree.heading('id', text='渠道ID', anchor=tk.W)
        self.tree.heading('description', text='描述', anchor=tk.W)

        self.tree.column('name', width=250)
        self.tree.column('id', width=200)
        self.tree.column('description', width=250)

        # 创建滚动条
        scrollbar = ttk.Scrollbar(list_frame, orient=tk.VERTICAL, command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)

        # 布局
        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        # ========== 底部状态栏 ==========
        self.status_bar = ttk.Label(self.window, text="就绪", relief=tk.SUNKEN, anchor=tk.W)
        self.status_bar.pack(fill=tk.X, side=tk.BOTTOM)

    def load_channels(self):
        """加载渠道配置"""
        try:
            with open(CONFIG_FILE, 'r', encoding='utf-8') as f:
                data = json.load(f)
                self.channels = data.get('channels', [])
                self.update_status(f"已加载 {len(self.channels)} 个渠道")
                self.refresh_list()
        except Exception as e:
            messagebox.showerror("错误", f"加载渠道配置失败: {str(e)}")
            self.channels = []

    def save_channels(self):
        """保存渠道配置"""
        try:
            # 确保config目录存在
            os.makedirs(os.path.dirname(CONFIG_FILE), exist_ok=True)

            # 保存到JSON文件
            with open(CONFIG_FILE, 'w', encoding='utf-8') as f:
                json.dump({'channels': self.channels}, f, ensure_ascii=False, indent=2)

            self.update_status(f"已保存 {len(self.channels)} 个渠道")
            return True
        except Exception as e:
            messagebox.showerror("错误", f"保存渠道配置失败: {str(e)}")
            return False

    def refresh_list(self):
        """刷新渠道列表"""
        # 清空列表
        for item in self.tree.get_children():
            self.tree.delete(item)

        # 添加渠道
        for idx, channel in enumerate(self.channels, 1):
            self.tree.insert('', tk.END, values=(
                channel.get('name', ''),
                channel.get('id', ''),
                channel.get('description', '')
            ))

    def refresh_channels(self):
        """刷新渠道列表"""
        self.load_channels()

    def add_channel(self):
        """添加渠道"""
        # 创建添加渠道对话框
        dialog = tk.Toplevel(self.window)
        dialog.title("添加渠道")
        dialog.geometry("400x250")
        dialog.attributes('-topmost', True)
        dialog.transient(self.window)  # 设置为主窗口的子窗口
        dialog.grab_set()  # 模态窗口

        # 居中显示
        dialog.update_idletasks()
        width = dialog.winfo_width()
        height = dialog.winfo_height()
        x = (dialog.winfo_screenwidth() // 2) - (width // 2)
        y = (dialog.winfo_screenheight() // 2) - (height // 2)
        dialog.geometry(f'{width}x{height}+{x}+{y}')

        # 表单
        form_frame = ttk.Frame(dialog, padding="20")
        form_frame.pack(fill=tk.BOTH, expand=True)

        # 渠道名称
        ttk.Label(form_frame, text="渠道名称:").grid(row=0, column=0, sticky=tk.W, pady=5)
        name_var = tk.StringVar()
        name_entry = ttk.Entry(form_frame, textvariable=name_var, width=30)
        name_entry.grid(row=0, column=1, pady=5)
        name_entry.focus()

        # 渠道ID
        ttk.Label(form_frame, text="渠道ID:").grid(row=1, column=0, sticky=tk.W, pady=5)
        id_var = tk.StringVar()
        id_entry = ttk.Entry(form_frame, textvariable=id_var, width=30)
        id_entry.grid(row=1, column=1, pady=5)

        # 提示信息
        ttk.Label(form_frame, text="（描述字段可选，添加时自动生成）",
                 foreground="gray").grid(row=2, column=0, columnspan=2, pady=5)

        # 按钮区
        button_frame = ttk.Frame(form_frame)
        button_frame.grid(row=3, column=0, columnspan=2, pady=20)

        def on_confirm():
            """确认添加"""
            name = name_var.get().strip()
            channel_id = id_var.get().strip()

            if not name:
                messagebox.showwarning("警告", "请输入渠道名称")
                return

            if not channel_id:
                messagebox.showwarning("警告", "请输入渠道ID")
                return

            # 检查是否已存在相同ID
            for ch in self.channels:
                if str(ch.get('id')) == str(channel_id):
                    messagebox.showwarning("警告", f"渠道ID '{channel_id}' 已存在")
                    return

            # 添加新渠道
            new_channel = {
                'name': name,
                'id': channel_id,
                'description': f"{name} - 渠道"
            }

            self.channels.append(new_channel)

            # 保存配置
            if self.save_channels():
                self.refresh_list()
                messagebox.showinfo("成功", f"渠道 '{name}' 添加成功")
                dialog.destroy()

        def on_cancel():
            """取消添加"""
            dialog.destroy()

        ttk.Button(button_frame, text="确认", command=on_confirm).pack(side=tk.LEFT, padx=5)
        ttk.Button(button_frame, text="取消", command=on_cancel).pack(side=tk.LEFT, padx=5)

        # 绑定回车键
        dialog.bind('<Return>', lambda e: on_confirm())
        dialog.bind('<Escape>', lambda e: on_cancel())

    def delete_channel(self):
        """删除渠道"""
        # 获取选中的渠道
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning("警告", "请先选择要删除的渠道")
            return

        if len(selection) > 1:
            messagebox.showwarning("警告", "请只选择一个渠道")
            return

        # 获取渠道信息
        item = self.tree.item(selection[0])
        values = item['values']
        channel_name = values[0]
        channel_id = values[1]

        # 确认删除
        result = messagebox.askyesno(
            "确认删除",
            f"确定要删除渠道 '{channel_name}' 吗？\n\n此操作不可撤销！"
        )

        if result:
            # 删除渠道
            self.channels = [ch for ch in self.channels if str(ch.get('id')) != str(channel_id)]

            # 保存配置
            if self.save_channels():
                self.refresh_list()
                messagebox.showinfo("成功", f"渠道 '{channel_name}' 删除成功")

    def import_config(self):
        """导入渠道配置（CSV格式）"""
        # 选择文件
        file_path = filedialog.askopenfilename(
            title="选择渠道配置文件",
            filetypes=[
                ("CSV文件", "*.csv"),
                ("所有文件", "*.*")
            ]
        )

        if not file_path:
            return

        # 尝试多种编码读取文件
        encodings = ['utf-8-sig', 'utf-8', 'gbk', 'gb2312', 'gb18030']
        imported_channels = []
        last_error = None
        file_content = None
        used_encoding = None

        # 先读取文件内容
        for encoding in encodings:
            try:
                with open(file_path, 'r', encoding=encoding) as f:
                    file_content = f.read()
                    used_encoding = encoding
                    break
            except Exception as e:
                last_error = e
                continue

        if not file_content:
            error_msg = f"无法读取文件\n\n"
            if last_error:
                error_msg += f"错误详情: {str(last_error)}"
            messagebox.showerror("错误", error_msg)
            return

        # 尝试不同的分隔符（逗号、中文逗号、制表符）
        delimiters = [',', '，', '\t']
        success = False

        for delimiter in delimiters:
            try:
                imported_channels = []
                lines = file_content.strip().split('\n')

                if not lines:
                    continue

                # 读取表头
                headers = [col.strip() for col in lines[0].split(delimiter)]

                # 读取数据行
                for line in lines[1:]:
                    if not line.strip():
                        continue

                    row = [col.strip() for col in line.split(delimiter)]

                    if len(row) < 2:
                        continue

                    # 根据表头匹配列
                    name = None
                    channel_id = None

                    for idx, header in enumerate(headers):
                        if idx >= len(row):
                            continue
                        value = row[idx]
                        # 检查是否是名称列
                        if any(keyword in header.lower() for keyword in ['name', '名称', '渠道']):
                            if not name:  # 只设置第一个匹配的
                                name = value
                        # 检查是否是ID列
                        elif any(keyword in header.lower() for keyword in ['id']):
                            if not channel_id:  # 只设置第一个匹配的
                                channel_id = value

                    # 如果没有匹配到表头，使用默认顺序（第一列名称，第二列ID）
                    if not name and len(row) > 0:
                        name = row[0]
                    if not channel_id and len(row) > 1:
                        # 如果第二列看起来像ID（数字），就用第二列
                        channel_id = row[1]

                    # 验证数据
                    if name and channel_id:
                        imported_channels.append({
                            'name': name,
                            'id': str(channel_id),
                            'description': f"{name} - 渠道"
                        })

                # 如果成功读取到数据，跳出循环
                if imported_channels:
                    success = True
                    break

            except Exception as e:
                last_error = e
                continue

        # 检查是否有数据
        if not imported_channels:
            error_msg = f"导入的文件中没有有效的渠道数据\n\n"
            error_msg += f"文件编码: {used_encoding}\n"
            if last_error:
                error_msg += f"\n错误详情: {str(last_error)}"
            messagebox.showwarning("警告", error_msg)
            return

        # 显示导入预览
        preview_text = "即将导入以下渠道：\n\n"
        for i, ch in enumerate(imported_channels[:5], 1):
            preview_text += f"{i}. {ch['name']} - {ch['id']}\n"
        if len(imported_channels) > 5:
            preview_text += f"\n... 还有 {len(imported_channels) - 5} 个渠道\n"
        preview_text += f"\n总计: {len(imported_channels)} 个渠道"

        # 确认导入
        result = messagebox.askyesno(
            "确认导入",
            f"{preview_text}\n\n"
            f"⚠️ 此操作将**完全覆盖**现有渠道配置！\n"
            f"⚠️ 原有渠道配置将被删除！\n\n"
            f"确定要继续吗？"
        )

        if result:
            # 覆盖渠道配置
            self.channels = imported_channels

            # 保存配置
            if self.save_channels():
                self.refresh_list()
                messagebox.showinfo("成功", f"已成功导入 {len(self.channels)} 个渠道")
            else:
                messagebox.showerror("错误", "保存配置失败")

    def update_status(self, message):
        """更新状态栏"""
        self.status_bar.config(text=message)

    def on_close(self):
        """窗口关闭时的处理"""
        # 如果有回调函数，执行回调
        if self.on_close_callback:
            self.on_close_callback()

        # 关闭窗口
        self.window.destroy()
