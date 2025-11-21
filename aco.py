import random
import numpy as np
import concurrent.futures as cf
from calculate import run_2opt, CROSS_exchange_LS, check_solution_feasibility
from vrptw import VRPTW


class Ant:
    def __init__(self, vrptw, q0, rng, np_rng):
        self.vrptw = vrptw
        self.q0 = q0
        self.routes = []
        self.total_cost = float('inf')
        self.rng = rng
        self.np_rng = np_rng

    def construct_solution(self, pheromones_list, visibility, alpha, beta, use_vehicle_state=False, vehicle_pool=None):
        nodes = self.vrptw.nodes[1:]  # استبعاد المستودع
        unvisited = set(nodes)
        self.routes = []

        # ✅ فلترة العملاء المتاحين فقط (إذا كان متوفر)
        if hasattr(self.vrptw, "available_customer_ids") and self.vrptw.available_customer_ids:
            unvisited = {n for n in unvisited if n.id in self.vrptw.available_customer_ids}

        # ⏱️ افتراض avail_time = ready_time إذا لم يُضبط
        if not any(x.avail_time for x in unvisited):
            for n in unvisited:
                n.avail_time = n.ready_time if hasattr(n, "ready_time") else 0.0

        id_to_index = self.vrptw.id_to_index

        while unvisited:
            route = [0]
            if use_vehicle_state and vehicle_pool:
                vehicle = vehicle_pool.pop(0)
                current = vehicle.current_location
                time = vehicle.current_time
                load = vehicle.remaining_capacity
            else:
                time = min([x.avail_time for x in unvisited])
                vehicle = VehicleState(vehicle_id=len(self.routes), capacity=self.vrptw.vehicle_capacity,
                                       start_time=time)
                current = 0
                load = 0

            while True:
                feasible = []

                for customer in unvisited:
                    cidx = id_to_index[customer.id]
                    current_idx = id_to_index[current]
                    travel_time = self.vrptw.distances[current_idx][cidx] / self.vrptw.vehicle_speed
                    arrival = time + travel_time

                    if (load + customer.demand <= self.vrptw.vehicle_capacity and
                            arrival <= customer.due_time and
                            customer.avail_time <= arrival):
                        pheromone = pheromones_list[0][current_idx][cidx]
                        eta = visibility[current_idx][cidx]
                        prob = (pheromone ** alpha) * (eta ** beta)
                        feasible.append((customer, prob, arrival))

                if not feasible:
                    break

                if self.rng.random() < self.q0:
                    selected = max(feasible, key=lambda x: x[1])[0]
                else:
                    total = sum(p for _, p, _ in feasible)
                    if total == 0:
                        selected = self.rng.choice([c for c, _, _ in feasible])
                    else:
                        selected = self.rng.choices(
                            [c for c, _, _ in feasible],
                            weights=[p for _, p, _ in feasible],
                            k=1
                        )[0]

                selected_idx = id_to_index[selected.id]
                travel_time = self.vrptw.distances[id_to_index[current]][selected_idx] / self.vrptw.vehicle_speed
                arrival_time = time + travel_time
                time = max(arrival_time, selected.ready_time) + selected.service_time
                load += selected.demand
                current = selected.id
                route.append(current)
                unvisited.remove(selected)

                if use_vehicle_state:
                    vehicle.move_to(selected, travel_time, selected.service_time)
                    current = vehicle.current_location
                    time = vehicle.current_time
                    load = self.vrptw.vehicle_capacity - vehicle.remaining_capacity

            if use_vehicle_state:
                vehicle.return_to_depot()
                self.routes.append(vehicle.route)
            else:
                route.append(0)
                self.routes.append(route)

        self.routes = [run_2opt(self.vrptw, route) for route in self.routes]
        self.total_cost = sum(self.vrptw.compute_total_distance(self.routes))


def run_ant(vrptw, pheromone, visibility, alpha, beta, q0, seed, use_vehicle_state=False):
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    ant = Ant(vrptw, q0, rng, np_rng)
    ant.construct_solution([pheromone], visibility, alpha, beta, use_vehicle_state=use_vehicle_state)
    return ant


class VehicleState:
    def __init__(self, vehicle_id, capacity, start_time=0.0):
        self.vehicle_id = vehicle_id
        self.route = [0]
        self.current_time = start_time
        self.current_location = 0
        self.remaining_capacity = capacity
        self.active = True

    def move_to(self, customer, travel_time, service_time):
        self.route.append(customer.id)
        arrival_time = self.current_time + travel_time
        self.current_time = max(arrival_time, customer.ready_time) + service_time
        self.current_location = customer.id
        self.remaining_capacity -= customer.demand

    def return_to_depot(self):
        self.route.append(0)
        self.active = False




class MACS:
    def __init__(self, vrptw, colonies=2, ants=4, iterations=100,
                 alpha=1, beta=1, rho=0.1, q=1, q0=0.9, seed=42,
                 problem_type="Static", dynamic_level=None, T_wd=None, n_ts=50):
        self.vrptw = vrptw
        self.colonies = colonies
        self.ants = ants
        self.iterations = iterations
        self.alpha = alpha
        self.beta = beta
        self.rho = rho
        self.q = q
        self.q0 = q0
        self.seed = seed
        self.problem_type = problem_type
        self.dynamic_level = dynamic_level
        self.T_wd = T_wd
        self.n_ts = n_ts
        self.vehicle_count = vrptw.vehicle_count
        self.random = random.Random(seed)
        self.nprandom = np.random.default_rng(seed)
        self.available_customer_ids = None
        self.served_customers = set()

        self.n = len(vrptw.nodes)
        self.pheromone = [np.ones((self.n, self.n)) for _ in range(colonies)]
        self.dist_matrix = np.array(vrptw.distances)
        self.visibility = 1 / (self.dist_matrix + np.eye(self.n) * 1e-10)
        self.current_routes = []

        self.best_routes = []
        self.best_cost = float('inf')

        initial_routes = [run_2opt(vrptw, r) for r in vrptw.nearest_neighbors()["routes"]]
        L_initial = sum(vrptw.compute_total_distance(initial_routes))
        self.tau0 = 1 / (len(vrptw.nodes) * L_initial)

    def cost_function(self, routes):
        distance_cost = sum(self.vrptw.compute_total_distance(routes))
        time_cost = self.vrptw.compute_total_time(routes)
        vehicle_cost = len(routes) * 1000  # تخفيف العقوبة لتشجيع التوزيع الذكي
        return distance_cost + 0.5 * time_cost + vehicle_cost

    def run(self):
        if self.problem_type.lower() == "dynamic":
            return self.run_dynamic()
        else:
            return self.run_static()

    def run_static(self):
        for iteration in range(self.iterations):
            with cf.ThreadPoolExecutor() as executor:
                futures = []
                ants_per = max(1, self.ants // self.colonies)
                for col in range(self.colonies):
                    for _ in range(ants_per):
                        local_seed = self.seed + iteration * 1000 + col * 100 + _
                        futures.append(executor.submit(
                            run_ant,
                            self.vrptw,
                            self.pheromone[col],
                            self.visibility,
                            self.alpha,
                            self.beta,
                            self.q0,
                            local_seed,
                            use_vehicle_state=False
                        ))

                for fut in cf.as_completed(futures):
                    ant = fut.result()
                    # تحديث أفضل حل
                    if ant.total_cost < self.best_cost:
                        self.best_cost = ant.total_cost
                        self.best_routes = ant.routes.copy()
                    # إيداع الفيرومون
                    col_idx = random.randrange(self.colonies)
                    self.deposit_pheromones(ant, col_idx)
            if self.best_routes:
                self.global_pheromone_update(self.best_routes)

            self.best_routes = self.reduce_vehicles_VEI()
            if self.best_routes:
                self.global_pheromone_update(self.best_routes)
                self.best_routes = self.reduce_vehicles_VEI()
                improved = CROSS_exchange_LS(self.vrptw, {"routes": self.best_routes})
                self.best_routes = improved["routes"]
                self.best_cost = sum(self.vrptw.compute_total_distance(self.best_routes))


            for col in range(self.colonies):
                self.pheromone[col] *= (1 - self.rho)

            print(f"Iteration {iteration + 1}/{self.iterations} | Best Cost: {self.best_cost:.4f} | Vehicles: {len(self.best_routes)}")

        self.best_routes = [run_2opt(self.vrptw, route) for route in self.best_routes]
        print(f"[INFO] MACS running in {'DYNAMIC' if self.problem_type.lower() == 'dynamic' else 'STATIC'} mode")
        return self.best_routes

    def run_dynamic(self):
        print("[INFO] MACS running in DYNAMIC mode")
        delta_t = self.T_wd / self.n_ts if self.T_wd else 10.0  # default step
        current_time = 0.0
        self.best_routes = []

        all_customer_ids = {n.id for n in self.vrptw.nodes if n.id != 0}

        while self.served_customers != all_customer_ids:
            available_customers = [
                node for node in self.vrptw.nodes
                if node.id != 0 and node.avail_time <= current_time and node.id not in self.served_customers
            ]

            print(f"[DYNAMIC] ⏱️ Time={current_time:.2f} | Available Customers: {[n.id for n in available_customers]}")

            if available_customers:
                self.available_customer_ids = [0] + [c.id for c in available_customers]
                self.vrptw.available_customer_ids = self.available_customer_ids

                solver = MACS(
                    self.vrptw,
                    colonies=self.colonies,
                    ants=self.ants,
                    iterations=self.iterations,
                    alpha=self.alpha,
                    beta=self.beta,
                    rho=self.rho,
                    q=self.q,
                    q0=self.q0,
                    seed=self.seed + int(current_time),
                    problem_type="static"
                )
                solver.available_customer_ids = self.available_customer_ids
                new_routes = solver.run_static()

                for route in new_routes:
                    for cid in route:
                        if cid != 0:
                            self.served_customers.add(cid)

                combined_routes = self.current_routes + new_routes
                improved = CROSS_exchange_LS(self.vrptw, {"routes": combined_routes})
                self.current_routes = improved["routes"]

            current_time += delta_t  # نزيد الزمن حتى تغطي كل العملاء

        self.best_routes = self.current_routes
        return self.best_routes

    def deposit_pheromones(self, ant, colony):
        id_to_index = self.vrptw.id_to_index
        for route in ant.routes:
            for i in range(len(route) - 1):
                a, b = route[i], route[i + 1]
                ia, ib = id_to_index[a], id_to_index[b]
                self.pheromone[colony][ia][ib] = (1 - self.rho) * self.pheromone[colony][ia][ib] + self.rho * self.tau0

    def global_pheromone_update(self, best_routes):
        id_to_index = self.vrptw.id_to_index
        L_star = self.cost_function(best_routes)
        delta_tau = 1 / L_star if L_star != 0 else 0
        for col in range(self.colonies):
            for route in best_routes:
                for i in range(len(route) - 1):
                    a, b = route[i], route[i + 1]
                    ia, ib = id_to_index[a], id_to_index[b]
                    self.pheromone[col][ia][ib] += self.rho * delta_tau

    def reduce_vehicles_VEI(self):
        routes = self.best_routes.copy()
        improved = True
        while improved:
            improved = False
            n_routes = len(routes)
            for i in range(n_routes):
                for j in range(i + 1, n_routes):
                    merged_route = self.merge_two_routes(routes[i], routes[j])
                    if merged_route and self.check_feasibility(
                        [r for k, r in enumerate(routes) if k != i and k != j] + [merged_route]):
                        routes = [r for k, r in enumerate(routes) if k != i and k != j] + [merged_route]
                        improved = True
                        break
                if improved:
                    break

        improved_solution = {"routes": routes}
        improved_solution = CROSS_exchange_LS(self.vrptw, improved_solution)
        self.best_routes = improved_solution["routes"]
        return self.best_routes

    def merge_two_routes(self, route1, route2):
        new_route = route1[:-1] + route2[1:]
        if self.check_feasibility([new_route]):
            return new_route
        return None

    def check_feasibility(self, routes):
        return check_solution_feasibility(self.vrptw, routes)
