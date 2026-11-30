"""Bounded iterative graph validation; edges are (dependent, prerequisite)."""
from .errors import require

MAX_NODES = 10000
MAX_EDGES = 50000


def cycle_report(nodes, edges):
    """Return one real closed edge path per cyclic strongly connected component."""
    nodes, edges = list(nodes), list(edges)
    require(len(nodes) <= MAX_NODES and len(edges) <= MAX_EDGES,
            'GRAPH_LIMIT_EXCEEDED', 'Đồ thị vượt giới hạn cho phép.', 422)
    require(all(isinstance(n, str) and n for n in nodes) and len(set(nodes)) == len(nodes),
            'GRAPH_NODE_INVALID', 'Mã khái niệm không hợp lệ hoặc trùng.', 422)
    graph = {n: [] for n in sorted(nodes)}
    reverse = {n: [] for n in graph}
    seen_edges = set()
    for edge in edges:
        require(isinstance(edge, (list, tuple)) and len(edge) == 2,
                'GRAPH_EDGE_INVALID', 'Quan hệ không hợp lệ.', 422)
        a, b = edge
        require(isinstance(a, str) and isinstance(b, str),
                'GRAPH_ENDPOINT_INVALID', 'Mã khái niệm phải là chuỗi.', 422)
        require(a in graph and b in graph, 'GRAPH_ENDPOINT_INVALID', 'Thiếu khái niệm tham chiếu.', 422)
        require((a, b) not in seen_edges, 'GRAPH_EDGE_DUPLICATE', 'Quan hệ bị trùng.', 422)
        seen_edges.add((a, b))
        graph[a].append(b)
        reverse[b].append(a)
    for adjacency in (graph, reverse):
        for children in adjacency.values():
            children.sort()
    seen, finish = set(), []
    for root in graph:
        if root in seen:
            continue
        seen.add(root)
        stack = [(root, iter(graph[root]))]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                finish.append(node)
                stack.pop()
            elif child not in seen:
                seen.add(child)
                stack.append((child, iter(graph[child])))
    seen, reports = set(), []
    for root in reversed(finish):
        if root in seen:
            continue
        seen.add(root)
        stack, component = [root], []
        while stack:
            node = stack.pop()
            component.append(node)
            for child in reverse[node]:
                if child not in seen:
                    seen.add(child)
                    stack.append(child)
        members = set(component)
        if len(members) == 1 and (root, root) not in seen_edges:
            continue
        # DFS within the SCC, retaining the active path to produce actual edges.
        start = min(members)
        path, positions, visited = [start], {start: 0}, {start}
        stack = [(start, iter(n for n in graph[start] if n in members))]
        cycle = None
        while stack and cycle is None:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                stack.pop()
                positions.pop(path.pop())
            elif child in positions:
                cycle = path[positions[child]:] + [child]
            elif child not in visited:
                visited.add(child)
                positions[child] = len(path)
                path.append(child)
                stack.append((child, iter(n for n in graph[child] if n in members)))
        reports.append({'members': sorted(members), 'cycle': cycle})
    return sorted(reports, key=lambda r: r['members'])


def validate_graph(nodes, edges):
    reports = cycle_report(nodes, edges)
    require(not reports, 'CURRICULUM_CYCLE_DETECTED', 'Đồ thị có chu trình.', 422,
            [{'field': 'prerequisites', 'code': 'cycle', **report} for report in reports])
    return reports
