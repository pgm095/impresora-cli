import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

FACE = np.dtype([("normal", "<f4", 3), ("vertices", "<f4", (3, 3)), ("attribute", "<u2")])


def load(path):
    with path.open("rb") as stream:
        header = stream.read(84)
    if len(header) != 84:
        raise ValueError("El archivo no es un STL binario")
    count, = struct.unpack_from("<I", header, 80)
    if not count or 84 + FACE.itemsize * count != path.stat().st_size:
        raise ValueError("STL binario vacío, truncado o de tamaño inválido")
    return np.memmap(path, dtype=FACE, offset=84, shape=(count,), mode="r")


def vertices(mesh):
    points = np.ascontiguousarray(mesh["vertices"]).reshape(-1, 3)
    if not np.isfinite(points).all():
        raise ValueError("La malla tiene coordenadas no finitas")
    return points


def labels(mesh):
    points = vertices(mesh)
    scaled = np.rint(points * 10_000)
    del points
    if np.abs(scaled).max() >= 2**31:
        raise ValueError("Coordenadas fuera del rango de deduplicación")
    packed = scaled.astype("<i4")
    del scaled
    # Compare each quantized vertex as one key. Ordering is immaterial.
    keys, back = np.unique(packed.view("V12").ravel(), return_inverse=True)
    del packed
    ids = back.reshape(-1, 3).astype(np.int32)
    del back
    src = np.concatenate((ids[:, 0], ids[:, 1]))
    dst = np.concatenate((ids[:, 1], ids[:, 2]))
    graph = coo_matrix((np.ones(len(src), dtype=bool), (src, dst)), shape=(len(keys), len(keys))).tocsr()
    del keys, src, dst
    _, component = connected_components(graph, directed=False)
    return component[ids[:, 0]]


def save_stl(path, mesh):
    with path.open("wb") as stream:
        stream.write(b"\0" * 80)
        stream.write(struct.pack("<I", len(mesh)))
        mesh.tofile(stream)


def preview(mesh, title, size=400):
    points = vertices(mesh)
    lo, hi = points.min(axis=0), points.max(axis=0)
    # Front view looks in +Y. Rotate only an edge-on mesh to keep it visible.
    x, y = (1, 0) if hi[0] == lo[0] else (0, 1)
    z = 2 if hi[2] > lo[2] else y
    span = max(hi[x] - lo[x], hi[z] - lo[z], 1e-6)
    scale = (size - 36) / span
    shift = (lo + hi) * 0.5
    xy = np.rint(np.column_stack(((points[:, x] - shift[x]) * scale + size / 2,
                                  (shift[z] - points[:, z]) * scale + size / 2)))
    triangles = xy.astype(np.int16).reshape(-1, 3, 2)
    depth_axis = y if z != y else 2
    order = np.argsort(-points[:, depth_axis].reshape(-1, 3).mean(axis=1), kind="stable")
    pts = points.reshape(-1, 3, 3)
    normals = np.cross(pts[:, 1] - pts[:, 0], pts[:, 2] - pts[:, 0])
    # Orient toward the viewer for lighting even when the STL winding is mixed.
    normals[normals[:, depth_axis] > 0] *= -1
    light = np.array([-.38, -.83, .41], dtype=np.float32)
    light = light[[1, 0, 2]] if depth_axis == 0 else (light[[0, 2, 1]] if depth_axis == 2 else light)
    shade = np.clip((normals @ light) / np.maximum(np.linalg.norm(normals, axis=1), 1e-25), 0, 1)
    colors = (75 + 156 * shade).astype(np.uint8)
    tile = Image.new("L", (size, size + 32), 248)
    draw = ImageDraw.Draw(tile)
    for index in order:
        tri = triangles[index].ravel().tolist()
        # Degenerate projections should not paint over the visible surface.
        ax, ay, bx, by, cx, cy = tri
        if (bx - ax) * (cy - ay) != (by - ay) * (cx - ax):
            draw.polygon(tri, fill=int(colors[index]))
    draw.text((14, size + 6), title, fill=25)
    return tile


def separate(source, output):
    mesh = load(source)
    faces = labels(mesh)
    keys, first = np.unique(faces, return_index=True)
    keys = keys[np.argsort(first)]
    output.mkdir(parents=True, exist_ok=True)
    if (output / "vistas.png").exists() or next(output.glob("pieza_*.stl"), None):
        raise ValueError("El directorio ya contiene piezas o vistas. Elige otro con -o.")
    columns = min(4, len(keys))
    sheet = Image.new("L", (400 * columns, 432 * ((len(keys) + columns - 1) // columns)), 248)
    grouped = np.argsort(faces, kind="stable")
    ends = np.r_[0, np.cumsum(np.bincount(faces))]
    paths = []
    for index, key in enumerate(keys):
        part = mesh[grouped[ends[key]:ends[key + 1]]]
        n = index + 1
        path = output / f"pieza_{n}.stl"
        save_stl(path, part)
        sheet.paste(preview(part, f"Pieza {n}"), ((index % columns) * 400, (index // columns) * 432))
        paths.append(str(path))
    views = output / "vistas.png"
    sheet.save(views)
    return {"piezas": paths, "vistas": str(views)}


def view(source, output):
    preview(load(source), source.name).save(output, format="PNG")
    return {"vistas": str(output)}
