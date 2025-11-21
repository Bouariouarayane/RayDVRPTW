import math
import numpy as np
import pandas as pd


class Node:
    def __init__(self, id, x, y, demand, ready_time, due_time, service_time, avail_time=0.0):
        self.id = id
        self.x = x
        self.y = y
        self.demand = demand
        self.ready_time = ready_time
        self.due_time = due_time
        self.service_time = service_time
        self.avail_time = avail_time
        self.is_served = False


class VRPTW:
    def __init__(self, nodesdf, vehicle_count, vehicle_capacity, vehicle_speed=40, T_wd=None, n_ts=50):
        self.vehicle_speed = vehicle_speed
        self.nodes_df = nodesdf
        self.nodes = self.df_to_nodes(nodesdf)
        self.vehicle_count = vehicle_count
        self.vehicle_capacity = vehicle_capacity
        self.n_ts = n_ts

        # ✅ احسب T_wd تلقائيًا من البيانات إذا لم يتم تمريره
        if T_wd is None:
            max_avail = max(node.avail_time for node in self.nodes)
            max_due = max(node.due_time for node in self.nodes)
            self.T_wd = max(max_avail, max_due)
        else:
            self.T_wd = T_wd

        self.id_to_index = {node.id: i for i, node in enumerate(self.nodes)}

        self.size = len(self.nodes)
        self.ids = [node.id for node in self.nodes if node.id != 0]

        self.time_windows = [(node.ready_time, node.due_time) for node in self.nodes]
        self.service_times = [node.service_time for node in self.nodes]
        self.demands = [node.demand for node in self.nodes]

        self.distances = self.compute_distance_matrix(self.nodes)

    def df_to_nodes(self, nodesdf):
        nodes = []
        nodesdf.columns = [col.strip().lower().replace('.', '').replace(' ', '_') for col in nodesdf.columns]

        for _, row in nodesdf.iterrows():
            print(f"[DEBUG] id={row['customer_id']}, avail_time={row.get('avail_time')}")
            node = Node(
                id=int(row["customer_id"]),
                x=float(row["x"]),
                y=float(row["y"]),
                demand=float(row["demand"]),
                ready_time=float(row["ready_time"]),
                due_time=float(row["due_time"]),
                service_time=float(row["service_time"]),
                avail_time=float(row.get("avail_time", 0.0)) if not pd.isna(row.get("avail_time", 0.0)) else 0.0
            )
            nodes.append(node)
        return nodes

    def get_available_customers(self, current_time):
        return [
            n for n in self.nodes
            if n.id != 0
               and n.avail_time <= current_time
               and not n.is_served
        ]

    def mark_served_all(self, customer_ids):
        if isinstance(customer_ids, int):
            customer_ids = [customer_ids]
        for node in self.nodes:
            if node.id in customer_ids:
                node.is_served = True

    def all_customers_served(self):
        return all(n.is_served or n.id == 0 for n in self.nodes)

    def compute_distance_matrix(self, nodes):
        n = len(nodes)
        distance_matrix = np.zeros((n, n))
        for i in range(n):
            for j in range(n):
                dx = nodes[i].x - nodes[j].x
                dy = nodes[i].y - nodes[j].y
                distance_matrix[i][j] = math.hypot(dx, dy)
        return distance_matrix
    def compute_total_distance(self, routes):
        total = []
        for route in routes:
            dist = 0.0
            for i in range(len(route) - 1):
                a, b = route[i], route[i + 1]
                dist += self.distances[a][b]
            total.append(dist)
        return total

    def route_distance(self, route):
        dist = 0.0
        for i in range(len(route) - 1):
            dist += self.distances[route[i]][route[i + 1]]
        return dist

    def compute_total_time(self, routes):
        total_time = 0
        for route in routes:
            current_time = 0
            for i in range(len(route) - 1):
                a, b = route[i], route[i + 1]
                travel_time = self.distances[a][b] / self.vehicle_speed
                b_node = self.nodes[self.id_to_index[b]]
                arrival = current_time + travel_time
                current_time = max(arrival, b_node.ready_time) + b_node.service_time
            total_time += current_time
        return total_time

    def compute_route_times(self, routes):
        route_times = []
        for route in routes:
            current_time = 0
            for i in range(len(route) - 1):
                a, b = route[i], route[i + 1]
                travel_time = self.distances[a][b] / self.vehicle_speed
                b_node = self.nodes[self.id_to_index[b]]
                arrival_time = current_time + travel_time
                start_time = max(arrival_time, b_node.ready_time)
                current_time = start_time + b_node.service_time
            route_times.append(round(current_time, 2))
        return route_times

    def nearest_neighbors(self, v=None):
        nodes_to_visit = self.ids.copy()
        routes = []
        total_length = 0
        depot = 0
        vehicles_count = 0
        vehicles_available = True if v is None else (vehicles_count < v)

        while nodes_to_visit and vehicles_available:
            vehicles_count += 1
            load = 0
            route_length = 0
            time = 0
            current_city = 0
            current_route = [0]
            done = False

            while not done:
                feasible = []
                closest_feasible = {}

                for city in nodes_to_visit:
                    distance = self.distances[current_city][city]
                    city_node = self.nodes[self.id_to_index[city]]
                    depot_node = self.nodes[self.id_to_index[depot]]

                    arrival_time = time + distance
                    return_time = self.distances[city][depot]
                    latest_return = max(arrival_time, city_node.ready_time) + city_node.service_time + return_time

                    if (arrival_time <= city_node.due_time and
                            latest_return <= depot_node.due_time and
                            load + city_node.demand <= self.vehicle_capacity):
                        feasible.append((city, distance))

                if feasible:
                    closest_feasible["city"], closest_feasible["length"] = min(feasible, key=lambda f: f[1])
                else:
                    closest_feasible["city"], closest_feasible["length"] = (0, self.distances[current_city][depot])
                    done = True

                current_route.append(closest_feasible["city"])

                if closest_feasible["city"] != depot:
                    nodes_to_visit.remove(closest_feasible["city"])

                route_length += closest_feasible["length"]
                current_city = closest_feasible["city"]
                city_node = self.nodes[self.id_to_index[current_city]]
                load += city_node.demand

                time = max(
                    city_node.ready_time,
                    time + closest_feasible["length"]
                ) + city_node.service_time

            total_length += route_length
            routes.append(current_route)
            vehicles_available = True if v is None else (vehicles_count < v)

        return {
            "length": total_length,
            "vehicles": vehicles_count,
            "routes": routes
        }







