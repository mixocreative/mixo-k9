# Regenerates fixtures/parity.json: small creased cages and Blender's own Subdivision Surface results.
#   "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe" -b --factory-startup --python exportParity.py -- fixtures/parity.json
import bpy, json, sys, math

out = sys.argv[sys.argv.index('--') + 1]

def cube():
    v = [(x, y, z) for z in (0, 1) for y in (0, 1) for x in (0, 1)]
    f = [(0, 2, 3, 1), (4, 5, 7, 6), (0, 1, 5, 4), (2, 6, 7, 3), (0, 4, 6, 2), (1, 3, 7, 5)]
    # Squashed and skewed so no symmetry hides a wrong weight.
    v = [(x * 1.3 + 0.2 * z, y * 0.9 + 0.1 * x, z * 1.1 + 0.07 * y * x) for x, y, z in v]
    return v, f

def grid(n):
    v = [(i * 1.0, j * 1.0, 0.15 * math.sin(i * 1.7 + j)) for j in range(n + 1) for i in range(n + 1)]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    return v, f

def prism():  # two triangles and three quads: an n-gon face and valence-3 poles
    v = [(0, 0, 0), (1, 0.1, 0), (0.4, 1, 0.1), (0.1, 0.1, 1), (1.2, 0, 1.1), (0.5, 1.1, 0.9)]
    f = [(0, 2, 1), (3, 4, 5), (0, 1, 4, 3), (1, 2, 5, 4), (2, 0, 3, 5)]
    return v, f

def run(name, geo, creases, boundary='PRESERVE_CORNERS'):
    verts, faces = geo
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts, [], faces)
    mesh.update()
    key = lambda a, b: (min(a, b), max(a, b))
    want = {key(a, b): c for a, b, c in creases}
    mesh.edge_creases_ensure()
    for e in mesh.edges:
        mesh.edge_creases.data[e.index].value = want.get(key(*e.vertices), 0.0)
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mod = obj.modifiers.new('s', 'SUBSURF')
    mod.boundary_smooth = boundary
    mod.use_creases = True
    result = {'name': name, 'boundary': boundary, 'positions': [c for p in verts for c in p], 'faces': [list(f) for f in faces], 'creases': [list(c) for c in creases]}
    # Blender's default is "Use Limit Surface" ON, which moves every vertex onto the limit surface; the plain
    # Catmull-Clark points are the same modifier with it OFF ('levelN'); the default look is 'limitN'.
    for limit, prefix in ((False, 'level'), (True, 'limit')):
        mod.use_limit_surface = limit
        for level in (1, 2):
            mod.levels = level
            mod.render_levels = level
            dg = bpy.context.evaluated_depsgraph_get()
            ev = obj.evaluated_get(dg).to_mesh()
            result[f'{prefix}{level}'] = [round(c, 9) for vtx in ev.vertices for c in vtx.co]
            obj.evaluated_get(dg).to_mesh_clear()
    return result

cases = [
    run('cube-plain', cube(), []),
    run('cube-one-edge-0.3', cube(), [(0, 1, 0.3)]),
    run('cube-one-edge-1', cube(), [(0, 1, 1.0)]),
    run('cube-ring-0.2', cube(), [(0, 1, 0.2), (1, 3, 0.2), (3, 2, 0.2), (2, 0, 0.2)]),
    run('cube-chain-asym', cube(), [(0, 1, 0.3), (1, 3, 0.1)]),
    run('cube-ring-1', cube(), [(0, 1, 1.0), (1, 3, 1.0), (3, 2, 1.0), (2, 0, 1.0)]),
    run('prism-ngon', prism(), [(0, 1, 0.3)]),
    run('grid-keep-corners', grid(3), [(5, 6, 0.4), (6, 10, 0.4)]),
    run('grid-boundary-all', grid(3), [(5, 6, 0.4)], boundary='ALL'),
]
json.dump({'blender': bpy.app.version_string, 'cases': cases}, open(out, 'w'))
print('wrote', out, bpy.app.version_string)
