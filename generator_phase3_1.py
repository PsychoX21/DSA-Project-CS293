#!/usr/bin/env python3
"""
generator_phase3.py

- Uses Overpass (OpenStreetMap) to fetch real geometry around a center point.
- Builds graph_phase3.json and queries_phase3.json for Phase 3 scheduling/VRP style tasks.
- Graph uses allowed road types and POIs (random assignment, at least one per node).
- Queries include pickup-delivery jobs, vehicle fleet definitions, time windows, capacities, and batch-scheduling queries.
- No expected outputs (as requested).

Outputs:
    graph_phase3.json
    queries_phase3.json

Project spec pdf (local path):
    /mnt/data/CS293 2025 Lab Project.pdf
"""
import requests, json, math, random, time
random.seed(12345)

# -------------------------
# CONFIG
# -------------------------
CENTER_LAT = 19.1330
CENTER_LON = 72.9130
RADIUS_METERS = 1200
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TIMEOUT = 120

PROJECT_PDF = "/mnt/data/CS293 2025 Lab Project.pdf"

POI_TYPES = ["restaurant", "petrol station", "hospital", "pharmacy", "hotel", "atm"]
ROAD_TYPES = ["primary", "secondary", "tertiary", "local", "expressway"]

# -------------------------
# Helpers
# -------------------------
def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    phi1 = math.radians(lat1); phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1); dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi/2)**2 + math.cos(phi1)*math.cos(phi2)*math.sin(dlam/2)**2
    return 2*R*math.asin(math.sqrt(a))

def fetch_overpass(lat, lon, radius):
    q = f"""
    [out:json][timeout:90];
    (
      way["highway"](around:{radius},{lat},{lon});
      node(around:{radius},{lat},{lon})["amenity"];
    );
    out body;
    >;
    out skel qt;
    """
    r = requests.post(OVERPASS_URL, data=q.encode('utf-8'), timeout=TIMEOUT)
    r.raise_for_status()
    return r.json()

# -------------------------
# POIs & Graph builder
# -------------------------
def assign_pois(nodes):
    for nd in nodes:
        pois = []
        pois.append(random.choice(POI_TYPES))
        if random.random() < 0.20:
            pois.append(random.choice(POI_TYPES))
        if random.random() < 0.10:
            pois.append(random.choice(POI_TYPES))
        nd['pois'] = list(set(pois))
    present = set(p for n in nodes for p in n['pois'])
    missing = [p for p in POI_TYPES if p not in present]
    for p in missing:
        nd = random.choice(nodes)
        nd['pois'].append(p)
        nd['pois'] = list(set(nd['pois']))

def build_graph(osm_json):
    elements = osm_json.get('elements', [])
    osm_nodes = {}
    ways = []
    for el in elements:
        if el.get('type') == 'node':
            osm_nodes[el['id']] = el
    for el in elements:
        if el.get('type') == 'way' and 'nodes' in el:
            ways.append(el)

    osm_to_idx = {}
    nodes = []
    for osm_id, d in osm_nodes.items():
        osm_to_idx[osm_id] = len(nodes)
        nodes.append({'id': len(nodes), 'lat': d['lat'], 'lon': d['lon'], 'pois': []})

    edges = []
    eid = 2000
    for w in ways:
        node_seq = w.get('nodes', [])
        oneway = w.get('tags', {}).get('oneway', '').lower() in ('yes','true','1')
        for i in range(len(node_seq)-1):
            a = node_seq[i]; b = node_seq[i+1]
            if a not in osm_to_idx or b not in osm_to_idx: continue
            u = osm_to_idx[a]; v = osm_to_idx[b]
            n1 = osm_nodes[a]; n2 = osm_nodes[b]
            length = round(haversine_m(n1['lat'], n1['lon'], n2['lat'], n2['lon']),3)
            road_type = random.choice(ROAD_TYPES)
            # choose reasonable average time
            if road_type == 'expressway': base_speed = random.uniform(22,30)
            elif road_type == 'primary': base_speed = random.uniform(12,22)
            elif road_type == 'secondary': base_speed = random.uniform(8,15)
            elif road_type == 'tertiary': base_speed = random.uniform(6,12)
            else: base_speed = random.uniform(4,10)
            avg_time = round(max(1.0, length/base_speed),3)
            speed_profile = [round(base_speed*random.uniform(0.8,1.15),3) for _ in range(96)]
            edges.append({'id':eid,'u':u,'v':v,'length':length,'average_time':avg_time,'speed_profile':speed_profile,'oneway':bool(oneway),'road_type':road_type})
            eid += 1

    assign_pois(nodes)
    graph = {'meta':{'id':'phase3_osm','nodes':len(nodes),'description':'Phase3 graph for scheduling/VRP','spec_pdf': PROJECT_PDF}, 'nodes':nodes, 'edges':edges}
    return graph

# -------------------------
# Build Phase 3 queries (scheduling / VRP style)
# -------------------------
def build_queries(graph):
    n = len(graph['nodes'])
    events = []
    # Fleet definition: 3 vehicles with capacities and start depots
    vehicles = []
    for vid in range(3):
        depot = graph['nodes'][random.randrange(n)]['id']
        vehicles.append({'vehicle_id': vid, 'start_node': depot, 'capacity': random.randint(10,30), 'start_time_min': 480})
    events.append({'type':'fleet','id':500,'vehicles': vehicles})

    # Generate pickup-delivery jobs (10 jobs)
    jobs = []
    for jid in range(10):
        pickup = graph['nodes'][random.randrange(n)]['id']
        drop = graph['nodes'][random.randrange(n)]['id']
        while drop == pickup:
            drop = graph['nodes'][random.randrange(n)]['id']
        demand = random.randint(1,8)
        earliest = random.randint(480,900)   # earliest pickup time (min)
        latest = earliest + random.randint(30,240)  # latest dropoff window
        jobs.append({'job_id': jid, 'pickup_node': pickup, 'drop_node': drop, 'demand': demand, 'time_window': [earliest, latest]})
    events.append({'type':'jobs','id':510,'jobs':jobs})

    # Scheduling queries: feasible routes, minimal makespan, batch grouping
    events.append({'type':'schedule_query','id':521,'query':'compute_feasible_routes','params':{'objective':'min_makespan'}})
    events.append({'type':'schedule_query','id':522,'query':'compute_batched_jobs','params':{'batch_size':3}})
    # ask for assignment suggestions (no expected output here)
    events.append({'type':'analysis','id':530,'query':'heatmap_poi_density','params':{}})
    # KNN / nearest depot queries
    events.append({'type':'knn','id':540,'poi':'hotel','query_point':{'lat':graph['nodes'][0]['lat'],'lon':graph['nodes'][0]['lon']},'k':5,'metric':'euclidean'})

    queries = {'meta':{'id':'qset_phase3'}, 'events': events}
    return queries

# -------------------------
# Main: save graph & queries
# -------------------------
def main():
    print("Fetching OSM (Overpass)...")
    osm = fetch_overpass(CENTER_LAT, CENTER_LON, RADIUS_METERS)
    print("Building graph_phase3.json ...")
    graph = build_graph(osm)
    with open('graph_phase3.json','w',encoding='utf-8') as f: json.dump(graph,f,indent=2)
    print(f"Nodes: {len(graph['nodes'])}, Edges: {len(graph['edges'])}")

    print("Building queries_phase3.json ...")
    queries = build_queries(graph)
    with open('queries_phase3.json','w',encoding='utf-8') as f: json.dump(queries,f,indent=2)

    print("Done. Files created: graph_phase3.json, queries_phase3.json")
    print("Project spec:", PROJECT_PDF)

if __name__=='__main__':
    main()
