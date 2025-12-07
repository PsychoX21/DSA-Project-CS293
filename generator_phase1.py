#!/usr/bin/env python3
"""
generator.py

- Fetches OSM via Overpass around a center point (IIT Bombay by default).
- Builds graph.json (CS293 schema) using OSM geometry but:
    * assigns POIs randomly to every node (1 guaranteed, +20% chance +10% chance)
    * assigns road types randomly from allowed list
- Builds queries.json (updates, shortest_path, knn)
- Computes expected_output.json using local Dijkstra and KNN (shortest-path via Dijkstra)
"""
import requests, json, math, random, heapq, time
random.seed(12345)

# -------------------------
# CONFIG
# -------------------------
CENTER_LAT = 19.1330
CENTER_LON = 72.9130
RADIUS_METERS = 600
OVERPASS_URL = "https://overpass-api.de/api/interpreter"
TIMEOUT = 120

# Allowed lists (per your spec)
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

def query_overpass(lat, lon, radius):
    q = f"""
    [out:json][timeout:{TIMEOUT}];

    (
      way["highway"](around:{radius},{lat},{lon});
      node(around:{radius},{lat},{lon})["amenity"];
    );

    out body;
    >;
    out skel qt;
    """
    resp = requests.post(OVERPASS_URL, data=q.encode('utf-8'), timeout=TIMEOUT)
    resp.raise_for_status()
    return resp.json()

# -------------------------
# Build graph (OSM geometry, but random road types & POIs)
# -------------------------
def build_graph_from_overpass(osm_json):
    elements = osm_json.get('elements', [])
    osm_nodes = {}
    ways = []
    for el in elements:
        if el.get('type') == 'node':
            osm_nodes[el['id']] = el
    for el in elements:
        if el.get('type') == 'way' and 'nodes' in el:
            ways.append(el)

    # map osm node id -> 0-based id
    osm_to_idx = {}
    nodes_list = []
    for osm_id, d in osm_nodes.items():
        osm_to_idx[osm_id] = len(nodes_list)
        nodes_list.append({
            "id": len(nodes_list),
            "lat": d['lat'],
            "lon": d['lon'],
            # we'll assign POIs later (random guaranteed)
            "pois": []
        })

    # create edges using consecutive node pairs in ways
    edges = []
    edge_id = 1000
    for w in ways:
        nseq = w.get('nodes', [])
        oneway_tag = w.get('tags', {}).get('oneway', '').lower() in ('yes','true','1')
        for i in range(len(nseq)-1):
            a = nseq[i]; b = nseq[i+1]
            if a not in osm_to_idx or b not in osm_to_idx:
                continue
            u = osm_to_idx[a]; v = osm_to_idx[b]
            n1 = osm_nodes[a]; n2 = osm_nodes[b]
            length = round(haversine_m(n1['lat'], n1['lon'], n2['lat'], n2['lon']), 3)

            # choose random road type (from allowed list)
            road_type = random.choice(ROAD_TYPES)

            # choose base speed depending on road_type (m/s)
            if road_type == "expressway":
                base_speed = random.uniform(22.0, 30.0)
            elif road_type == "primary":
                base_speed = random.uniform(12.0, 22.0)
            elif road_type == "secondary":
                base_speed = random.uniform(8.0, 15.0)
            elif road_type == "tertiary":
                base_speed = random.uniform(6.0, 12.0)
            else:
                base_speed = random.uniform(4.0, 10.0)

            avg_time = round(max(1.0, length / base_speed), 3)
            speed_profile = [round(max(1.0, base_speed * random.uniform(0.8, 1.15)), 3) for _ in range(96)]

            edges.append({
                "id": edge_id,
                "u": u,
                "v": v,
                "length": length,
                "average_time": avg_time,
                "speed_profile": speed_profile,
                "oneway": bool(oneway_tag),
                "road_type": road_type
            })
            edge_id += 1

    # assign POIs randomly to every node according to your rule:
    assign_random_pois(nodes_list)

    # ensure each POI type occurs at least once
    ensure_all_poi_types(nodes_list)

    graph = {
        "meta": {"id": "osm_randomized", "nodes": len(nodes_list), "description": "OSM geometry with randomized POIs and road types"},
        "nodes": nodes_list,
        "edges": edges
    }
    return graph

# -------------------------
# POI assignment per your rule
# -------------------------
def assign_random_pois(nodes):
    """
    For each node:
      - assign 1 random POI
      - with 20% chance add one more random POI
      - with 10% chance add one more random POI
      - dedupe
    """
    for nd in nodes:
        pois = []
        # always one
        pois.append(random.choice(POI_TYPES))
        # 20% chance for second
        if random.random() < 0.20:
            pois.append(random.choice(POI_TYPES))
        # 10% chance for third
        if random.random() < 0.10:
            pois.append(random.choice(POI_TYPES))
        nd['pois'] = list(set(pois))

def ensure_all_poi_types(nodes):
    present = set()
    for nd in nodes:
        for p in nd['pois']:
            present.add(p)
    missing = [p for p in POI_TYPES if p not in present]
    for p in missing:
        nd = random.choice(nodes)
        nd['pois'].append(p)
        nd['pois'] = list(set(nd['pois']))

# -------------------------
# Graph utilities for algorithms
# -------------------------
def build_adj_list(graph):
    n = len(graph['nodes'])
    adj = [[] for _ in range(n)]
    for e in graph['edges']:
        adj[e['u']].append((e['v'], e['length'], e['average_time'], e['road_type'], e['id']))
        if not e['oneway']:
            adj[e['v']].append((e['u'], e['length'], e['average_time'], e['road_type'], e['id']))
    return adj

# Dijkstra (supports mode='time' or 'distance' and constraints)
def dijkstra(graph, source, target, mode='distance', forbidden_nodes=None, forbidden_road_types=None):
    if forbidden_nodes is None: forbidden_nodes = set()
    if forbidden_road_types is None: forbidden_road_types = set()
    n = len(graph['nodes'])
    adj = build_adj_list(graph)
    dist = [float('inf')]*n
    parent = [-1]*n
    dist[source] = 0.0
    pq = [(0.0, source)]
    while pq:
        d,u = heapq.heappop(pq)
        if d != dist[u]: continue
        if u == target: break
        if u in forbidden_nodes: continue
        for v,length,avg_time,eid,road_type in adj[u]:
            if v in forbidden_nodes: continue
            if road_type in forbidden_road_types: continue
            cost = avg_time if mode=='time' else length
            nd = d + cost
            if nd < dist[v]:
                dist[v] = nd
                parent[v] = u
                heapq.heappush(pq, (nd, v))
    if dist[target] == float('inf'):
        return {'possible': False}
    # reconstruct
    path=[]
    cur=target
    while cur!=-1:
        path.append(cur)
        cur=parent[cur]
    path.reverse()
    key = 'minimum_time' if mode=='time' else 'minimum_distance'
    return {'possible': True, key: round(dist[target],3), 'path': path}

# KNN euclidean
def knn_euclidean(graph, poi, query_point, k):
    nodes = graph['nodes']
    res=[]
    for node in nodes:
        if poi.lower() in [p.lower() for p in node.get('pois', [])]:
            d = haversine_m(query_point['lat'], query_point['lon'], node['lat'], node['lon'])
            res.append((d, node['id']))
    res.sort()
    return [nid for d,nid in res[:k]]

# KNN by shortest-path: compute Dijkstra from nearest node to query point, rank POI nodes by shortest-path distance
def knn_shortestpath(graph, poi, query_point, k):
    nodes = graph['nodes']
    # map query point to nearest node (euclidean)
    nearest = None; ndist = float('inf')
    for node in nodes:
        d = haversine_m(query_point['lat'], query_point['lon'], node['lat'], node['lon'])
        if d < ndist:
            ndist = d; nearest = node['id']
    # run Dijkstra from nearest to all nodes using distance metric
    adj = build_adj_list(graph)
    n = len(nodes)
    dist=[float('inf')]*n
    dist[nearest]=0
    pq=[(0,nearest)]
    while pq:
        d,u = heapq.heappop(pq)
        if d!=dist[u]: continue
        for v,length,avg_time,eid,road_type in adj[u]:
            nd = d + length
            if nd < dist[v]:
                dist[v]=nd
                heapq.heappush(pq,(nd,v))
    candidates=[]
    for node in nodes:
        if poi.lower() in [p.lower() for p in node.get('pois', [])] and dist[node['id']] < float('inf'):
            candidates.append((dist[node['id']], node['id']))
    candidates.sort()
    return [nid for d,nid in candidates[:k]]

# -------------------------
# Build queries
# -------------------------
def build_queries(graph):
    queries = {'meta': {'id': 'qset_osm_random'}, 'events': []}
    edges = graph['edges']
    n = len(graph['nodes'])
    # add a pre-update shortest path (if graph has enough nodes)
    if n >= 4:
        queries['events'].append({'type':'shortest_path','id':1,'source':0,'target':min(3,n-1),'mode':'distance'})
    # add an update remove & modify (if edges exist)
    if len(edges) >= 2:
        queries['events'].append({'id': 101, 'type':'remove_edge','edge_id': edges[0]['id']})
        queries['events'].append({'id': 102, 'type':'modify_edge','edge_id': edges[1]['id'], 'patch': {'length': round(edges[1]['length']*1.2,3)}})
    # post-update shortest path (must use local Dijkstra)
    if n >= 6:
        queries['events'].append({'type':'shortest_path','id':2,'source':0,'target':min(5,n-1),'mode':'time','constraints':{'forbidden_nodes':[1]}})
        queries['events'].append({'type':'shortest_path','id':3,'source':1,'target':min(6,n-1),'mode':'distance','constraints':{'forbidden_road_types':['primary']}})
    # knn queries
    queries['events'].append({'type':'knn','id':4,'poi':'restaurant','query_point':{'lat':graph['nodes'][0]['lat'],'lon':graph['nodes'][0]['lon']},'k':5,'metric':'euclidean'})
    queries['events'].append({'type':'knn','id':5,'poi':'hospital','query_point':{'lat':graph['nodes'][0]['lat'],'lon':graph['nodes'][0]['lon']},'k':3,'metric':'shortest_path'})
    return queries

# -------------------------
# Process queries & compute expected (applies updates in order)
# -------------------------
def process_queries_and_expected(graph, queries):
    # working copy of graph
    graph_work = {'meta':graph['meta'], 'nodes': graph['nodes'], 'edges': [dict(e) for e in graph['edges']]}
    edge_by_id = {e['id']: dict(e) for e in graph['edges']}
    removed_edges = set()
    results=[]
    updates_applied = False
    for ev in queries['events']:
        t = ev.get('type')
        if t == 'remove_edge':
            eid = ev['edge_id']
            found = any(e['id']==eid for e in graph_work['edges'])
            if found:
                graph_work['edges'] = [e for e in graph_work['edges'] if e['id']!=eid]
                removed_edges.add(eid)
                results.append({'id': ev['id'], 'done': True})
            else:
                results.append({'id': ev['id'], 'done': False})
            updates_applied = True
        elif t == 'modify_edge':
            eid = ev['edge_id']; patch = ev.get('patch', {})
            found = False
            if eid in removed_edges:
                orig = edge_by_id.get(eid)
                if orig:
                    restored = dict(orig)
                    for fld in ('length','average_time','speed_profile','road_type'):
                        if fld in patch:
                            if fld == 'road_type' and patch[fld] not in ROAD_TYPES:
                                continue
                            restored[fld] = patch[fld]
                    graph_work['edges'].append(restored)
                    removed_edges.remove(eid)
                    found = True
            else:
                for e in graph_work['edges']:
                    if e['id'] == eid:
                        found = True
                        for fld in ('length','average_time','speed_profile','road_type'):
                            if fld in patch:
                                if fld == 'road_type' and patch[fld] not in ROAD_TYPES:
                                    continue
                                e[fld] = patch[fld]
                        break
            results.append({'id': ev['id'], 'done': bool(found)})
            updates_applied = True
        elif t == 'shortest_path':
            src = ev['source']; tgt = ev['target']; mode = ev['mode']
            cons = ev.get('constraints', {})
            forb_nodes = set(cons.get('forbidden_nodes', []))
            forb_roads = set([rt for rt in cons.get('forbidden_road_types', []) if rt in ROAD_TYPES])
            ans = dijkstra(graph_work, src, tgt, mode='time' if mode=='time' else 'distance', forbidden_nodes=forb_nodes, forbidden_road_types=forb_roads)
            out = {'id': ev['id']}
            if not ans.get('possible'):
                out['possible'] = False
            else:
                out['possible'] = True
                if mode == 'time':
                    out['minimum_time'] = ans['minimum_time']
                else:
                    out['minimum_distance'] = ans['minimum_distance']
                out['path'] = ans['path']
            results.append(out)
        elif t == 'knn':
            if ev['metric'] == 'euclidean':
                nodes_found = knn_euclidean(graph_work, ev['poi'], ev['query_point'], ev['k'])
            else:
                nodes_found = knn_shortestpath(graph_work, ev['poi'], ev['query_point'], ev['k'])
            results.append({'id': ev['id'], 'nodes': nodes_found})
        else:
            results.append({'id': ev.get('id', -1), 'error': 'unknown_query_type'})
    return {'meta': queries['meta'], 'results': results}

# -------------------------
# Main
# -------------------------
def main():
    print("Fetching OSM data (Overpass)...")
    osm = query_overpass(CENTER_LAT, CENTER_LON, RADIUS_METERS)
    print("Building graph (OSM geometry with random POIs & road types)...")
    graph = build_graph_from_overpass(osm)
    with open('graph.json','w',encoding='utf-8') as f:
        json.dump(graph, f, indent=2)
    print(f"graph.json written: nodes={len(graph['nodes'])} edges={len(graph['edges'])}")

    print("Building queries.json ...")
    queries = build_queries(graph)
    with open('queries.json','w',encoding='utf-8') as f:
        json.dump(queries, f, indent=2)

    print("Computing expected_output.json (local Dijkstra/KNN) ...")
    expected = process_queries_and_expected(graph, queries)
    with open('expected_output.json','w',encoding='utf-8') as f:
        json.dump(expected, f, indent=2)

    print("Done. Files created: graph.json, queries.json, expected_output.json")
    print("Project spec (uploaded): /mnt/data/CS293 2025 Lab Project.pdf")

if __name__=='__main__':
    main()
