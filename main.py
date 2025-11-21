import itertools, threading, time, tkinter as tk, random, glob
import numpy as np
from matplotlib import pyplot as plt
import ttkbootstrap as ttk # type: ignore
from ttkbootstrap.constants import * # type: ignore
from ttkbootstrap.dialogs import Messagebox # type: ignore
import pandas as pd
from graph import plot_graph, plot_routes
from vrptw import VRPTW
from comaponts import CollapsibleSection, ScrollableFrame,DataCreatorTab
from aco import MACS



vehicles_df = pd.read_csv("vehicle_configs.csv")
static_customers_df = pd.read_csv("customers_static.csv")  # البيانات الثابتة
dynamic_customers_df = pd.read_csv("customers_dynamic.csv")
dynamic_customers_df["dynamic_level"] = dynamic_customers_df["dynamic_level"].astype(float)



class MACSApp(ttk.Window):
    def __init__(self):
        super().__init__(themename="cosmo")
        self.title("MACS-DVRPTW Visualizer")
        self.geometry("1000x600")
        style = ttk.Style()
        style.configure('TLabel', font=('Arial', 11))#شكل الخطوط
        style.configure('TButton', font=('Arial', 11, 'bold'))


        random.seed(42)
        np.random.seed(42)


        # إعداد البارامترات
        self.ants = 10
        self.iterations = 100
        self.alpha = 1
        self.beta = 1
        self.rho = 0.1
        self.q = 0.9
        self.twd = None  # القيمة الافتراضية لوقت العمل اليومي
        self.nts = None # القيمة الافتراضية لعدد الشرائح الزمنية
        self.dynamic_level = tk.StringVar(value="0")  # مستوى ديناميكي افتراضي
        self.level_combobox = None  # سيتم تهيئته لاحقًا
        # Configure root layout
        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.loading = False
        self.nodes = {}
        self.best_routes = []
        self.vrptw = {}

        # Tabs notebook
        self.tabs = ttk.Notebook(self)
        self.tabs.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        self.selected_instance = tk.StringVar()
        self.create_data_tab = ttk.Frame(self.tabs)


        self.data_tab = ttk.Frame(self.tabs)
        self.graph_tab = ttk.Frame(self.tabs)
        self.results_tab = ttk.Frame(self.tabs)

        self.tabs.add(self.data_tab, text="Data View")
        self.tabs.add(self.create_data_tab, text="Create Data")
        self.tabs.add(self.graph_tab, text="Graph")
        self.tabs.add(self.results_tab, text="Results")

        self.setup_create_data_tab()
        self.setup_data_tab()
        self.setup_graph_tab()  # ✅ هنا تم نقل إعدادات الإعدادات إلى هنا
        self.setup_results_tab()


    def apply_settings(self):
        try:
            self.ants = int(self.ants_entry.get())
            self.iterations = int(self.iterations_entry.get())
            self.alpha = float(self.alpha_entry.get())
            self.beta = float(self.beta_entry.get())
            self.rho = float(self.rho_entry.get())
            self.q = float(self.q_entry.get())
            self.twd = float(self.twd_entry.get())
            self.nts = int(self.nts_entry.get())
            Messagebox.show_info("Settings applied successfully!", "Success")
        except ValueError:
            Messagebox.show_error("Invalid input! Please enter numbers.", "Error")

    def setup_data_tab(self):
        self.data_tab.columnconfigure(0, weight=1)
        self.data_tab.rowconfigure(1, weight=1)
        self.data_tab.rowconfigure(2, weight=1)

        # إطار اختيار البيانات الأساسي
        selector_frame = ttk.Frame(self.data_tab)
        selector_frame.grid(row=0, column=0, sticky="w", padx=10, pady=5)

        # عنوان القسم
        ttk.Label(
            selector_frame,
            text="Problem Instances Data",
            font=("Segoe UI", 24)
        ).grid(row=0, column=0, columnspan=7, sticky="w", padx=(0, 10))

        # اختيار المثيل
        ttk.Label(selector_frame, text="Select Instance:").grid(row=1, column=0, sticky="w", padx=(0, 10))
        instances = [id.replace(".txt", "") for id in vehicles_df["id"].unique()]
        self.selected_instance = tk.StringVar()
        instance_dropdown = ttk.Combobox(
            selector_frame,
            textvariable=self.selected_instance,
            values=instances,
            width=15,
            state="readonly"
        )
        instance_dropdown.grid(row=1, column=1, padx=(0, 10))
        instance_dropdown.bind("<<ComboboxSelected>>", self.on_instance_change)

        # اختيار نوع المشكلة
        ttk.Label(selector_frame, text="Problem Type:").grid(row=1, column=2, padx=(20, 5))
        self.problem_type = tk.StringVar(value="Static")
        type_dropdown = ttk.Combobox(
            selector_frame,
            textvariable=self.problem_type,
            values=["Static", "Dynamic"],
            width=10,
            state="readonly"
        )
        type_dropdown.grid(row=1, column=3, padx=(0, 10))

        # اختيار المستوى الديناميكي (مخفي مبدئيًا)
        self.dynamic_level = tk.StringVar(value="1")
        self.level_label = ttk.Label(selector_frame, text="Dynamic Level:")
        self.level_combobox = ttk.Combobox(
            selector_frame,
            textvariable=self.dynamic_level,
            values=["0.0" , "0.1", "0.2", "0.3", "0.4", "0.5"],   # فقط المستويات 1-5
            width=6,
            state="readonly"
        )
        self.level_label.grid(row=1, column=4, padx=(20, 5))
        self.level_combobox.grid(row=1, column=5, padx=(0, 10))
        self.level_label.grid_remove()
        self.level_combobox.grid_remove()

        # زر رسم الخريطة
        draw_btn = ttk.Button(
            selector_frame,
            text="Draw Map",
            bootstyle="primary outline",
            command=self.draw_map
        )
        draw_btn.grid(row=1, column=6, padx=20, pady=10, sticky="e")

        # ربط حدث تغيير نوع المشكلة
        self.problem_type.trace_add("write", self.toggle_dynamic_level)

        # تخصيص نمط رؤوس وأجساد الجداول
        style = ttk.Style()

        # نمط الرؤوس (العناوين)
        style.configure("Custom.Treeview.Heading",
                        background="#B0C4DE",
                        foreground="black",
                        font=('Arial', 10, 'bold'),
                        )

        # نمط جسم الجدول
        style.configure("Custom.Treeview",
                        font=('Segoe UI', 11),
                        )

        self.vehicle_table = self.create_table(
            self.data_tab,
            "Vehicle Configurations",
            ["id", "NUMBER", "CAPACITY"]
        )
        self.vehicle_table.grid(row=1, column=0, sticky="nsew", padx=10, pady=5)
        self.load_vehicle_table()

        self.customer_table = self.create_table(
            self.data_tab,
            "Customer Data",
            ["customer_id", "x", "y", "demand", "ready_time", "due_time", "service_time", "dynamic_level", "avail_time"]
        )
        self.customer_table.grid(row=2, column=0, sticky="nsew", padx=10, pady=5)

    def toggle_dynamic_level(self, *args):
        if self.problem_type.get() == "Dynamic":
            self.level_label.grid()
            self.level_combobox.grid()
            self.level_combobox["values"] = ["0.0" , "0.1", "0.2", "0.3", "0.4", "0.5"]
        else:
            self.level_label.grid_remove()
            self.level_combobox.grid_remove()

    def setup_graph_tab(self):
        # الإطار الرئيسي داخل تبويب Graph
        main_frame = ttk.Frame(self.graph_tab)
        main_frame.pack(fill="both", expand=True)

        # تقسيم واجهة الرسم إلى قسمين (يسار: الإعدادات، يمين: الرسم)
        paned = ttk.PanedWindow(main_frame, orient=tk.HORIZONTAL)
        paned.pack(fill="both", expand=True)

        # قسم الإعدادات (يسار)
        settings_frame = ttk.Frame(paned, width=300)
        paned.add(settings_frame, weight=0)
        # ✅ إنشاء إطار الأزرار داخل قسم الإعدادات
        self.actions_frame = ttk.Frame(settings_frame)
        self.actions_frame.pack(side=tk.BOTTOM, fill=tk.X, padx=10, pady=10)

        # قسم الرسم البياني (يمين)
        self.graph_frame = ttk.Frame(paned)
        paned.add(self.graph_frame, weight=1)

        # ✅ تقسيم self.graph_frame إلى قسم علوي للرسم، وسفلي للأزرار
        self.graph_frame.rowconfigure(0, weight=1)
        self.graph_frame.rowconfigure(1, weight=0)
        self.graph_frame.columnconfigure(0, weight=1)

        # ✅ إنشاء إطار الرسم البياني
        self.graph_canvas_frame = ttk.Frame(self.graph_frame)
        self.graph_canvas_frame.grid(row=0, column=0, sticky="nsew")

        # ✅ إنشاء إطار الأزرار
        self.actions_frame = ttk.Frame(self.graph_frame)
        self.actions_frame.grid(row=1, column=0, sticky="ew", padx=10, pady=10)

        # إعدادات الخوارزمية الجانبية
        self.setup_side_settings(settings_frame)

        # الأزرار السفلية (Apply, Reset, etc)
        self.setup_graph_controls()

        # العناصر النائبة قبل عرض الرسم
        self.graph_placeholder_icon = ttk.Label(self.graph_canvas_frame, text="?🗺️", font=("Segoe UI", 64))
        self.graph_placeholder_icon.place(relx=0.5, rely=0.4, anchor="center")

        self.graph_placeholder_msg = tk.Label(
            self.graph_canvas_frame,
            text="Click 'Draw Map' in the main tab to visualize customer nodes.",
            font=("Segoe UI", 11, "underline"),
            fg="blue",
            cursor="hand2"
        )
        self.graph_placeholder_msg.place(relx=0.5, rely=0.6, anchor="center")
        self.graph_placeholder_msg.bind("<Button-1>", lambda e: self.tabs.select(self.data_tab))

        self.setup_graph_controls()

    def setup_side_settings(self, parent):
        # إطار الإعدادات الجانبي
        settings_frame = ttk.LabelFrame(parent, text="Algorithm Settings", padding=10)
        settings_frame.pack(fill="both", expand=True, padx=5, pady=5)

        # حقول الإدخال
        entries = [
            ("Number of Ants:", "ants_entry", "10"),
            ("Iterations:", "iterations_entry", "100"),
            ("Alpha:", "alpha_entry", "1"),
            ("Beta:", "beta_entry", "1"),
            ("Rho:", "rho_entry", "0.1"),
            ("Q:", "q_entry", "0.9"),
            ("T_wd (Workday Time):", "twd_entry", "100"),
            ("n_ts (Time Slices):", "nts_entry", "50")
        ]

        for row, (label_text, entry_name, default_value) in enumerate(entries):
            ttk.Label(settings_frame, text=label_text).grid(row=row, column=0, sticky="w", padx=5, pady=2)
            entry = ttk.Entry(settings_frame)
            entry.grid(row=row, column=1, padx=5, pady=2, sticky="ew")
            entry.insert(0, default_value)
            setattr(self, entry_name, entry)

        # زر التطبيق
        apply_btn = ttk.Button(
            settings_frame,
            text="Apply Settings",
            bootstyle="primary outline",
            command=self.apply_settings
        )
        apply_btn.grid(row=len(entries) + 1, columnspan=2, pady=10, sticky="nsew")
    def apply_settings(self):
        try:
            self.ants = int(self.ants_entry.get())
            self.iterations = int(self.iterations_entry.get())
            self.alpha = float(self.alpha_entry.get())
            self.beta = float(self.beta_entry.get())
            self.rho = float(self.rho_entry.get())
            self.q = float(self.q_entry.get())
            self.twd = float(self.twd_entry.get())
            self.nts = int(self.nts_entry.get())
            Messagebox.show_info("Settings applied successfully!", "Success")
        except ValueError:
            Messagebox.show_error("Invalid input! Please enter numbers.", "Error")

    def setup_graph_controls(self):
        # مسح أي عناصر قديمة في الإطار
        for widget in self.actions_frame.winfo_children():
            widget.destroy()

        # الأزرار مع تحديد خيارات التوسيع
        buttons = [
            ("Retour", "info outline", lambda: self.tabs.select(self.data_tab)),
            ("Apply MACS-DVRPTW", "success outline", self.start_drawing_routes),
            ("Reset", "warning outline", self.reset_app),
            ("Cancel", "danger outline", self.cancel_operation)
        ]

        # إضافة الأزرار إلى الإطار
        self.buttons = {}  # تخزين الأزرار في قاموس
        for text, style, command in buttons:
            btn = ttk.Button(
                self.actions_frame,
                text=text,
                bootstyle=style,
                command=command if command else None
            )
            btn.pack(side=tk.LEFT, padx=5, expand=True, fill=tk.X)
            self.buttons[text] = btn  # حفظ الزر في القاموس

        # تحديد الزر الرئيسي كـ "Apply MACS-DVRPTW"
        self.apply_btn = self.buttons["Apply MACS-DVRPTW"]  # ⚡ التعديل هنا

    def setup_results_tab(self):
        self.results_tab.columnconfigure(0, weight=1)
        self.results_tab.rowconfigure(1, weight=1)
        self.results_tab.rowconfigure(2, weight=1)

        # عنوان النتائج
        self.results_label = ttk.Label(self.results_tab, text="MACS-DVRPTW Algorithm Results", font=("Segoe UI", 12))
        self.results_label.grid(row=0, column=0, pady=10)

        # جدول المسارات
        self.results_table = self.create_table(self.results_tab, "Routes Details", ["Vehicle", "Route", "Distance","Time"])
        self.results_table.grid(row=1, column=0, sticky="nsew", padx=9, pady=5)

        # إطار النتائج الإجمالية
        summary_frame = ttk.Frame(self.results_tab)
        summary_frame.grid(row=2, column=0, sticky="ew", padx=10, pady=10)

        # عناصر النتائج الإجمالية
        ttk.Label(summary_frame, text="Total Distance:", font=("Segoe UI", 10, "bold")).grid(row=0, column=0,
                                                                                             sticky="w")
        self.total_distance_label = ttk.Label(summary_frame, text="0.00")
        self.total_distance_label.grid(row=0, column=1, sticky="e", padx=10)

        ttk.Label(summary_frame, text="Total Time:", font=("Segoe UI", 10, "bold")).grid(row=1, column=0, sticky="w")
        self.total_time_label = ttk.Label(summary_frame, text="0.00")
        self.total_time_label.grid(row=1, column=1, sticky="e", padx=10)

        ttk.Label(summary_frame, text="Vehicles Used:", font=("Segoe UI", 10, "bold")).grid(row=2, column=0, sticky="w")
        self.vehicles_used_label = ttk.Label(summary_frame, text="0")
        self.vehicles_used_label.grid(row=2, column=1, sticky="e", padx=10)
    def setup_create_data_tab(self):
        tab = DataCreatorTab(self.create_data_tab)
    def add_vehicle_config(self):
        try:
            num = int(self.vehicle_num_entry.get())
            cap = int(self.vehicle_capacity_entry.get())
            self.created_vehicles.append((num, cap))
            self.preview_text.insert(tk.END, f"Vehicle Config -> Number: {num}, Capacity: {cap}\n")
            self.vehicle_num_entry.delete(0, tk.END)
            self.vehicle_capacity_entry.delete(0, tk.END)
        except ValueError:
            Messagebox.show_error("Enter valid numbers for vehicle config")

    def add_customer(self):
        try:
            data = {k: float(v.get()) for k, v in self.customer_entries.items()}
            self.created_customers.append(data)
            self.preview_text.insert(tk.END, f"Customer -> {data}\n")
            for entry in self.customer_entries.values():
                entry.delete(0, tk.END)
        except ValueError:
            Messagebox.show_error("Enter valid numbers for customer fields")

    def create_table(self, parent, title, columns):
        # حذف الجدول القديم إذا كان موجودًا
        for widget in parent.winfo_children():
            if isinstance(widget, ttk.Labelframe) and widget["text"] == title:
                widget.destroy()

        # إنشاء الإطار الحاوي للجدول
        frame = ttk.Labelframe(parent, text=title)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        # إنشاء Treeview
        tree = ttk.Treeview(
            frame,
            columns=columns,
            show="headings",
            bootstyle="secondary",
            style="Custom.Treeview"
        )
        tree.grid(row=0, column=0, padx=10, pady=10, sticky="nsew")

        # إعداد أعمدة الجدول
        for col in columns:
            tree.heading(col, text=col)
            if col == "Route":
                tree.column(col, anchor="w", width=600, stretch=True)  # توسيع Route
            else:
                tree.column(col, anchor="center", width=100, stretch=True)
        # تخزين tree داخل frame ليستطيع باقي الكود الوصول إليه لاحقًا
        frame.tree = tree

        return frame

    def load_vehicle_table(self):
        tree = self.vehicle_table.winfo_children()[0]
        for _, row in vehicles_df.iterrows():
            tree.insert("", END, values=(row["id"], row["NUMBER"], row["CAPACITY"]))

    def load_results_table(self):
        tree = self.results_table.winfo_children()[0]
        tree.delete(*tree.get_children())  # مسح البيانات القديمة

        if not self.best_routes:
            return

        # حساب المسافات والأوقات لكل مسار
        distances = self.vrptw.compute_total_distance(self.best_routes)
        times = self.vrptw.compute_route_times(self.best_routes)  # تأكد من وجود هذه الدالة في vrptw.py

        # إضافة البيانات إلى الجدول
        for idx, (route, distance, time) in enumerate(zip(self.best_routes, distances, times)):
            formatted_route = " → ".join(str(v) for v in route)
            tree.insert(
                "",
                END,
                values=(
                    idx + 1,
                    formatted_route,
                    f"{distance:.2f} km",
                    f"{time:.2f} s"
                )
            )

        # تحديث النتائج الإجمالية
        total_distance = sum(distances)
        total_time = sum(times)
        vehicles_used = len(self.best_routes)

        self.total_distance_label.config(text=f"{total_distance:.4f} km")
        self.total_time_label.config(text=f"{total_time:.4f} s")
        self.vehicles_used_label.config(text=f"{vehicles_used}")

    def load_dynamic_data(self, instance_id, level):
        dynamic_df = pd.read_csv("customers_dynamic.csv")
        dynamic_df["dynamic_level"] = dynamic_df["dynamic_level"].astype(float)  # تحويل إلى float
        level = float(level)  # تحويل المستوى المحدد إلى float
        filtered = dynamic_df[
            (dynamic_df["instance_id"] == instance_id) &
            (dynamic_df["dynamic_level"] == level)
            ]
        return filtered

    def update_customer_table(self, filtered_df):
        tree = self.customer_table.winfo_children()[0]
        tree.delete(*tree.get_children())

        if filtered_df.empty:
            return

        for _, row in filtered_df.iterrows():
            if self.problem_type.get() == "Dynamic":
                values = (
                    row["customer_id"],
                    row["x"],
                    row["y"],
                    row["demand"],
                    row["ready_time"],
                    row["due_time"],
                    row["service_time"],
                    row["dynamic_level"],
                    row["avail_time"]
                )
            else:
                values = (
                    row["customer_id"],
                    row["x"],
                    row["y"],
                    row["demand"],
                    row["ready_time"],
                    row["due_time"],
                    row["service_time"]
                )

            tree.insert("", "end", values=values)

    def on_instance_change(self, event):
        instance_id = self.selected_instance.get().lower()

        if self.problem_type.get() == "Dynamic":
            level = float(self.dynamic_level.get())
            df = dynamic_customers_df[
                (dynamic_customers_df["instance_id"] == instance_id) &
                (dynamic_customers_df["dynamic_level"] == level)
                ]

            # إصلاح: التحقق من وجود بيانات
            if df.empty:
                print(f"⚠️ No dynamic data for {instance_id} level {level}")
                self.update_customer_table(pd.DataFrame())  # جدول فارغ
                return
        else:
            df = static_customers_df[static_customers_df["instance_id"] == instance_id]

        self.update_customer_table(df)

        # إنشاء كائن VRPTW مع البيانات المحددة
        self.vrptw = VRPTW(
            df,
            int(vehicles_df[vehicles_df["id"] == instance_id]['NUMBER'].iloc[0]),
            int(vehicles_df[vehicles_df["id"] == instance_id]['CAPACITY'].iloc[0]),
            T_wd = self.twd
        )
        print("🟡 Instance:", self.selected_instance.get())
        print("🟡 Problem Type:", self.problem_type.get())

        if self.problem_type.get() == "Dynamic":
            print("🟡 Dynamic level:", self.dynamic_level.get())

        print("🟢 Loaded customer data:", df.shape)
        print(df.head())

        self.nodes = self.vrptw.nodes  # قائمة Node

    def start_drawing_routes(self):

        self.apply_settings()  # تطبيق الإعدادات أولًا

        # إنشاء كائن MACS مع تحديد نوع المشكلة تلقائيًا
        self.MACS = MACS(
            self.vrptw,
            colonies=2,
            ants=self.ants,
            iterations=self.iterations,
            alpha=self.alpha,
            beta=self.beta,
            rho=self.rho,
            q=self.q,
            q0=self.q,
            T_wd=self.twd,
            n_ts=self.nts,
            seed=42,
            problem_type=self.problem_type.get(),  # النوع من الواجهة (Static/Dynamic)
            dynamic_level=float(self.dynamic_level.get()) if self.problem_type.get() == "Dynamic" else None
        )

        def run():

            try:
                # التشغيل التلقائي للخوارزمية المحددة بناءً على النوع
                self.best_routes = self.MACS.run()  # استدعاء دالة run العامة

                # تحسين عدد المركبات
                self.MACS.reduce_vehicles_VEI()

                # تحديث الواجهة
                self.graph_frame.after(0, self.update_plot_with_routes)
                self.actions_frame.after(0, self.load_results_table)
                self.actions_frame.after(0, lambda: self.apply_btn.config(state=tk.NORMAL))

                # طباعة النتائج في الكونسول
                total_distance = sum(self.vrptw.compute_total_distance(self.best_routes))
                total_time = self.vrptw.compute_total_time(self.best_routes)
                vehicles_used = len(self.best_routes)

                print("\n--- Final Results ---")
                print(f"Total Distance: {total_distance}")
                print(f"Total Time: {total_time:2f}")
                print(f"Vehicles Used: {vehicles_used}")

            except Exception as e:
                print(f"Error: {e}")
            self.loading = False

        # تشغيل الخيط
        threading.Thread(target=run, daemon=True).start()

    def draw_map(self):
        if len(self.nodes) == 0:
            Messagebox.show_error('You must select a problem instance first!', 'Error')
            return
        if hasattr(self, 'graph_placeholder_icon'):
            self.graph_placeholder_icon.destroy()
        if hasattr(self, 'graph_placeholder_msg'):
            self.graph_placeholder_msg.destroy()

        # حفظ مراجع الشكل والمحور
        self.fig, self.ax = plot_graph(self.graph_canvas_frame, self.nodes)

        self.tabs.select(self.graph_tab)

    def cancel_operation(self):
        # تعيين العلامة لإيقاف العمليات
        self.should_stop = True

        # إعادة تعيين الواجهة
        if self.loading:
            self.loading = False
            self.apply_btn.config(state=tk.NORMAL, text="Apply MACS-DVRPTW")
            print("Operation cancelled by user.")
    def reset_app(self):
        # مسح الرسم البياني
        if hasattr(self, 'graph_frame'):
            for widget in self.graph_frame.winfo_children():
                widget.destroy()

            # إعادة العناصر النائبة
            self.graph_placeholder_icon = ttk.Label(self.graph_frame, text="?🗺️", font=("Segoe UI", 64))
            self.graph_placeholder_icon.place(relx=0.5, rely=0.4, anchor="center")

            self.graph_placeholder_msg = tk.Label(
                self.graph_frame,
                text="Click 'Draw Map' in the main tab to visualize customer nodes.",
                font=("Segoe UI", 12, "underline"),
                fg="blue",
                cursor="hand2"
            )
            self.graph_placeholder_msg.place(relx=0.5, rely=0.6, anchor="center")
            self.graph_placeholder_msg.bind("<Button-1>", lambda e: self.tabs.select(self.data_tab))

        # مسح جدول النتائج
        if hasattr(self, 'results_table'):
            tree = self.results_table.winfo_children()[0]
            tree.delete(*tree.get_children())

        # إعادة تعيين النتائج الإجمالية
        if hasattr(self, 'total_distance_label'):
            self.total_distance_label.config(text="0.00")
            self.total_time_label.config(text="0.00")
            self.vehicles_used_label.config(text="0")
        # إعادة تعيين المتغيرات الداخلية
        self.best_routes = []
        self.nodes = []
        self.vrptw = None
        # إعادة تفعيل الزر الرئيسي
        self.apply_btn.config(state=tk.NORMAL, text="Apply MACS-DVRPTW")
    def update_plot_with_routes(self):
        if hasattr(self, 'ax'):
            plot_routes(self.ax, self.best_routes, self.nodes)
            self.fig.canvas.draw_idle()  # إعادة الرسم فورًا

if __name__ == "__main__":
    app = MACSApp()
    app.mainloop()