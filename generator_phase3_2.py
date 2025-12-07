import json
import random
import math

def generate_city_graph(grid_size=20, connectivity=1.5):
    """
    Generate a realistic city-like graph
    grid_size: size of the base grid (e.g., 20 means 20x20 = 400 nodes)
    connectivity: factor to add extra edges (1.0 = just grid, higher = more connections)
    """
    nodes = []
    edges = []
    edge_id = 10000
    
    pois_list = ["restaurant", "petrol station", "hospital", "pharmacy", "hotel", "atm"]
    road_types = ["local", "secondary", "primary", "tertiary"]
    
    # Create grid nodes
    node_id = 0
    for i in range(grid_size):
        for j in range(grid_size):
            # Add some randomness to positions for more realistic layout
            lat = float(i) + random.uniform(-0.2, 0.2)
            lon = float(j) + random.uniform(-0.2, 0.2)
            
            nodes.append({
                "id": node_id,
                "lat": lat,
                "lon": lon,
                "pois": random.sample(pois_list, k=random.randint(0, 2))
            })
            node_id += 1
    
    # Create grid edges (horizontal and vertical connections)
    for i in range(grid_size):
        for j in range(grid_size):
            current = i * grid_size + j
            
            # Connect to right neighbor
            if j < grid_size - 1:
                right = i * grid_size + (j + 1)
                distance = 100.0 + random.uniform(-20, 20)
                avg_time = distance / random.uniform(8, 15)  # varying speeds
                
                edges.append({
                    "id": edge_id,
                    "u": current,
                    "v": right,
                    "length": round(distance, 2),
                    "average_time": round(avg_time, 2),
                    "oneway": False,
                    "road_type": random.choice(road_types),
                    "speed_profile": []
                })
                edge_id += 1
            
            # Connect to bottom neighbor
            if i < grid_size - 1:
                bottom = (i + 1) * grid_size + j
                distance = 100.0 + random.uniform(-20, 20)
                avg_time = distance / random.uniform(8, 15)
                
                edges.append({
                    "id": edge_id,
                    "u": current,
                    "v": bottom,
                    "length": round(distance, 2),
                    "average_time": round(avg_time, 2),
                    "oneway": False,
                    "road_type": random.choice(road_types),
                    "speed_profile": []
                })
                edge_id += 1
    
    # Add diagonal and random connections for more realistic network
    num_extra_edges = int((grid_size * grid_size) * connectivity)
    for _ in range(num_extra_edges):
        u = random.randint(0, grid_size * grid_size - 1)
        
        # Connect to nearby nodes (within 3-5 hops)
        u_i, u_j = u // grid_size, u % grid_size
        
        offset_i = random.randint(-4, 4)
        offset_j = random.randint(-4, 4)
        
        v_i = u_i + offset_i
        v_j = u_j + offset_j
        
        if 0 <= v_i < grid_size and 0 <= v_j < grid_size:
            v = v_i * grid_size + v_j
            
            if u != v:
                # Check if edge already exists
                edge_exists = any(
                    (e["u"] == u and e["v"] == v) or (e["u"] == v and e["v"] == u)
                    for e in edges
                )
                
                if not edge_exists:
                    euclidean_dist = math.sqrt(
                        (nodes[u]["lat"] - nodes[v]["lat"]) ** 2 +
                        (nodes[u]["lon"] - nodes[v]["lon"]) ** 2
                    )
                    distance = euclidean_dist * 100.0
                    avg_time = distance / random.uniform(10, 20)  # faster for shortcuts
                    
                    edges.append({
                        "id": edge_id,
                        "u": u,
                        "v": v,
                        "length": round(distance, 2),
                        "average_time": round(avg_time, 2),
                        "oneway": False,
                        "road_type": random.choice(road_types),
                        "speed_profile": []
                    })
                    edge_id += 1
    
    return nodes, edges

def generate_orders(num_orders, num_nodes, depot, seed=42):
    """Generate random orders"""
    random.seed(seed)
    orders = []
    
    for i in range(1, num_orders + 1):
        pickup = random.randint(0, num_nodes - 1)
        dropoff = random.randint(0, num_nodes - 1)
        
        # Ensure pickup != dropoff
        while dropoff == pickup:
            dropoff = random.randint(0, num_nodes - 1)
        
        orders.append({
            "order_id": i,
            "pickup": pickup,
            "dropoff": dropoff
        })
    
    return orders

# Test Case 1: Medium Size (400 nodes, ~20 orders, 3 drivers)
def generate_test_medium():
    print("Generating medium test case (400 nodes)...")
    grid_size = 20
    nodes, edges = generate_city_graph(grid_size=grid_size, connectivity=1.2)
    
    graph = {
        "meta": {
            "id": "phase3_medium_city",
            "nodes": len(nodes),
            "description": f"{grid_size}x{grid_size} city grid with {len(edges)} edges"
        },
        "nodes": nodes,
        "edges": edges
    }
    
    num_orders = 20
    num_drivers = 3
    depot = 0
    
    query = {
        "orders": generate_orders(num_orders, len(nodes), depot),
        "fleet": {
            "num_delievery_guys": num_drivers,
            "depot_node": depot
        }
    }
    
    return graph, query

# Test Case 2: Large Size (1600 nodes, ~50 orders, 5 drivers)
def generate_test_large():
    print("Generating large test case (1600 nodes)...")
    grid_size = 40
    nodes, edges = generate_city_graph(grid_size=grid_size, connectivity=1.0)
    
    graph = {
        "meta": {
            "id": "phase3_large_city",
            "nodes": len(nodes),
            "description": f"{grid_size}x{grid_size} city grid with {len(edges)} edges"
        },
        "nodes": nodes,
        "edges": edges
    }
    
    num_orders = 50
    num_drivers = 5
    depot = random.randint(len(nodes)//4, len(nodes)//2)  # Depot near center
    
    query = {
        "orders": generate_orders(num_orders, len(nodes), depot, seed=123),
        "fleet": {
            "num_delievery_guys": num_drivers,
            "depot_node": depot
        }
    }
    
    return graph, query

# Test Case 3: Very Large Size (2500 nodes, ~100 orders, 10 drivers)
def generate_test_very_large():
    print("Generating very large test case (2500 nodes)...")
    grid_size = 50
    nodes, edges = generate_city_graph(grid_size=grid_size, connectivity=0.8)
    
    graph = {
        "meta": {
            "id": "phase3_very_large_city",
            "nodes": len(nodes),
            "description": f"{grid_size}x{grid_size} city grid with {len(edges)} edges"
        },
        "nodes": nodes,
        "edges": edges
    }
    
    num_orders = 100
    num_drivers = 10
    depot = grid_size * (grid_size // 2) + (grid_size // 2)  # Center of grid
    
    query = {
        "orders": generate_orders(num_orders, len(nodes), depot, seed=456),
        "fleet": {
            "num_delievery_guys": num_drivers,
            "depot_node": depot
        }
    }
    
    return graph, query

# Test Case 4: Sparse orders (900 nodes, 10 orders, 2 drivers)
def generate_test_sparse():
    print("Generating sparse orders test case (900 nodes)...")
    grid_size = 30
    nodes, edges = generate_city_graph(grid_size=grid_size, connectivity=1.0)
    
    graph = {
        "meta": {
            "id": "phase3_sparse_orders",
            "nodes": len(nodes),
            "description": f"{grid_size}x{grid_size} city grid with few orders"
        },
        "nodes": nodes,
        "edges": edges
    }
    
    num_orders = 10
    num_drivers = 2
    depot = 0
    
    query = {
        "orders": generate_orders(num_orders, len(nodes), depot, seed=789),
        "fleet": {
            "num_delievery_guys": num_drivers,
            "depot_node": depot
        }
    }
    
    return graph, query

# Test Case 5: Dense orders (625 nodes, 80 orders, 8 drivers)
def generate_test_dense():
    print("Generating dense orders test case (625 nodes)...")
    grid_size = 25
    nodes, edges = generate_city_graph(grid_size=grid_size, connectivity=1.5)
    
    graph = {
        "meta": {
            "id": "phase3_dense_orders",
            "nodes": len(nodes),
            "description": f"{grid_size}x{grid_size} city grid with many orders"
        },
        "nodes": nodes,
        "edges": edges
    }
    
    num_orders = 80
    num_drivers = 8
    depot = grid_size * (grid_size // 2) + (grid_size // 2)
    
    query = {
        "orders": generate_orders(num_orders, len(nodes), depot, seed=999),
        "fleet": {
            "num_delievery_guys": num_drivers,
            "depot_node": depot
        }
    }
    
    return graph, query

def save_test_case(name, graph, query):
    """Save test case to JSON files"""
    with open(f"phase3_{name}_graph.json", "w") as f:
        json.dump(graph, f, indent=2)
    
    with open(f"phase3_{name}_query.json", "w") as f:
        json.dump(query, f, indent=2)
    
    print(f"✓ Saved {name}: {graph['meta']['nodes']} nodes, {len(graph['edges'])} edges, "
          f"{len(query['orders'])} orders, {query['fleet']['num_delievery_guys']} drivers")

def main():
    print("=" * 60)
    print("Phase 3 Large Test Case Generator")
    print("=" * 60)
    print()
    
    # Generate all test cases
    test_cases = [
        ("medium", generate_test_medium()),
        ("large", generate_test_large()),
        ("very_large", generate_test_very_large()),
        ("sparse", generate_test_sparse()),
        ("dense", generate_test_dense())
    ]
    
    for name, (graph, query) in test_cases:
        save_test_case(name, graph, query)
    
    print()
    print("=" * 60)
    print("All test cases generated successfully!")
    print("=" * 60)
    print()
    print("Test Case Summary:")
    print("-" * 60)
    print("1. Medium:     400 nodes,  20 orders,  3 drivers")
    print("2. Large:     1600 nodes,  50 orders,  5 drivers")
    print("3. Very Large: 2500 nodes, 100 orders, 10 drivers")
    print("4. Sparse:     900 nodes,  10 orders,  2 drivers")
    print("5. Dense:      625 nodes,  80 orders,  8 drivers")
    print("-" * 60)
    print()
    print("Notes:")
    print("- All orders have default priority (1.0) and ready_time (0.0)")
    print("- Orders are randomly distributed across the graph")
    print("- Graphs include diagonal/shortcut edges for realism")
    print("- Edge times vary based on simulated traffic conditions")
    print()

if __name__ == "__main__":
    main()