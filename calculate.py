import random
from scipy.spatial import distance

def two_opt_feasibility(vrptw, route):

    time = 0
    load = 0

    for i in range(0, len(route)-1):

        if time + vrptw.distances[route[i]][route[i+1]] > vrptw.time_windows[route[i+1]][1]:
            return False
        else:

            time = max(time + vrptw.distances[route[i]][route[i+1]] + vrptw.service_times[route[i+1]],
                       vrptw.time_windows[route[i+1]][0] + vrptw.service_times[route[i+1]])

            load = load + vrptw.demands[route[i+1]]

    if load > vrptw.vehicle_capacity:
        return False

    return True


def check_solution_feasibility(vrptw, routes):

    visited = []
    for route in routes:
        for city in route:
            visited.append(city)

    if list(set(vrptw.ids) - set(visited)):
        return False


    for route in routes:

        time = 0
        load = 0

        for i in range(0, len(route)-1):
            if time + vrptw.distances[route[i]][route[i+1]] > vrptw.time_windows[route[i+1]][1]:
                return False
            else:
                time = max(time + vrptw.distances[route[i]][route[i+1]] + vrptw.service_times[i+1],
                           vrptw.time_windows[route[i+1]][0] + vrptw.service_times[route[i+1]])
                load = load + vrptw.demands[route[i+1]]

        if load > vrptw.vehicle_capacity:
            return False

    return True


def check_feasibility_prime(vrptw, route, Xi_Xpi, d_table):

    if (Xi_Xpi[0] >= 0):
        time = d_table[route[Xi_Xpi[0]]][route[Xi_Xpi[1]]]["time_b"]
        load = d_table[route[Xi_Xpi[0]]][route[Xi_Xpi[1]]]["load_b"]
    else:
        time = 0
        load = 0

    for i in range(Xi_Xpi[1], len(route)-1):
        if time + vrptw.distances[route[i]][route[i + 1]] > vrptw.time_windows[route[i + 1]][1]:
            return False
        else:
            time = max(time + vrptw.distances[route[i]][route[i + 1]] + vrptw.service_times[route[i + 1]],
                       vrptw.time_windows[route[i + 1]][0] + vrptw.service_times[route[i + 1]])
            load = load + vrptw.demands[route[i + 1]]
    # print("LOAD:", load," (ROUTE", route, ")")
    if load > vrptw.vehicle_capacity:
        return False

    return True


def check_feasibility_bis(vrptw, last_y2, d_table, edges, first, second):
    is_feasible = True
    if last_y2 is None:
        last_y2 = {"index": 0, "time": 0, "load": 0}

        load = 0
        time = 0


        load += d_table[first[edges["X1"]]][first[edges["X1"]+1]]["load_a"]
        load += d_table[second[edges["Y2"]]][second[edges["Y2"]+1]]["load_a"] - d_table[second[edges["X2"]]][second[edges["X2"]+1]]["load_a"]

        last_y2["load"] = load

        load += d_table[first[edges["Y1"]]][first[edges["Y1"]+1]]["load_to_go_a"]

        if load > vrptw.vehicle_capacity:
            is_feasible = False

        if is_feasible:
            time += d_table[first[edges["X1"]]][first[edges["X1"]+1]]["time_a"] + \
                    vrptw.distances[first[edges["X1"]]][second[edges["X2"]+1]]

            if time > vrptw.time_windows[second[edges["X2"]+1]][1]:
                is_feasible = False
            else:
                time = max(time, vrptw.time_windows[second[edges["X2"]+1]][0]) + vrptw.service_times[second[edges["X2"]+1]]

                last_y2["time"] = time

                time += vrptw.distances[second[edges["Y2"]]][first[edges["Y1"]+1]]
                if time > vrptw.time_windows[first[edges["Y1"]+1]][0] + \
                        d_table[first[edges["Y1"]]][first[edges["Y1"]+1]]["lateness"]:

                    is_feasible = False

            last_y2["index"] = edges["Y2"]

    else:


        time = last_y2["time"]
        load = last_y2["load"]
        index = last_y2["index"]


        load += vrptw.demands[second[index+1]]

        last_y2["load"] = load

        load += d_table[first[edges["Y1"]]][first[edges["Y1"]+1]]["load_to_go_a"]

        if load > vrptw.vehicle_capacity:
            is_feasible = False

        if is_feasible:

            time += vrptw.distances[second[index]][second[edges["Y2"]]]

            if time > vrptw.time_windows[second[edges["Y2"]]][1]:
                is_feasible = False
            else:
                time = max(time, vrptw.time_windows[second[edges["Y2"]]][0]) + vrptw.service_times[second[edges["Y2"]]]



                last_y2["time"] = time

                time += vrptw.distances[second[edges["Y2"]]][first[edges["Y1"]+1]]

                if time > vrptw.time_windows[first[edges["Y1"]+1]][0] + \
                        d_table[first[edges["Y1"]]][first[edges["Y1"]+1]]["lateness"]:
                    is_feasible = False

            last_y2["index"] = edges["Y2"]

    return is_feasible, last_y2


def check_feasibility_bis_x(vrptw, edges, d_table, first, second):

    feasible = True

    load = 0
    time = 0

    load += d_table[first[edges["X1"]]][first[edges["X1"]+1]]["load_a"]
    load += d_table[second[edges["Y2"]]][second[edges["Y2"] + 1]]["load_to_go_a"]

    if load > vrptw.vehicle_capacity:
        feasible = False

    if feasible:
        time = d_table[first[edges["X1"]]][first[edges["X1"]+1]]["time_a"]
        time += vrptw.distances[first[edges["X1"]]][second[edges["Y2"] + 1]]

        if time > vrptw.time_windows[second[edges["Y2"] + 1]][0] + \
                d_table[second[edges["Y2"]]][second[edges["Y2"] + 1]]["lateness"]:
            feasible = False

    return feasible


def update_auxiliary_table(vrptw, routes, t):

    if t is None:
        t = []

        t = [[{} for i in range(0, vrptw.size)] for j in range(0, vrptw.size)]

    for route in routes:
        time_a = 0
        time_b = 0

        load_a = 0
        load_b = 0

        for i in range(0, len(route) - 1):
            start = route[i]
            stop = route[i + 1]

            # time and load
            if start == 0:
                time_a = 0
            else:
                time_a = max(time_a + vrptw.distances[route[i - 1]][start], vrptw.time_windows[start][0]) + \
                         vrptw.service_times[start]
            time_b = max(time_b + vrptw.distances[start][stop], vrptw.time_windows[stop][0]) + vrptw.service_times[stop]
            load_a = load_a + vrptw.demands[start]
            load_b = load_b + vrptw.demands[stop]
            t[start][stop] = {"time_a": time_a, "time_b": time_b, "load_a": load_a, "load_b": load_b}


            route_latenesses = []

            windows = vrptw.time_windows
            services = vrptw.service_times
            distances = vrptw.distances

            r = route

            l_time = 0
            basic_lateness = 0

            l_time = windows[r[i + 1]][1]  # 15
            basic_lateness = windows[r[i + 1]][1] - windows[r[i + 1]][0]

            route_latenesses.append(basic_lateness)  # (1, 5)

            for j in range(i + 1, len(route) - 1):
                l_time += services[r[j]] + distances[r[j]][r[j + 1]]

                route_latenesses.append(basic_lateness + (windows[r[j + 1]][1] - l_time))

            t[start][stop]["lateness"] = min(route_latenesses)



        load_to_go_a = 0
        load_to_go_b = 0

        t[route[len(route) - 2]][route[len(route) - 1]]["load_to_go_a"] = 0
        t[route[len(route) - 2]][route[len(route) - 1]]["load_to_go_b"] = 0

        for i in reversed(range(0, len(route) - 2)):
            start = route[i]
            stop = route[i + 1]

            # "load to go" (how much more load do we need to finish this road from given city)
            load_to_go_a = load_to_go_a + vrptw.demands[route[i + 1]]

            load_to_go_b = load_to_go_b + vrptw.demands[route[i + 2]]

            t[start][stop]["load_to_go_a"] = load_to_go_a
            t[start][stop]["load_to_go_b"] = load_to_go_b

    return t

def routes_length(vrptw, routes):
    length = 0
    for route in routes:
        for i in range(0, len(route)-1):
            length += vrptw.distances[route[i]][route[i+1]]

    return round(length, 2) # int(length*(10**2))/(10.**2)


def run_2opt(vrptw, route):

    def swap_2opt(route, i, k):
        assert i >= 0 and i < (len(route) - 1)
        assert k > i and k < len(route)
        new_route = route[0:i]
        new_route.extend(reversed(route[i:k + 1]))
        new_route.extend(route[k + 1:])
        assert len(new_route) == len(route)
        return new_route
    improvement = True
    best_route = route
    best_distance = routes_length(vrptw, [route])
    while improvement:
        improvement = False
        for i in range(1, len(best_route)):
            for k in range(i+1, min(i+5, len(best_route))-1):
                new_route = swap_2opt(best_route, i, k)
                new_distance = routes_length(vrptw, [new_route])
                if new_distance < best_distance and two_opt_feasibility(vrptw, new_route):
                    best_distance = new_distance
                    best_route = new_route
                    improvement = True
                    break #improvement found, return to the top of the while loop
            if improvement:
                break
    assert len(best_route) == len(route)
    return best_route


def calculate_center_of_mass(vrptw, solution):
    sum_of_x = 0
    sum_of_y = 0

    for i in range(len(solution)-1):

        sum_of_x += vrptw.coordinates[solution[i]][0]
        sum_of_y += vrptw.coordinates[solution[i]][1]

    center_of_mass = (sum_of_x/len(solution), sum_of_y/len(solution))

    return center_of_mass


def CROSS_exchange_LS(vrptw, solution, rng=None):
    if rng is None:
        rng = random.Random(42)  # تأمين في حال لم يتم تمرير rng

    shuffled_ids = list(range(len(solution["routes"]) - 1))  # ➔ تعريف الشفلد ايدس
    rng.shuffle(shuffled_ids)  # ➔ خلط باستخدام rng


    def calculate_delta(X1, X1p, X2, X2p, Y1, Y1p, Y2, Y2p) :

        dist = vrptw.distances

        if X1 == Y1:
            if X2 == Y2:
                delta = dist[X1][X2p] + dist[X2][X1p] - \
                    (dist[X1][X1p] + dist[X2][X2p])
            else:
                delta = dist[X2][Y2p] + dist[X1][X2p] + dist[Y2][Y1p] - \
                        (dist[X2][X2p] + dist[Y2][Y2p] + dist[X1][X1p])

        else:
            if X2 == Y2:
                delta = dist[X1][Y1p] + dist[X2][X1p] + dist[Y1][Y2p] - \
                        (dist[X1][X1p] + dist[Y1][Y1p] + dist[X2][X2p])
            else:
                delta = dist[X1][X2p] + dist[Y2][Y1p] + dist[X2][X1p] + dist[Y1][Y2p] - \
                        (dist[X1][X1p] + dist[Y1][Y1p] + dist[X2][X2p] + dist[Y2][Y2p])

        return delta

    def swap_edges(route1, route2, X1pi, X2pi, Y1pi, Y2pi):

        temp_r1 = []
        temp_r2 = []

        temp_r1 += route1[:X1pi]
        temp_r1 += route2[X2pi:Y2pi]
        temp_r1 += route1[Y1pi:]

        temp_r2 += route2[:X2pi]
        temp_r2 += route1[X1pi:Y1pi]
        temp_r2 += route2[Y2pi:]

        return temp_r1, temp_r2

    def local_search_single(first_route, second_route, d_table):


        first_best = first_route
        second_best = second_route

        global best_delta
        best_delta = 0

        for X1_index, X1 in enumerate(first_route[:-1]):
            X1p = first_route[X1_index + 1]
            dlugosci_X2 = []
            for X2_index, X2 in enumerate(second_route[:-1]):
                X2p = second_route[X2_index + 1]
                best_X2 = 999999999999
                for Y1_index, Y1 in enumerate(first_route[X1_index:-1], X1_index):
                    Y1p = first_route[Y1_index + 1]
                    last_y2 = None

                    dlugosci_Y2 = []

                    if Y1_index >= X1_index+6:
                        break

                    for Y2_index, Y2 in enumerate(second_route[X2_index:-1], X2_index):
                        Y2p = second_route[Y2_index + 1]

                        edges = {"X1": X1_index, "Y1": Y1_index, "X2": X2_index, "Y2": Y2_index}

                        if Y2_index >= X2_index+6:
                            break

                        if X1_index == Y1_index and X2_index == Y2_index:

                            if check_feasibility_bis_x(vrptw, edges, d_table, first_route, second_route) is False:
                                break
                            else:
                                is_feasible = True

                        elif X2_index != Y2_index:

                            if last_y2 is None:

                                is_feasible, last_y2 = check_feasibility_bis(vrptw=vrptw, last_y2=None, d_table=d_table, edges=edges, first=first_route, second=second_route)

                            else:

                                is_feasible, last_y2 = check_feasibility_bis(vrptw=vrptw, last_y2=last_y2, d_table=d_table, edges=edges, first=first_route, second=second_route)

                        else:
                            is_feasible = True


                        if not is_feasible:
                            break

                        delta = calculate_delta(X1, X1p, X2, X2p, Y1, Y1p, Y2, Y2p)


                        if delta < best_X2:
                            best_X2 = delta

                        if delta < best_delta:

                            if X1_index == Y1_index and X2_index == Y2_index:

                                temp = first_route[:X1_index + 1] + second_route[Y2_index + 1:]
                                temp_second = second_route[:X2_index + 1] + first_route[Y1_index + 1:]
                                temp_first = temp

                            else:

                                temp_first, temp_second = swap_edges(first_route, second_route, X1_index + 1,
                                                                     X2_index + 1,
                                                                     Y1_index + 1, Y2_index + 1)


                            if check_feasibility_prime(vrptw, temp_second, (X2_index - 1, X2_index), d_table):

                                best_delta = delta

                                first_best = temp_first

                                second_best = temp_second


        first_best = run_2opt(vrptw, first_best)
        second_best = run_2opt(vrptw, second_best)

        return first_best, second_best, best_delta
    def update_solution(solution_to_update):

        updated_solution = {"length": 0,
                            "vehicles": 0,
                            "routes": list(filter(([0, 0]).__ne__, solution_to_update["routes"]))}
        updated_solution["length"] = routes_length(vrptw, solution_to_update["routes"])
        updated_solution["vehicles"] = len(updated_solution["routes"])
        return updated_solution
    shuffled_ids = list(range(len(solution["routes"]) - 1))
    random.shuffle(shuffled_ids)
    departure_table = update_auxiliary_table(vrptw, solution["routes"], None)
    for i in shuffled_ids:
        solutions = []
        for j in range(i+1, len(solution["routes"])):

            if solution["routes"][i] is not [0, 0] and solution["routes"][j] is not [0, 0]:
                solutions.append((i, j, local_search_single(solution["routes"][i], solution["routes"][j], departure_table)))

        best = min(solutions, key=lambda item: item[2][2])
        solution["routes"][best[0]] = best[2][0]
        solution["routes"][best[1]] = best[2][1]
        departure_table = update_auxiliary_table(vrptw, [solution["routes"][best[0]], solution["routes"][best[1]]], departure_table)
    return update_solution(solution)

