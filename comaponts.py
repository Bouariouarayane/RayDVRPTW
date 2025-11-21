import os
import ttkbootstrap as ttkb
from tkinter import ttk
from ttkbootstrap import Frame, Label, Entry, Button, Text, Scrollbar
from ttkbootstrap.constants import *
from tkinter import filedialog


class CollapsibleSection(ttkb.Frame):
    def __init__(self, parent, title="Section", *args, **kwargs):
        super().__init__(parent, *args, **kwargs)

        self.toggle_var = ttkb.BooleanVar(value=False)

        # Header with toggle button
        self.toggle_button = ttkb.Checkbutton(
            self, text=title, variable=self.toggle_var,
            command=self.toggle, bootstyle="primary-outline-toolbutton"
        )
        self.toggle_button.pack(fill='x', padx=5, pady=2, anchor='w')

        # Frame that can collapse
        self.sub_frame = ttk.Frame(self)
        # self.sub_frame.pack(fill='x', expand=True)

    def toggle(self):
        if self.toggle_var.get():
            self.sub_frame.pack(fill='x', expand=True)
        else:
            self.sub_frame.forget()


class ScrollableFrame(ttk.Frame):
    def __init__(self, container, *args, **kwargs):
        super().__init__(container, *args, **kwargs)

        self.canvas = ttkb.Canvas(self)
        self.scrollbar = ttk.Scrollbar(self, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas)

        # Force content width to match canvas width
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(
                scrollregion=self.canvas.bbox("all")
            )
        )

        # NEW: resize canvas content to match canvas width
        self.canvas.bind(
            "<Configure>",
            lambda e: self.canvas.itemconfig(self.window_id, width=e.width)
        )

        self.window_id = self.canvas.create_window(
            (0, 0), window=self.scrollable_frame, anchor="nw"
        )

        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

    def _bind_mousewheel(self, event):
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

    def _unbind_mousewheel(self, event):
        self.canvas.unbind_all("<MouseWheel>")

    def _on_mousewheel(self, event):
        self.canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")


class DataCreatorTab(Frame):
    def __init__(self, master):
        super().__init__(master)
        self.customer_id = 0
        self.init_ui()

    def init_ui(self):
        self.pack(fill=BOTH, expand=True, padx=10, pady=10)

        action_frame = Frame(self)
        action_frame.pack(fill=X, pady=5, expand=True)
        action_frame.columnconfigure(3, weight=1)
        Label(action_frame, text="Create New Data", font=("Segoe UI", 24)).grid(row=0, column=0, padx=10)
        Button(action_frame, text="Open Existing File", bootstyle="warning outline",
               command=self.load_existing_file).grid(row=1, column=6, padx=10)
        Button(action_frame, text="Save & Refresh", bootstyle="primary outline", command=self.refresh_preview).grid(
            row=1, column=4, padx=10)
        Button(action_frame, text="Create New File", bootstyle="primary outline", command=self.create_new_file).grid(
            row=1, column=5, padx=10)

        # Left: Inputs
        input_frame = Frame(self)
        input_frame.pack(side=LEFT, fill=Y, padx=10)

        # Vehicle config
        Label(input_frame, text="Vehicle Configuration", font='SegoeUI 10 bold').pack(anchor=W)
        self.vehicle_number = self.make_labeled_entry(input_frame, "Number of vehicles:")
        self.vehicle_capacity = self.make_labeled_entry(input_frame, "Capacity:")
        Button(input_frame, text="Add Vehicle Config", bootstyle="primary outline",
               command=self.add_vehicle_config).pack(pady=(5, 15), fill=X)

        # Customer input
        Label(input_frame, text="Add Customer", font='SegoeUI 10 bold').pack(anchor=W)
        self.fields = {}
        for label in ["X", "Y", "Demand", "Ready Time", "Due Time", "Service Time"]:
            self.fields[label] = self.make_labeled_entry(input_frame, label + ":")

        Button(input_frame, text="Add Customer", bootstyle="primary outline", command=self.add_customer).pack(
            pady=(10, 5), fill=X)

        # Right: Preview
        preview_frame = Frame(self)
        preview_frame.pack(side=LEFT, fill=BOTH, expand=True)
        self.current_file_label = ttkb.StringVar(value="No file loaded")
        Label(preview_frame, text="Preview", font='SegoeUI 10 bold').pack(anchor=W)
        Label(preview_frame, textvariable=self.current_file_label).pack(anchor="w")

        self.preview = Text(preview_frame, wrap='none', height=40)
        self.preview.pack(side=LEFT, fill=BOTH, expand=True)

        scroll = Scrollbar(preview_frame, orient="vertical", command=self.preview.yview)
        self.preview.configure(yscrollcommand=scroll.set)
        scroll.pack(side=RIGHT, fill=Y)

    def make_labeled_entry(self, parent, label):
        Label(parent, text=label).pack(anchor=W)
        entry = Entry(parent)
        entry.pack(fill=X, pady=2)
        return entry

    def ensure_data_file(self):
        os.makedirs("data", exist_ok=True)
        if not os.path.exists(self.data_file):
            with open(self.data_file, "w") as f:
                f.write(f"{self.data_file}\nVEHICLE\nNUMBER\t CAPACITY\n\nCUSTOMER\n")
                f.write("CUST NO.  XCOORD.  YCOORD.  DEMAND  READY TIME  DUE DATE  SERVICE TIME  AVAIL. TIME\n")

    def get_next_file_name(self):
        os.makedirs("data", exist_ok=True)
        index = 1
        while True:
            file_name = f"U{index}.txt"
            full_path = os.path.join("data", file_name)
            if not os.path.exists(full_path):
                return full_path
            index += 1

    def create_new_file(self):
        self.data_file = self.get_next_file_name()
        c = os.path.basename(self.data_file).replace(".txt", "")
        self.customer_id = 1
        with open(self.data_file, "w") as f:
            # كتابة الترويسة بنفس تنسيق c101.txt
            f.write(f"{c}\n\n")
            f.write("VEHICLE\n")
            f.write("NUMBER     CAPACITY\n")  # مسافات ثابتة بين الأعمدة
            f.write("\nCUSTOMER\n\n")
            f.write("CUST NO.  XCOORD.   YCOORD.    DEMAND   READY TIME  DUE DATE   SERVICE TIME\n\n")
        self.refresh_preview()
        self.current_file_label.set(f"Editing: {os.path.basename(self.data_file)}")

    def load_existing_file(self):
        file_path = filedialog.askopenfilename(
            initialdir="data",
            title="Select a .txt data file",
            filetypes=[("Text Files", "*.txt")]
        )
        if file_path:
            self.data_file = file_path
            self.customer_id = self.get_last_customer_id(file_path) + 1
            self.refresh_preview()
            self.current_file_label.set(f"Editing: {os.path.basename(self.data_file)}")

    def get_last_customer_id(self, file_path):
        last_id = 0
        with open(file_path, "r") as f:
            for line in f:
                parts = line.strip().split()
                if parts and parts[0].isdigit():
                    last_id = int(parts[0])
        return last_id

    def add_vehicle_config(self):
        number = self.vehicle_number.get()
        capacity = self.vehicle_capacity.get()
        if number and capacity:
            with open(self.data_file, "r") as f:
                lines = f.readlines()

            # البحث عن سطر "NUMBER" وتحديثه
            for i, line in enumerate(lines):
                if line.strip().startswith("NUMBER"):
                    lines[i + 1] = f"  {number.ljust(10)}{capacity}\n"
                    break

            with open(self.data_file, "w") as f:
                f.writelines(lines)

            self.refresh_preview()

    def add_customer(self):
        try:
            x = self.fields["X"].get().ljust(10)
            y = self.fields["Y"].get().ljust(10)
            demand = self.fields["Demand"].get().ljust(10)
            ready = self.fields["Ready Time"].get().ljust(12)
            due = self.fields["Due Time"].get().ljust(10)
            service = self.fields["Service Time"].get().ljust(10)

            with open(self.data_file, "a") as f:
                f.write(
                    f"{str(self.customer_id).rjust(5)} {x} {y} {demand} {ready} {due} {service}\n"
                )

            self.customer_id += 1
            self.refresh_preview()
        except ValueError:
            print("!يرجى إدخال أرقام صحيحة في جميع الحقول")

    def refresh_preview(self):
        self.preview.delete("1.0", ttkb.END)
        try:
            with open(self.data_file, "r") as f:
                content = f.read()
                self.preview.insert(ttkb.END, content)
        except FileNotFoundError:
            self.preview.insert(ttkb.END, "No file loaded!")