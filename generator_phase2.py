#!/usr/bin/env python3
"""
generator_phase2.py

- Uses Overpass (OpenStreetMap) to fetch real geometry (nodes & ways).
- Builds graph_phase2.json with:
    - nodes: id, lat, lon, pois
    - edges: id, u, v, length, average_time, speed_profile (96 slots), oneway, road_type
    - each edge has a 96-slot time-of-day speed_profile (m/s) to simulate daily variation
- Builds queries_phase2.json including:
    - time-dependent shortest path queries (time-of-day)
    - reachability within travel-time window queries
    - dynamic events (temporary closures, speed reductions at certain time ranges)
    - KNN (euclidean + time-dependent shortest-path)
- Does NOT produce expected outputs (Phase 2 tasks are heavier). If you want expected output for a subset, I can produce that later.

Outputs:
    graph_phase2.json
    queries_phase2.json

Project spec pdf (local path):
    /mnt/data/CS293 2025 Lab Project.pdf
"""
import requests, json, math, random, time
from collections import defaultdict
import heapq

random.seed(12345)

# -------------------------
# CONFIG
# -------------------------
CENTER_LAT = 19.1330
CENTER_LON = 72.9130
RADIUS_METERS = 900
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
# POI assignment (per your rule)
# -------------------------
def assign_pois_to_nodes(nodes):
    # Each node gets 1 random POI, plus optional extras:
    for nd in nodes:
        pois = []
        pois.append(random.choice(POI_TYPES))
        if random.random() < 0.20:
            pois.append(random.choice(POI_TYPES))
        if random.random() < 0.10:
            pois.append(random.choice(POI_TYPES))
        nd['pois'] = list(set(pois))
    # ensure each POI type appears at least once
    present = set(p for n in nodes for p in n['pois'])
    missing = [p for p in POI_TYPES if p not in present]
    for p in missing:
        nd = random.choice(nodes)
        nd['pois'].append(p)
        nd['pois'] = list(set(nd['pois']))

# -------------------------
# Build graph (OSM geometry, randomized road types, time-dependent speed profiles)
# -------------------------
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
    eid = 1000
    for w in ways:
        node_seq = w.get('nodes', [])
        oneway = w.get('tags', {}).get('oneway', '').lower() in ('yes','true','1')
        for i in range(len(node_seq)-1):
            a = node_seq[i]; b = node_seq[i+1]
            if a not in osm_to_idx or b not in osm_to_idx: continue
            u = osm_to_idx[a]; v = osm_to_idx[b]
            n1 = osm_nodes[a]; n2 = osm_nodes[b]
            length = round(haversine_m(n1['lat'], n1['lon'], n2['lat'], n2['lon']), 3)
            # random road type
            road_type = random.choice(ROAD_TYPES)
            # base speed depending on road_type
            if road_type == 'expressway': base_speed = random.uniform(22,30)
            elif road_type == 'primary': base_speed = random.uniform(12,22)
            elif road_type == 'secondary': base_speed = random.uniform(8,15)
            elif road_type == 'tertiary': base_speed = random.uniform(6,12)
            else: base_speed = random.uniform(4,10)
            # 96-slot speed profile simulating daily variation: base +/- 30%
            speed_profile = [round(max(1.0, base_speed * random.uniform(0.7,1.3)),3) for _ in range(96)]
            avg_time = round(max(1.0, length / (sum(speed_profile)/len(speed_profile))), 3)
            edges.append({'id':eid,'u':u,'v':v,'length':length,'average_time':avg_time,'speed_profile':speed_profile,'oneway':bool(oneway),'road_type':road_type})
            eid += 1

    # assign POIs
    assign_pois_to_nodes(nodes)

    # graph metadata includes project pdf local path for quick reference
    graph = {'meta':{'id':'phase2_osm','nodes':len(nodes),'description':'Phase2 graph (OSM geometry + time profiles)','spec_pdf': PROJECT_PDF}, 'nodes': nodes, 'edges': edges}
    return graph

# -------------------------
# Build time-dependent queries (no expected outputs)
# -------------------------
def build_queries(graph):
    events = []
    n = len(graph['nodes'])
    edges = graph['edges']
    # time-dependent shortest path queries. time_of_day in minutes [0, 1440)
    if n >= 4:
        events.append({'type':'td_shortest_path','id':1,'source':0,'target':min(3,n-1),'departure_time_min':480, 'mode':'distance'})  # morning 8:00
        events.append({'type':'td_shortest_path','id':2,'source':1,'target':min(5,n-1),'departure_time_min':1020, 'mode':'time'})  # evening 17:00
    # reachability: nodes reachable within T minutes when departing at certain time
    events.append({'type':'reachability','id':10,'source':0,'departure_time_min':540, 'time_budget_min':15})
    # dynamic events: temporary closure of an edge during a time window, and speed reduction event
    if len(edges) >= 2:
        e0 = edges[0]['id']; e1 = edges[1]['id']
        events.append({'type':'schedule_event','id':201,'event':'close_edge','edge_id':e0,'start_min':600,'end_min':660})  # close for 1 hour
        events.append({'type':'schedule_event','id':202,'event':'slow_edge','edge_id':e1,'start_min':480,'end_min':540,'factor':0.5})  # 50% speed for 1 hour
    # KNN queries: euclidean at time, and shortest-path metric time-dependent
    events.append({'type':'knn','id':30,'poi':'restaurant','query_point':{'lat':graph['nodes'][0]['lat'],'lon':graph['nodes'][0]['lon']},'k':5,'metric':'euclidean'})
    events.append({'type':'knn_td','id':31,'poi':'hospital','query_point':{'lat':graph['nodes'][0]['lat'],'lon':graph['nodes'][0]['lon']},'k':3,'departure_time_min':900})
    # a few random time-of-day queries for diversity
    for i in range(32,36):
        s = random.randrange(0,n); t = random.randrange(0,n)
        if s==t: t = (t+1)%n
        events.append({'type':'td_shortest_path','id':i,'source':s,'target':t,'departure_time_min':random.randrange(0,1440),'mode':random.choice(['time','distance'])})
    queries = {'meta':{'id':'qset_phase2'}, 'events': events}
    return queries

# -------------------------
# Save files
# -------------------------
def main():
    print("Fetching OSM (Overpass)...")
    osm = fetch_overpass(CENTER_LAT, CENTER_LON, RADIUS_METERS)
    print("Building graph_phase2.json ...")
    graph = build_graph(osm)
    with open('graph_phase2.json','w',encoding='utf-8') as f: json.dump(graph,f,indent=2)
    print(f"Nodes: {len(graph['nodes'])}, Edges: {len(graph['edges'])}")
    print("Building queries_phase2.json ...")
    queries = build_queries(graph)
    with open('queries_phase2.json','w',encoding='utf-8') as f: json.dump(queries,f,indent=2)
    print("Done. Files created: graph_phase2.json, queries_phase2.json")
    print("Project spec:", PROJECT_PDF)

if __name__=='__main__':
    main()
