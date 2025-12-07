import json
import math
import random

def generate_grid_graph(rows, cols):
    """Generate a grid graph with nodes and edges"""
    nodes = []
    edges = []
    edge_id = 1000
    
    pois_list = ["restaurant", "petrol station", "hospital", "pharmacy", "hotel", "atm"]
    
    # Create nodes
    node_id = 0
    for i in range(rows):
        for j in range(cols):
            nodes.append({
                "id": node_id,
                "lat": float(i),
                "lon": float(j),
                "pois": [random.choice(pois_list)]
            })
            node_id += 1
    
    # Create edges (grid connections)
    for i in range(rows):
        for j in range(cols):
            current = i * cols + j
            
            # Connect to right neighbor
            if j < cols - 1:
                right = i * cols + (j + 1)
                edges.append({
                    "id": edge_id,
                    "u": current,
                    "v": right,
                    "length": 100.0,
                    "average_time": 10.0,
                    "oneway": False,
                    "road_type": "local",
                    "speed_profile": []
                })
                edge_id += 1
            
            # Connect to bottom neighbor
            if i < rows - 1:
                bottom = (i + 1) * cols + j
                edges.append({
                    "id": edge_id,
                    "u": current,
                    "v": bottom,
                    "length": 100.0,
                    "average_time": 10.0,
                    "oneway": False,
                    "road_type": "local",
                    "speed_profile": []
                })
                edge_id += 1
    
    return nodes, edges

def manhattan_distance(n1, n2, cols):
    """Calculate Manhattan distance between two nodes in a grid"""
    r1, c1 = n1 // cols, n1 % cols
    r2, c2 = n2 // cols, n2 % cols
    return abs(r1 - r2) + abs(c1 - c2)

def calculate_expected_output(orders, depot, cols, time_per_edge=10.0):
    """Calculate expected output for single driver case"""
    # Simple greedy: pick orders in order, calculate times
    total_time = 0.0
    current_pos = depot
    current_time = 0.0
    
    for order in orders:
        # Travel to pickup
        pickup_dist = manhattan_distance(current_pos, order["pickup"], cols)
        current_time += pickup_dist * time_per_edge
        
        # Wait if necessary (ready_time)
        if "ready_time" in order and current_time < order["ready_time"]:
            current_time = order["ready_time"]
        
        current_pos = order["pickup"]
        
        # Travel to dropoff
        dropoff_dist = manhattan_distance(current_pos, order["dropoff"], cols)
        current_time += dropoff_dist * time_per_edge
        current_pos = order["dropoff"]
        
        # Add to total (weighted by priority)
        priority = order.get("priority", 1.0)
        total_time += current_time * priority
    
    return total_time

# Test Case 1: Simple single driver, two orders
def test_case_1():
    graph = {
        "meta": {
            "id": "phase3_test1_simple",
            "nodes": 9,
            "description": "3x3 grid with 2 orders, 1 driver"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(3, 3)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 1, "dropoff": 7, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 2, "pickup": 2, "dropoff": 6, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 1,
            "depot_node": 0
        }
    }
    
    # Expected: 0->1 (10), 1->7 (20), 7->2 (20), 2->6 (10)
    # Order 1 delivered at 30, Order 2 delivered at 60
    # Total = 30 + 60 = 90
    
    expected = {
        "assignments": [
            {
                "driver_id": 0,
                "order_ids": [1, 2],
                "route": [0, 1, 4, 7, 8, 5, 2, 1, 4, 5, 6]
            }
        ],
        "metrics": {
            "total_delivery_time_s": 90.0,
            "note": "Approximate - actual algorithm may find better route"
        }
    }
    
    return graph, query, expected

# Test Case 2: Multiple drivers
def test_case_2():
    graph = {
        "meta": {
            "id": "phase3_test2_multi_driver",
            "nodes": 16,
            "description": "4x4 grid with 4 orders, 2 drivers"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(4, 4)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 1, "dropoff": 14, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 2, "pickup": 2, "dropoff": 13, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 3, "pickup": 4, "dropoff": 11, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 4, "pickup": 8, "dropoff": 7, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 2,
            "depot_node": 0
        }
    }
    
    expected = {
        "assignments": [
            {
                "driver_id": 0,
                "order_ids": [1, 2],
                "route": "algorithm_dependent"
            },
            {
                "driver_id": 1,
                "order_ids": [3, 4],
                "route": "algorithm_dependent"
            }
        ],
        "metrics": {
            "total_delivery_time_s": "varies",
            "note": "Optimal assignment depends on algorithm"
        }
    }
    
    return graph, query, expected

# Test Case 3: Priority orders
def test_case_3():
    graph = {
        "meta": {
            "id": "phase3_test3_priority",
            "nodes": 9,
            "description": "3x3 grid with priority orders"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(3, 3)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 1, "dropoff": 7, "priority": 2.0, "ready_time": 0.0},
            {"order_id": 2, "pickup": 2, "dropoff": 6, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 1,
            "depot_node": 0
        }
    }
    
    # High priority order should be delivered first
    # 0->1 (10), 1->7 (20), delivery at 30, weighted = 30*2 = 60
    # 7->2 (20), 2->6 (10), delivery at 60, weighted = 60*1 = 60
    # Total = 120
    
    expected = {
        "assignments": [
            {
                "driver_id": 0,
                "order_ids": [1, 2],
                "route": "algorithm_dependent"
            }
        ],
        "metrics": {
            "total_delivery_time_s": 120.0,
            "note": "High priority order weighted 2x"
        }
    }
    
    return graph, query, expected

# Test Case 4: Ready time constraints
def test_case_4():
    graph = {
        "meta": {
            "id": "phase3_test4_ready_time",
            "nodes": 9,
            "description": "3x3 grid with ready time constraints"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(3, 3)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 1, "dropoff": 7, "priority": 1.0, "ready_time": 50.0},
            {"order_id": 2, "pickup": 2, "dropoff": 6, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 1,
            "depot_node": 0
        }
    }
    
    expected = {
        "assignments": [
            {
                "driver_id": 0,
                "order_ids": [2, 1],
                "route": "algorithm_dependent"
            }
        ],
        "metrics": {
            "total_delivery_time_s": "varies",
            "note": "Order 1 has ready_time=50, driver must wait"
        }
    }
    
    return graph, query, expected

# Test Case 5: Complex scenario
def test_case_5():
    graph = {
        "meta": {
            "id": "phase3_test5_complex",
            "nodes": 25,
            "description": "5x5 grid with 8 orders, 3 drivers"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(5, 5)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 1, "dropoff": 23, "priority": 1.5, "ready_time": 0.0},
            {"order_id": 2, "pickup": 3, "dropoff": 21, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 3, "pickup": 5, "dropoff": 19, "priority": 2.0, "ready_time": 0.0},
            {"order_id": 4, "pickup": 7, "dropoff": 17, "priority": 1.0, "ready_time": 20.0},
            {"order_id": 5, "pickup": 9, "dropoff": 15, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 6, "pickup": 2, "dropoff": 22, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 7, "pickup": 4, "dropoff": 20, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 8, "pickup": 6, "dropoff": 18, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 3,
            "depot_node": 0
        }
    }
    
    expected = {
        "assignments": "algorithm_dependent",
        "metrics": {
            "total_delivery_time_s": "varies",
            "note": "Complex optimization problem with multiple drivers and priorities"
        }
    }
    
    return graph, query, expected

# Test Case 6: Depot pickup scenario
def test_case_6():
    graph = {
        "meta": {
            "id": "phase3_test6_depot_pickup",
            "nodes": 9,
            "description": "3x3 grid with orders starting from depot"
        },
        "nodes": [],
        "edges": []
    }
    
    nodes, edges = generate_grid_graph(3, 3)
    graph["nodes"] = nodes
    graph["edges"] = edges
    
    query = {
        "orders": [
            {"order_id": 1, "pickup": 0, "dropoff": 8, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 2, "pickup": 0, "dropoff": 6, "priority": 1.0, "ready_time": 0.0},
            {"order_id": 3, "pickup": 1, "dropoff": 7, "priority": 1.0, "ready_time": 0.0}
        ],
        "fleet": {
            "num_delievery_guys": 1,
            "depot_node": 0
        }
    }
    
    # Orders 1 and 2 pickup from depot at time 0
    # Optimal route: 0->6 (20), 6->8 (10), 8->7 (10), 7->1 (20), back
    # Order 2 delivered at 20, Order 1 at 30, Order 3 at 60
    # Total = 20 + 30 + 60 = 110
    
    expected = {
        "assignments": [
            {
                "driver_id": 0,
                "order_ids": [1, 2, 3],
                "route": "algorithm_dependent"
            }
        ],
        "metrics": {
            "total_delivery_time_s": 110.0,
            "note": "Two orders pickup from depot, one from another location"
        }
    }
    
    return graph, query, expected

# Generate all test cases
def generate_all_tests():
    tests = [
        ("test1_simple", test_case_1()),
        ("test2_multi_driver", test_case_2()),
        ("test3_priority", test_case_3()),
        ("test4_ready_time", test_case_4()),
        ("test5_complex", test_case_5()),
        ("test6_depot_pickup", test_case_6())
    ]
    
    for name, (graph, query, expected) in tests:
        with open(f"phase3_{name}_graph.json", "w") as f:
            json.dump(graph, f, indent=2)
        
        with open(f"phase3_{name}_query.json", "w") as f:
            json.dump(query, f, indent=2)
        
        with open(f"phase3_{name}_expected.json", "w") as f:
            json.dump(expected, f, indent=2)
        
        print(f"Generated {name}")

if __name__ == "__main__":
    generate_all_tests()
    print("\nAll test cases generated!")
    print("\nTest Case Summary:")
    print("1. Simple: 2 orders, 1 driver, basic scenario")
    print("2. Multi-driver: 4 orders, 2 drivers, load balancing")
    print("3. Priority: Different priority weights on orders")
    print("4. Ready time: Time constraints on pickups")
    print("5. Complex: 8 orders, 3 drivers, mixed priorities")
    print("6. Depot pickup: Multiple orders starting from depot")