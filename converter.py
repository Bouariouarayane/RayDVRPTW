import csv
import os
import re

INPUT_FOLDER = "data/"
DYNAMIC_FOLDER = "dataD/"
OUTPUT_VEHICLES = "vehicle_configs.csv"
OUTPUT_STATIC = "customers_static.csv"
OUTPUT_DYNAMIC = "customers_dynamic.csv"

def create_folder_if_not_exists(folder_path):
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        print(f"Created folder: {folder_path}")

def convert_files():
    create_folder_if_not_exists(INPUT_FOLDER)
    create_folder_if_not_exists(DYNAMIC_FOLDER)

    vehicle_rows = []
    static_rows = []
    dynamic_rows = []

    # Process static files
    for filename in os.listdir(INPUT_FOLDER):
        if filename.endswith(".txt"):
            process_file(
                file_path=os.path.join(INPUT_FOLDER, filename),
                vehicle_rows=vehicle_rows,
                is_dynamic=False,
                static_rows=static_rows,
                dynamic_rows=[]
            )

    # Process dynamic files
    for filename in os.listdir(DYNAMIC_FOLDER):
        if filename.endswith(".txt") and re.search(r"-\d+\.\d+\.txt$", filename):
            process_file(
                file_path=os.path.join(DYNAMIC_FOLDER, filename),
                vehicle_rows=vehicle_rows,
                is_dynamic=True,
                static_rows=[],
                dynamic_rows=dynamic_rows
            )

    # Write output files
    write_csv(OUTPUT_VEHICLES, ["id", "NUMBER", "CAPACITY"], vehicle_rows)
    write_csv(OUTPUT_STATIC, [
        "instance_id", "customer_id", "x", "y",
        "demand", "ready_time", "due_time", "service_time"
    ], static_rows)
    write_csv(OUTPUT_DYNAMIC, [
        "instance_id", "dynamic_level", "customer_id", "x", "y",
        "demand", "ready_time", "due_time", "service_time", "avail_time"
    ], dynamic_rows)

def process_file(file_path, vehicle_rows, is_dynamic, static_rows, dynamic_rows):
    with open(file_path, 'r') as file:
        lines = [line.strip() for line in file if line.strip()]

        filename = os.path.basename(file_path)
        instance_id = filename.split("-")[0].lower().replace(".txt", "")
        dynamic_level = "0.0"

        if is_dynamic:
            # Extract dynamic_level using regex (e.g., 0.1 from c101-0.1.txt)
            match = re.search(r"-(\d+\.\d+)\.txt$", filename)
            if match:
                dynamic_level = match.group(1)
            else:
                print(f"Invalid dynamic filename format: {filename}")
                return

        # داخل دالة process_file()
        # Process vehicle data
        vehicle_found = False
        for i, line in enumerate(lines):
            if "VEHICLE" in line.upper():
                try:
                    # البحث عن سطر الأرقام (قد يكون بعد سطر أو سطرين)
                    if "NUMBER" in lines[i + 1].upper() and "CAPACITY" in lines[i + 1].upper():
                        config_line = lines[i + 2].split()
                    else:
                        config_line = lines[i + 1].split()

                    if len(config_line) >= 2:
                        vehicle_rows.append({
                            "id": instance_id,
                            "NUMBER": int(config_line[0]),
                            "CAPACITY": int(config_line[1])
                        })
                        vehicle_found = True
                        break
                except Exception as e:
                    print(f"Error processing vehicles in {filename}: {e}")
        if not vehicle_found:
            print(f"No vehicle data found in {filename}")

        # Process customer data
        start = next(
            (i + 2 for i, line in enumerate(lines)
             if "CUST NO." in line.upper() or "CUSTOMER" in line.upper()),
            None
        )

        if start is None:
            print(f"No customer data found in {filename}")
            return

        expected_columns = 8 if is_dynamic else 7
        for line in lines[start:]:
            parts = re.split(r'\s+', line.strip())  # استخدام التعبير المنتظم
            if len(parts) < expected_columns:
                print(f"Ignored invalid line in {filename}: {line}")
                continue

            try:
                customer_data = {
                    "instance_id": instance_id,
                    "customer_id": int(parts[0]),
                    "x": float(parts[1]),
                    "y": float(parts[2]),
                    "demand": float(parts[3]),
                    "ready_time": float(parts[4]),
                    "due_time": float(parts[5]),
                    "service_time": float(parts[6])
                }

                if is_dynamic:
                    customer_data["dynamic_level"] = dynamic_level
                    customer_data["avail_time"] = float(parts[7]) if len(parts) > 7 else 0.0
                    dynamic_rows.append(customer_data)
                else:
                    static_rows.append(customer_data)

            except (IndexError, ValueError) as e:
                print(f"Error processing line '{line}' in {filename}: {e}")

def write_csv(filename, fields, data):
    with open(filename, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(data)

if __name__ == "__main__":
    convert_files()